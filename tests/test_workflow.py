"""Scripted provider replies test orchestration, not model quality."""

import json
import threading
import unittest
from copy import deepcopy
from unittest.mock import patch
from tests.tool_replies import replies, fake_browser

from engine.agents import Run, Stopped, fingerprint
from engine.data import prepare, query
from engine.design import validate_plan
from engine.server import rerun
from tests.test_compute import GRAPH, PROPORTIONS


def setUpModule():
    prepare()


def plan(selected, marks, needs, mode="query", **extra):
    return dict(
        title=selected, mode=mode, scope="Selected public articles", goal="Explore the data",
        needs=needs, design=dict(
            selected=selected, proposal="Test fixture with a supplied contract", rationale="Keeps every year selectable and visible.",
            options=[
                dict(name=selected, basis="Provides individual marks", rejection=""),
                dict(name="Compact list", basis="Exact values", rejection="Harder to see the ordering"),
            ],
            primitives=[], marks=marks, **extra,
        ),
    )


ANNUAL = plan("Annual marks", [dict(table="counts", tag="circle", channels={"y": "rate"})],
              ["intervals", "contrast", "trend"])
ANALYSIS = dict(queries={"counts": "SELECT year AS t, SUM(institutions>=2) k, COUNT(*) n "
                                  "FROM papers GROUP BY year ORDER BY year"},
                method="All papers", operators=PROPORTIONS)
RELATIONS = plan("Relationships", [
    dict(table="points", tag="circle", channels={"fill": "community", "r": "betweenness"}),
    dict(table="ties", tag="line"),
], ["groups", "bridges", "connectivity"])
RELATIONAL = dict(queries={
    "points": "SELECT t AS id FROM picked_counts ORDER BY t",
    "ties": "SELECT x.id a,y.id b,1 w FROM points x JOIN points y ON x.id+1=y.id ORDER BY x.id",
}, method="Adjacent years form a path in this test fixture.", operators=GRAPH)
TREE = plan("Grouped relationships", [
    dict(table="points", tag="circle"), dict(table="ties", tag="path"),
], ["groups"], mode="reuse", hierarchy=dict(table="points", field="community"))
CODE = "function render(){}"
REVIEW = dict(decision="pass", note="Fixture", caption="Test only")


PATCH = {"edits":[{"find":"render()", "replace":"render({})"}]}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        config = patch("engine.agents.configuration", return_value=(
            dict(provider="mock", model="unit", live=True), "unit-only", "https://invalid.example/"
        ))
        config.start()
        self.addCleanup(config.stop)

    def invoke(self, steps, parent=None, selection=None):
        answers = replies(steps)
        with patch("engine.agents.requests.post", side_effect=answers) as http, patch(
            "engine.agents.preflight", side_effect=fake_browser
        ) as browser:
            result = Run("How are these entities related?", parent, selection).run()
        self.assertEqual(result["calls"], len(steps))
        self.assertEqual(result["tokens"], len(steps) * 32)
        self.assertEqual(len([x for x in result["trace"] if x.get("prompt_version")]), len(steps))
        self.assertNotIn("unit-only", json.dumps(result))
        return result, http, browser

    def test_parent_edit_retains_the_render_contract_and_only_sends_source_for_editing(self):
        source = "function render(){ /*" + (" compact" * 550) + "*/ return 1 }"
        base, _, _ = self.invoke([ANNUAL, ANALYSIS, source, REVIEW])
        saved = deepcopy(base)
        change = dict(deepcopy(ANNUAL), mode="reuse", edit_previous=True)
        edit = dict(edits=[dict(find="return 1", replace="return 2")])
        result, http, _ = self.invoke([change, edit, REVIEW], base)
        payloads = [c.kwargs["json"] for c in http.call_args_list]
        self.assertEqual([p["tool_choice"]["function"]["name"] for p in payloads],
                         ["declare_plan","patch_render","review_result"])
        self.assertTrue(json.loads(payloads[0]["messages"][1]["content"])["prior_figure"]["can_edit"])
        self.assertNotIn(source, payloads[0]["messages"][1]["content"])
        self.assertEqual(json.loads(payloads[1]["messages"][1]["content"])["priorCode"], source)
        self.assertEqual(result["code"], source.replace("return 1", "return 2"))
        self.assertEqual(result["parent"], base["id"])
        self.assertEqual(result["tables"], base["tables"])
        self.assertEqual(result["contract"], base["contract"])
        self.assertEqual(result["repairs"], 0)
        self.assertEqual(base, saved)
        self.assertEqual(result["queries"], {})
        self.assertTrue(any(e.get("parent")==base["id"] and e["node"]=="Patch" for e in result["trace"]))
        # Errors remain local. A later edit starts with the last valid source.
        wrong = dict(edits=[dict(find="missing fragment", replace="x")])
        fixed, calls, _ = self.invoke([change, wrong, edit, REVIEW], base)
        self.assertEqual(fixed["repairs"], 1)
        self.assertEqual(fixed["code"], result["code"])
        self.assertEqual(calls.call_args_list[2].kwargs["json"]["tool_choice"]["function"]["name"],"patch_render")
        wrong_count = dict(**edit, expected=[dict(table="counts", fields=["t"], count=1)])
        result, _, _ = self.invoke([change, wrong_count, edit, REVIEW], base)
        self.assertEqual(result["repairs"], 1)
        self.assertEqual(result["contract"], saved["contract"])

    def test_edit_mode_rejects_queries_and_changes_to_mark_type(self):
        with self.assertRaisesRegex(ValueError, "reuse"):
            validate_plan(dict(ANNUAL,edit_previous=True))
        base, _, _ = self.invoke([ANNUAL, ANALYSIS, CODE, REVIEW])
        change = dict(deepcopy(ANNUAL), mode="reuse", edit_previous=True)
        change["design"]["marks"][0]["tag"] = "path"
        with self.assertRaisesRegex(ValueError, "primary"):
            self.invoke([change,change],base)

    def test_query_capabilities_and_sanitized_denials_are_available_to_analyst(self):
        import sqlite3
        from engine.data import SAFE_FUNCTIONS, query

        recursive = ("WITH RECURSIVE private_marker(x) AS (SELECT 1 UNION ALL "
                     "SELECT x + 1 FROM private_marker WHERE x < 4) SELECT * FROM private_marker")
        for statement, message in ((recursive, "Recursive queries"),
                                   ("SELECT random() AS private_marker", "Function is not authorized"),
                                   ("SELECT * FROM sqlite_master", "Read is not authorized")):
            with self.subTest(statement=statement), self.assertRaisesRegex(sqlite3.DatabaseError, message) as error:
                query({"output":statement})
            self.assertNotIn("private_marker", str(error.exception))
        rows = query({"numbers":"WITH sample AS (SELECT 3 AS v UNION ALL SELECT 2) "
                                 "SELECT row_number() OVER (ORDER BY v) AS n, v FROM sample ORDER BY v"})
        self.assertEqual(rows["numbers"], [{"n":1,"v":2},{"n":2,"v":3}])
        rejected = dict(ANALYSIS, queries={"counts":recursive})
        result, http, _ = self.invoke([ANNUAL, rejected, {
            "edits": [dict(table="counts", find=recursive, replace=ANALYSIS["queries"]["counts"])]
        }, CODE, REVIEW])
        attempts = [json.loads(c.kwargs["json"]["messages"][-1]["content"]) for c in http.call_args_list]
        self.assertEqual(attempts[1]["query_policy"]["functions"], sorted(SAFE_FUNCTIONS))
        self.assertIn("non-recursive", attempts[1]["query_policy"]["statements"])
        self.assertIn("Recursive queries", attempts[2]["repair"])
        self.assertNotIn("private_marker", attempts[2]["repair"])
        self.assertNotIn("private_marker", json.dumps(result))
        self.assertEqual(result["queries"], ANALYSIS["queries"])

    def test_binding_and_renderer_policy_reach_only_the_roles_that_need_them(self):
        from engine.design import TAGS, CHANNELS
        _, http, _ = self.invoke([ANNUAL, ANALYSIS, CODE, REVIEW])
        planner, analyst, renderer, reviewer = [
            json.loads(c.kwargs["json"]["messages"][1]["content"]) for c in http.call_args_list
        ]
        marks = planner["mark_policy"]
        self.assertEqual(marks["channel_keys"], sorted(CHANNELS))
        self.assertEqual(marks["tags"], sorted(TAGS))
        self.assertNotIn("mark_policy", analyst)
        rules = renderer["renderer_policy"]
        self.assertEqual(marks["tracked_as_calls"], rules["tracked_as_calls"])
        self.assertFalse(rules["mark_events"]["bubbles"])
        self.assertTrue({"open","ownerDocument","fetch"} <= set(rules["avoid_identifiers_and_members"]))
        self.assertIn("createElementNS", rules["allowed_document_methods"])
        self.assertNotIn("renderer_policy", reviewer)

    def test_renderer_sees_only_injected_packages_and_receives_located_feedback(self):
        from engine.agents import VerificationError
        from engine.frame import missing_aliases, render_arguments
        code = ("function render({d3: chart, Plot, container}) {\n"
                "  // Plot.plot is not a use.\n"
                "  chart.select(container)\n"
                "  chart.scaleLinear()\n}")
        self.assertEqual(missing_aliases(code, {"libraries": []}), {"d3": (3, 4)})
        self.assertEqual(missing_aliases(code, {"libraries": ["d3"]}), {})
        self.assertIn("surface", render_arguments({"renderer": "webgl", "libraries": []}))
        self.assertNotIn("surface", render_arguments({"renderer": "svg", "libraries": []}))
        spec = deepcopy(ANNUAL)
        spec["design"]["libraries"] = []
        failure = VerificationError({"error": "Cannot read property on line 3. Host does not supply d3 (line 3, line 4)."})
        edits = [dict(find="chart.select(container)", replace="void container"),
                 dict(find="chart.scaleLinear()", replace="void 0")]
        steps = [spec, ANALYSIS, code, dict(edits=edits), REVIEW]
        with patch("engine.agents.requests.post", side_effect=replies(steps)) as http, patch(
            "engine.agents.preflight", side_effect=[failure, fake_browser({"counts":[{}]*6}, CODE, design=spec["design"])]
        ):
            result = Run("Inspect records").run()
        sent = [json.loads(c.kwargs["json"]["messages"][-1]["content"]) for c in http.call_args_list]
        self.assertEqual(sent[2]["libraries"], {})
        self.assertNotIn("d3", sent[2]["render_arguments"])
        self.assertIn("mark", sent[2]["render_arguments"])
        self.assertEqual([x["line"] for x in sent[3]["locations"]], [3, 4])
        self.assertIn("chart.select", sent[3]["locations"][0]["source"])
        self.assertEqual(result["repairs"], 1)
        self.assertEqual(missing_aliases(result["code"], spec["design"]), {})
        public = next(item for item in result["trace"] if item["node"] == "Repair")
        self.assertEqual(public["locations"], [{"line":3}, {"line":4}])

    def test_dependency_review_uses_only_an_unambiguous_available_failing_reference(self):
        from engine.vis.dependencies import available, missing_candidate
        libraries = available()
        failure = dict(error="Uncaught TypeError: Cannot read properties of undefined on line 7.",
                       missing_host_aliases={"Plot": (7,), "d3": (9,)})
        candidate = missing_candidate(failure, libraries)
        self.assertEqual(candidate["package"], "@observablehq/plot")
        self.assertEqual(candidate["line"], 7)
        self.assertIsNone(missing_candidate(failure, {}))
        for aliases in ({"Plot": (7,), "d3": (7,)}, {"Plot": (6,)}, {"unknown": (7,)}, {}):
            self.assertIsNone(missing_candidate({**failure, "missing_host_aliases": aliases}, libraries))
        for error in ("Uncaught Error: other on line 7", "TypeError: undefined", "timeout"):
            self.assertIsNone(missing_candidate({**failure, "error": error}, libraries))

    def test_library_approval_decline_or_invalid_reply_never_changes_data(self):
        from engine.agents import VerificationError
        plan = deepcopy(ANNUAL)
        plan["design"]["libraries"] = []
        src = "function render({d3,container}) {\n d3.select(container)\n}"
        edit = {"edits": [{"find": "d3.select(container)", "replace": "void container"}]}
        report = dict(error="TypeError: Cannot read properties of undefined on line 2.",
                      missing_host_aliases={"d3": (2,)})
        outcome = fake_browser({"counts":[{}]*6}, src, design=plan["design"])
        for choice, approved in (({"approve": True, "reason": "Matches implementation"}, True),
                                 ({"approve": False, "reason": "Use native operations"}, False),
                                 ({"approve": True, "package": "another", "reason":"Override"}, False)):
            steps = [plan, ANALYSIS, src, choice] + ([] if approved else [edit]) + [REVIEW]
            with self.subTest(choice=choice), patch("engine.agents.requests.post", side_effect=replies(steps)) as http, \
                    patch("engine.agents.query", wraps=query) as queries, \
                    patch("engine.agents.preflight", side_effect=[VerificationError(report), outcome]) as browser:
                doc = Run("How did the metric change?").run()
            queries.assert_called_once()
            self.assertEqual(doc["repairs"], 1 if approved else 2)
            self.assertEqual(doc["design"]["libraries"], ["d3"] if approved else [])
            self.assertEqual(doc["vis_ir"]["libraries"], doc["design"]["libraries"])
            self.assertEqual(doc["code"] == src, approved)
            self.assertEqual(browser.call_count, 2)
            decision = http.call_args_list[3].kwargs["json"]
            self.assertEqual(decision["tool_choice"]["function"]["name"], "confirm_dependency")
            data = json.loads(decision["messages"][-1]["content"])
            self.assertEqual(data["candidate"]["line"], 2)
            self.assertNotIn(src, str(decision))
            self.assertNotIn("tables", data)
            self.assertEqual(doc["queries"], ANALYSIS["queries"])
            self.assertEqual(doc["scope"], plan["scope"])

    def test_dependency_review_honors_cancellation_before_dispatch(self):
        from engine.agents import VerificationError
        proposal = deepcopy(ANNUAL)
        proposal["design"]["libraries"] = []
        cancelled = threading.Event()
        def interrupt(*args, **kwargs):
            cancelled.set()
            raise VerificationError(dict(error="TypeError: undefined on line 2.",
                                         missing_host_aliases={"d3": (2,)}))
        steps = [proposal, ANALYSIS, "function render({d3,container}) {\n d3.select(container)\n}"]
        with patch("engine.agents.requests.post", side_effect=replies(steps)) as http, \
                patch("engine.agents.preflight", side_effect=interrupt):
            with self.assertRaisesRegex(Stopped, "cancelled"):
                Run("Inspect data", cancel=cancelled).run()
            self.assertEqual(http.call_count, 3)

    def test_dependency_review_is_not_repeated_on_later_failures(self):
        from engine.agents import VerificationError
        plan = deepcopy(ANNUAL)
        plan["design"]["libraries"] = []
        src = "function render({d3,Plot,container}) {\n d3.select(container)\n Plot.plot({})\n}"
        first = VerificationError(dict(error="TypeError: undefined on line 2.", missing_host_aliases={"d3": (2,)}))
        second = VerificationError(dict(error="TypeError: undefined on line 3.", missing_host_aliases={"Plot": (3,)}))
        steps = [plan, ANALYSIS, src, dict(approve=True, reason="Add required dependency"),
                 {"edits":[dict(find="Plot.plot({})", replace="void 0")]}, REVIEW]
        outcome = fake_browser({"counts":[{}]*6}, src, design=plan["design"])
        with patch("engine.agents.requests.post", side_effect=replies(steps)) as http, \
                patch("engine.agents.preflight", side_effect=[first, second, outcome]):
            doc = Run("Explore the data").run()
        functions = [m.kwargs["json"]["tool_choice"]["function"]["name"] for m in http.call_args_list]
        self.assertEqual(functions.count("confirm_dependency"), 1)
        self.assertEqual(functions[-2], "patch_render")
        fix = json.loads(http.call_args_list[-2].kwargs["json"]["messages"][-1]["content"])
        self.assertIn("d3", fix["render_arguments"])
        self.assertNotIn("Plot", fix["render_arguments"])
        self.assertEqual(doc["repairs"], 2)

    def test_reviewer_receives_the_same_source_constraints_as_the_analyst(self):
        _, http, _ = self.invoke([ANNUAL, ANALYSIS, CODE, REVIEW])
        payloads = [json.loads(c.kwargs["json"]["messages"][1]["content"]) for c in http.call_args_list]
        from scripts.paired import direct_context
        dictionary = direct_context("Inspect the source")["dictionary"]
        for source in (payloads[0], payloads[1], payloads[-1]):
            self.assertEqual(source["dictionary"], dictionary)
        self.assertIn("team_size is the length of the source authorships list", dictionary)
        self.assertIn("credits unique (paper_id,author_id)", payloads[-1]["dictionary"])
        self.assertIn("multiple records per byline", payloads[-1]["dictionary"])

    def test_three_turns_and_linked_recomputation(self):
        a, _, _ = self.invoke([ANNUAL, ANALYSIS, CODE, REVIEW])
        self.assertEqual(len(a["tables"]["counts"]), 6)
        b, http, _ = self.invoke([RELATIONS, RELATIONAL, CODE, REVIEW], a, {"counts": [0, 1, 2, 3]})
        request = json.loads(http.call_args_list[2].kwargs["json"]["messages"][1]["content"])
        self.assertEqual(request["objective"]["design"], RELATIONS["design"])
        self.assertIn("betweenness", request["tables"]["points"][0])
        self.assertEqual([x["seed"] for x in b["trace"] if x.get("op") == "graph.louvain"], [42])
        self.assertTrue(any(e.get("design") == RELATIONS["design"] for e in b["history"]))
        before = deepcopy(b)
        with patch("engine.agents.execute", side_effect=AssertionError("should reuse")):
            c, changes, browser = self.invoke([TREE, CODE, REVIEW], b)
        data = json.loads(changes.call_args_list[1].kwargs["json"]["messages"][1]["content"])
        self.assertEqual(data["priorCode"], b["code"])
        long_program = dict(b, code=CODE + " " * 11000)
        _, changes, _ = self.invoke([TREE, CODE, REVIEW], long_program)
        data = json.loads(changes.call_args_list[1].kwargs["json"]["messages"][1]["content"])
        self.assertNotIn("priorCode", data)
        self.assertEqual(data["priorMarks"], b["design"]["marks"])
        self.assertEqual(data["objective"]["design"], TREE["design"])
        self.assertEqual(browser.call_args.kwargs["tree"], c["hierarchy"])
        self.assertEqual(c["hierarchy"]["operator"], "graph.louvain")
        self.assertEqual(c["fingerprint"], b["fingerprint"])
        self.assertEqual(c["lineage"], b["lineage"])
        review = json.loads(changes.call_args_list[-1].kwargs["json"]["messages"][1]["content"])
        self.assertNotIn("operators", review)
        self.assertEqual(review["inherited_from_parent"]["operators"], b["operators"])
        proof = review["execution"]
        self.assertEqual(proof, next(n["execution"] for n in c["trace"] if n["node"] == "Reuse"))
        self.assertEqual((proof["new_queries"], proof["new_operators"]), (0, 0))
        self.assertEqual(proof["tables_sha256"], {n:a["id"] for n,a in b["artifacts"].items()})
        self.assertTrue(proof["identical_rows_and_order"])
        self.assertEqual(proof["parent"], b["id"])
        stale = deepcopy(b)
        stale["artifacts"]["points"]["id"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(ValueError, "Parent table digest"):
            self.invoke([TREE], stale)
        self.assertEqual(b, before)
        with patch("engine.server.preflight", side_effect=fake_browser), patch(
            "engine.agents.requests.post", side_effect=AssertionError("must stay offline")
        ):
            changed = rerun(b, a, {"counts": [2, 3, 4]}, threading.Event(), lambda _: None)
        self.assertEqual(changed["gate"]["status"], "pass")
        self.assertEqual(changed["contract"]["derived_from"], b["id"])
        self.assertEqual(changed["contract"]["targets"][0]["count"], 3)
        self.assertEqual(changed["calls"], 0)
        self.assertEqual(changed["tokens"], 0)
        self.assertEqual([r["betweenness"] for r in changed["tables"]["points"]], [0, 1, 0])
        self.assertEqual(changed["lineage"][1]["rows"][0]["id"], 2021)
        self.assertEqual(changed["measurements"][1]["seed"], 42)
        self.assertEqual(changed["fingerprint"], fingerprint(changed["tables"]))
        self.assertNotEqual(changed["fingerprint"], b["fingerprint"])
        self.assertEqual(b, before)

    def test_sql_cannot_fabricate_scores(self):
        a, _, _ = self.invoke([ANNUAL, ANALYSIS, CODE, REVIEW])
        fake = deepcopy(RELATIONAL)
        fake["operators"] = []
        fake["queries"]["points"] = "SELECT t AS id, 1 community, 0 betweenness FROM picked_counts"
        result, _, _ = self.invoke([RELATIONS, fake, {
            "edits":[dict(table="points", find=fake["queries"]["points"], replace=RELATIONAL["queries"]["points"])],
            "operators":GRAPH,
        }, CODE, REVIEW], a, {"counts":[0,1,2]})
        errors = [e for e in result["trace"] if e["node"] == "Repair"]
        self.assertEqual(errors[0]["stage"], "sql")
        self.assertIn("Missing deterministic", errors[0]["error"])
        self.assertEqual(result["tables"]["points"][1]["betweenness"], 1)

    def test_repair_keeps_plan_and_does_not_recompute(self):
        steps = [ANNUAL, ANALYSIS, CODE, PATCH, REVIEW]
        passed = fake_browser({"counts":[{}]*6}, CODE, design=ANNUAL["design"])
        with patch("engine.agents.requests.post", side_effect=replies(steps)) as http, patch(
            "engine.agents.preflight", side_effect=[RuntimeError("Design mismatch: missing rows"), passed]
        ):
            result = Run("Summarize change").run()
        self.assertEqual(len(result["measurements"]), 3)
        transcript = http.call_args_list[3].kwargs["json"]["messages"]
        fix = json.loads(transcript[-1]["content"])
        self.assertIn("missing rows", fix["repair"])
        self.assertEqual(json.loads(transcript[1]["content"])["objective"], ANNUAL)
        self.assertEqual(transcript[-1]["role"],"tool")
        self.assertEqual(result["code"],"function render({}){}")
        self.assertEqual(result["repairs"],1)
        self.assertEqual(result["gate"]["status"],"pass")
        self.assertEqual(result["calls"], 5)

    def test_advisory_does_not_regenerate_or_silently_fix(self):
        delivered, http, _ = self.invoke([ANNUAL, ANALYSIS, CODE, dict(REVIEW, decision="suggest", note="Label spacing")])
        self.assertEqual(delivered["gate"]["status"], "soft_optimize")
        self.assertEqual(delivered["gate"]["suggestions"][0]["detail"], "Label spacing")
        self.assertEqual(delivered["repairs"], 0)
        actions = [item.kwargs["json"]["tool_choice"]["function"]["name"] for item in http.call_args_list]
        self.assertEqual(actions, ["declare_plan","execute_readonly","verify_render","review_result"])

    def test_count_discrepancy_is_repaired_with_measured_evidence(self):
        incorrect = [dict(table="counts", fields=["rate"], count=5)]
        corrected = [dict(table="counts", fields=["rate"], count=6)]
        result, http, browser = self.invoke([ANNUAL, ANALYSIS, dict(code=CODE,expected=incorrect),
                                             dict(edits=[], expected=corrected), REVIEW])
        self.assertEqual(result["repairs"], 1)
        self.assertEqual(browser.call_count, 2)
        self.assertEqual(result["code"], CODE)
        review = http.call_args_list[3].kwargs["json"]
        self.assertEqual(review["tool_choice"]["function"]["name"],"patch_render")
        self.assertIn("Expected 5 visible marks, measured 6", review["messages"][-1]["content"])
        self.assertEqual([e["gate"]["status"] for e in result["trace"] if e["node"] == "Verifier"],
                         ["must_fix", "pass"])

    def test_planner_corrects_the_interaction_shape_before_querying(self):
        # Replay the rejected arguments alone. Never send recorded answers to a real model.
        from engine import actions
        from tests.paired_score import PUBLIC
        path = PUBLIC.with_name("paired-20261219-r2") / "internal/harness/responses.json"
        raw = json.loads(path.read_bytes())[0]["arguments"]
        with self.assertRaisesRegex(ValueError, r"declare_plan\.design\.interactions"):
            actions.PLAN.validate(raw)
        first = deepcopy(ANNUAL)
        first["design"]["interactions"] = {"select": "focus a row"}
        fix = {"interactions": ["focus a row"]}
        with patch("engine.agents.query", wraps=query) as sql:
            result, sent, _ = self.invoke([first, fix, ANALYSIS, CODE, REVIEW])
        sql.assert_called_once()
        self.assertEqual(result["repairs"], 1)
        correction = sent.call_args_list[1].kwargs["json"]
        self.assertEqual(correction["tool_choice"]["function"]["name"], "patch_metadata")
        request = json.loads(correction["messages"][-1]["content"])
        self.assertIn("design.interactions", request["error"])
        self.assertEqual(request["edit_field"], "interactions")
        self.assertNotIn("catalog", request)
        self.assertEqual(result["design"], {**ANNUAL["design"], **fix})
        self.assertEqual(result["vis_ir"]["interactions"], fix["interactions"])
        self.assertEqual([e["fields"] for e in result["trace"] if e["node"]=="Patch"], [["design.interactions"]])
        self.assertNotIn("previous_value", json.dumps(result["trace"]))
        for field, invalid in (("task", "compare"), ("objectives", False), ("interactions", [45])):
            first = deepcopy(ANNUAL)
            first["design"][field] = invalid
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "design." + field):
                actions.PLAN.validate(json.dumps(first))

    def test_original_malformed_plan_can_be_repaired_in_one_field(self):
        from engine import actions
        from tests.paired_score import PUBLIC
        path = PUBLIC.with_name("paired-20261219-r2") / "internal/harness/responses.json"
        raw = json.loads(path.read_bytes())[0]["arguments"]
        try:
            actions.PLAN.validate(raw)
        except ValueError as error:
            draft, field, previous = actions.editable_metadata(error)
            self.assertNotIn("hover", str(error))
        else:
            self.fail("A malformed list was accepted")
        self.assertEqual(field, "interactions")
        saved = json.loads(raw)
        self.assertEqual(saved["design"].pop(field), previous)
        self.assertEqual(draft, saved)
        draft["design"][field] = ["Inspect a row", "Focus a mark"]
        validate_plan(actions.PLAN.validate(json.dumps(draft)))

    def test_metadata_correction_is_generic_and_cannot_modify_the_plan(self):
        first = deepcopy(ANNUAL)
        first["design"]["objectives"] = [{"bad": "shape"}]
        result, _, _ = self.invoke([first, {"objectives": ["focus"]}, ANALYSIS, CODE, REVIEW])
        self.assertEqual(result["design"], {**ANNUAL["design"], "objectives": ["focus"]})
        for bad in ({"task": {}}, {"objectives": ["ok"], "scope": "different"},
                    {"objectives": ["ok"], "interactions": ["also"]}, {"objectives": None}):
            with self.subTest(bad=bad), patch("engine.agents.query") as sql, patch(
                "engine.agents.requests.post", side_effect=replies([first, bad])
            ) as http:
                with self.assertRaises(ValueError):
                    Run("Inspect the sample").run()
                self.assertEqual(http.call_count, 2)
                sql.assert_not_called()

    def test_multiple_invalid_fields_do_not_bypass_the_existing_plan_check(self):
        first = deepcopy(ANNUAL)
        first["design"].update(task=False, interactions={})
        result, sent, _ = self.invoke([first, ANNUAL, ANALYSIS, CODE, REVIEW])
        tool = sent.call_args_list[1].kwargs["json"]["tool_choice"]["function"]["name"]
        self.assertEqual(tool, "declare_plan")
        self.assertEqual(result["repairs"], 1)

    def test_measured_scale_returns_to_planner_without_recomputing(self):
        # Limit a real retrieved test card to five items. The query returns six.
        from engine.vis.retrieval import retrieve
        first = deepcopy(ANNUAL)
        del first["design"]["proposal"]

        def limited(*args):
            card = deepcopy(retrieve(*args)[0])
            card["size"].update(min=1, max=5)
            first["design"]["card"] = card["id"]
            return [card]

        changed_rows = deepcopy(ANNUAL["design"])
        changed_rows["marks"][0]["excluded"] = [
            dict(index=5, kind="filter", reason="omit the last item")
        ]
        with patch("engine.agents.query", wraps=query) as sql, patch("engine.agents.retrieve", limited):
            result, sent, browser = self.invoke([first, ANALYSIS, changed_rows, ANNUAL["design"], CODE, REVIEW])
        sql.assert_called_once()
        browser.assert_called_once()
        requests = [call.kwargs["json"] for call in sent.call_args_list]
        self.assertEqual([r["tool_choice"]["function"]["name"] for r in requests],
                         ["declare_plan", "execute_readonly", "revise_design", "revise_design",
                          "verify_render", "review_result"])
        feedback = json.loads(requests[2]["messages"][-1]["content"])
        self.assertEqual(feedback["counts"], {"counts": 6, "delta": 1, "trend": 1})
        self.assertIn("scale", feedback["fix"])
        self.assertNotIn("tables", feedback)
        self.assertIn("exclusions", requests[3]["messages"][-1]["content"])
        self.assertEqual(result["repairs"], 2)
        self.assertEqual(result["design"], ANNUAL["design"])
        self.assertEqual(result["scope"], ANNUAL["scope"])
        self.assertEqual(result["vis_ir"]["technique"]["status"], "proposed")
        self.assertEqual(result["queries"], ANALYSIS["queries"])
        edits = [e for e in result["trace"] if e["node"] == "Patch"]
        self.assertEqual([e["stage"] for e in edits], ["design"])

    def test_planner_can_correct_an_invalid_output_name_before_sql(self):
        conflict = deepcopy(ANNUAL)
        conflict["design"]["marks"][0]["table"] = "authors"
        result, sent, _ = self.invoke([conflict, ANNUAL, ANALYSIS, CODE, REVIEW])
        first, corrected, analyst = [json.loads(c.kwargs["json"]["messages"][-1]["content"])
                                     for c in sent.call_args_list[:3]]
        self.assertIn("authors", first["reserved_source_names"])
        previous = sent.call_args_list[1].kwargs["json"]["messages"][-2]
        self.assertEqual(json.loads(previous["tool_calls"][0]["function"]["arguments"]), conflict)
        self.assertIn("output table name", corrected["fix"])
        self.assertEqual(analyst["plan"], ANNUAL)
        self.assertNotIn("rejected_plan", analyst)
        repairs = [item for item in result["trace"] if item["node"] == "Repair"]
        self.assertEqual([e["stage"] for e in repairs], ["plan"])

    def test_planner_repair_is_bounded_and_clarifications_do_not_retry(self):
        clarify = {"mode": "clarify", "scope": "Which dataset?"}
        with patch("engine.agents.query") as sql:
            with patch("engine.agents.requests.post", side_effect=replies([{}, {}])) as post:
                with self.assertRaises(ValueError):
                    Run("Ask").run()
                self.assertEqual(post.call_count, 2)
            with patch("engine.agents.requests.post", side_effect=replies([clarify])) as post:
                with self.assertRaisesRegex(Stopped, "Which dataset"):
                    Run("Ask").run()
                post.assert_called_once()
            sql.assert_not_called()

    def test_planner_rejects_incomplete_contract(self):
        for field in ("options", "rationale", "selected", "primitives", "marks"):
            bad = deepcopy(ANNUAL)
            del bad["design"][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_plan(bad)
        bad = deepcopy(ANNUAL)
        bad["design"]["options"][1]["rejection"] = ""
        with self.assertRaisesRegex(ValueError, "rejecting"):
            validate_plan(bad)

    def test_no_budget_increase(self):
        for calls, tokens in ((9, 0), (0, 46000)):
            job = Run("unit")
            job.calls, job.tokens = calls, tokens
            with patch("engine.agents.requests.post") as post, self.assertRaises(Stopped):
                job.run()
            post.assert_not_called()
        with patch("engine.agents.requests.post", side_effect=replies([ANNUAL], 46001)), self.assertRaises(Stopped):
            Run("unit").run()
