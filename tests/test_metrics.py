import threading
import unittest
from copy import deepcopy
from unittest.mock import patch

from engine.agents import Run, VerificationError, baseline_for, fingerprint
from engine.data import prepare
from engine.design import validate_inputs, validate_plan
from tests.test_workflow import ANALYSIS, ANNUAL, CODE, REVIEW, PATCH
from tests.tool_replies import replies, fake_browser


class MetricContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prepare()

    def test_highlight_requires_valid_color_distinct_literals_and_matching_bound_rows(self):
        draft = deepcopy(ANNUAL)
        draft["needs"] = []
        mark = draft["design"]["marks"][0]
        mark["channels"]["stroke"] = "place"
        focus = dict(type="highlight", values=["North", "South"], color="#B46502")
        mark["scales"] = {"stroke":focus}
        rows = {"counts":[dict(rate=i, place=name) for i, name in enumerate(["North", "East", "South"])]}
        validate_plan(draft)
        validate_inputs(draft, rows, [])
        for delta in (dict(color=""), dict(values=[]), dict(values=["a","a"]), dict(values=[None]),
                      dict(values=[True]), dict(values=[float("inf")]), dict(values=[" "]),
                      dict(color="transparent"), dict(color="rgb(256, 20, 4)"), dict(palette={})):
            mark["scales"]["stroke"] = {**focus, **delta}
            with self.subTest(delta=delta), self.assertRaisesRegex(ValueError, "highlight"):
                validate_plan(draft)
        for absent in [["West"],["North","West"],["North","East","South"]]:
            mark["scales"]["stroke"] = {**focus, "values":absent}
            with self.assertRaisesRegex(ValueError, "highlight"):
                validate_inputs(draft, rows, [])
        for values in [[1], [2.5]]:
            mark["scales"]["stroke"] = {**focus, "values":values}
            validate_plan(draft)
            validate_inputs(draft, {"counts":[dict(rate=i, place=name) for i,name in enumerate([1,2.5,"1"])]}, [])

    def test_compare_binds_the_same_order_and_semantics(self):
        tables = {"n": [dict(k=0), dict(k=1)], "e": [dict(u=0, v=1, w=3)]}
        graph = dict(table="n", key="k", edges="e", source="u", target="v", weight="w")
        base = dict(id="A", tables=tables, fingerprint=fingerprint(tables),
                    checks=dict(views=[{"width": 900}]),
                    vis_ir=dict(data_abstraction=dict(network=graph)))
        self.assertEqual(baseline_for(tables, base, graph)["id"], "A")
        self.assertIsNone(baseline_for(tables, base, dict(graph, directed=True)))
        self.assertIsNone(baseline_for(tables, base, dict(graph, weight="other")))
        for changed in (dict(tables, n=tables["n"][::-1]), dict(tables, e=[dict(u=0, v=1, w=4)])):
            self.assertIsNone(baseline_for(changed, base, graph))
            # Even a forged fingerprint must not align different rows.
            self.assertIsNone(baseline_for(changed, dict(base, fingerprint=fingerprint(changed)), graph))

    def test_declaration_rejects_ambiguous_scales_and_row_exceptions(self):
        for delta in (dict(excluded=[dict(index=2, kind="filter", reason="")]),
                      dict(excluded=[dict(index=-1, kind="filter", reason="Invalid")]),
                      dict(scales={"width": dict()}),
                      dict(scales={"y": dict(type="linear", domain=[1, 1], range=[0, 55])}),
                      dict(scales={"y": dict(type="sqrt", domain=[-1, 1], range=[1, 2])}),
                      dict(scales={"y": dict(type="linear", domain=[0, 1], range=[1, 2], tolerance=1)})):
            case = deepcopy(ANNUAL)
            case["design"]["marks"][0].update(delta)
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                validate_plan(case)
        case = deepcopy(ANNUAL)
        case["design"]["axis"] = dict(compare=True, interval=["low95", "high95"], discrete=True)
        validate_plan(case)
        del case["design"]["axis"]["interval"]
        with self.assertRaisesRegex(ValueError, "endpoints"):
            validate_plan(case)

    def test_named_entity_contract_is_optional_and_resolved_before_rendering(self):
        draft = deepcopy(ANNUAL)
        draft["needs"] = []
        glyph = draft["design"]["marks"][0]
        rows = {"counts": [{"rate": 0.3}]}
        validate_inputs(draft, rows, [])
        for invalid in ("  ", None, [], 8):
            glyph["labelField"] = invalid
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "direct label"):
                validate_plan(draft)
        glyph["labelField"] = "place"
        validate_plan(draft)
        with self.assertRaisesRegex(ValueError, "Missing label field counts.place"):
            validate_inputs(draft, rows, [])
        rows["counts"][0]["place"] = "Southport"
        validate_inputs(draft, rows, [])

    def test_measurement_prompt_is_task_neutral(self):
        from engine.agents import PLAN, VIS, PROMPT_VERSION
        self.assertNotEqual(PROMPT_VERSION, "v3")
        for fragment in ("group membership", "bridge scores", "bridges between groups",
                         "louvain", "betweenness", "coauthor", "2022", "active_authors"):
            self.assertNotIn(fragment, PLAN.casefold())
        self.assertIn("operator_catalog", PLAN)
        self.assertIn("labelField", PLAN)
        self.assertIn("labelField", VIS)
        self.assertIn("language of the question", VIS)

    def test_long_failed_renderer_is_not_repeated_or_silently_cut_in_half(self):
        from engine.agents import repair_context
        self.assertEqual(repair_context("short", "failure"), {"lastCode":"short"})
        program = "\n".join(f"const item{i}={i}" for i in range(900))
        result = repair_context(program, "Use a bounded counter loop on line 145")
        self.assertIn("145 const item144=144", result["rejectedExcerpt"])
        self.assertEqual(len(result["rejectedExcerpt"].splitlines()), 5)
        self.assertNotIn("item148", result["rejectedExcerpt"])
        self.assertNotIn("lastCode", result)
        for warning in ("layout issue", "on line 0", "on line 989"):
            self.assertIn("lastCodeOmitted", repair_context(program, warning))

    def test_measurements_survive_repair(self):
        failed = {"views": [{"width": 390, "issues": ["encoding"]}], "error": "390 binding error"}
        ok = fake_browser({"counts":[{}]*6}, CODE, design=ANNUAL["design"])
        with patch("engine.agents.configuration", return_value=(
            dict(provider="mock", model="fixture", live=True), "mock", "http://127.0.0.1/"
        )), patch("engine.agents.requests.post", side_effect=replies(
            (ANNUAL, ANALYSIS, CODE, PATCH, REVIEW)
        )), patch("engine.agents.preflight", side_effect=[VerificationError(failed), ok]):
            d = Run("Compare annual changes", cancel=threading.Event()).run()
        self.assertEqual([e["checks"] for e in d["trace"] if e["node"] == "Verifier"], [failed, ok])
        self.assertEqual(d["checks"], ok)
        self.assertEqual(d["calls"], 5)
