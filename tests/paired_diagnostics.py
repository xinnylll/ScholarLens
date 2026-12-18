"""Offline component checks on R2. Never replace a response or revise a score."""

import json
import os
from unittest.mock import patch

from engine import actions
from engine.agents import Run, Stopped, VerificationError
from engine.data import prepare, query
from engine.frame import validate
from scripts.intent_live import read
from scripts.paired import REPEAT, protocol
from tests.intent_audit import check
from tests.paired_score import PUBLIC, matches, signal, verify

ARCHIVE = PUBLIC.with_name(REPEAT.name)


def original_queries():
    """Re-execute first SQL even when the system never delivered a figure."""
    reference = verify(ARCHIVE)["reference"]
    for _, case, _, arm in protocol():
        name = case["id"]
        responses = read(ARCHIVE/name/arm/"responses.json")
        if arm == "direct":
            statement = json.loads(responses[0]["content"])
            queries = {"answer": statement["sql"]}
        else:
            entry, = [r for r in responses if r["function"] == "execute_readonly"]
            statement = json.loads(entry["arguments"])
            check(not any(statement.get(k) for k in ("projection", "operators", "enrichments")),
                  "R2 table needs more than SQL")
            queries = statement["queries"]
        tables = query(queries)
        check(matches(tables["answer"], reference[name]), f"First SQL mismatch {name}/{arm}")
        yield (name, arm), (tables, responses)


def exercise_repairs(old):
    """Only decisions after the recorded failures are fixtures. Run real SQL and Chrome."""
    from tests.tool_replies import reply
    with patch("engine.agents.configuration", return_value=(
            {"provider": "mock", "model": "fixtures", "live": True}, "fixture-only", "https://invalid.example"
    )), patch.dict(os.environ, {"SL_TOOL_MODE": "functions"}):
        for name in ("internal", "bibliography"):
            tables, responses = old[name, "harness"]
            plan, analysis = [json.loads(r["arguments"]) for r in responses[:2]]
            queue = [("declare_plan", plan)]
            if name == "internal":
                descriptions = list(plan["design"]["interactions"].values())
                queue.append(("patch_metadata", dict(interactions=descriptions)))
            queue.append(("execute_readonly", analysis))
            if name == "bibliography":
                original = json.loads(responses[2]["arguments"])
                queue += [("verify_render", original),
                          ("confirm_dependency", dict(approve=True, reason="Fixture approval")),
                          ("review_result", dict(decision="pass", note="Offline", caption="Fixture only"))]

            def respond(role, payload):
                tool = payload["tool_choice"]["function"]["name"]
                if not queue and name == "internal" and tool == "verify_render":
                    raise Stopped("Reached renderer")
                expected, content = queue.pop(0)
                check(tool == expected, f"repair dispatch {tool} / {expected}")
                return reply(content, payload)

            meta = read(ARCHIVE/name/"harness/attempt.json")
            runner = Run(meta["question"])
            with patch.object(runner, "send", side_effect=respond), patch("engine.agents.query", wraps=query) as sql:
                if name == "internal":
                    try:
                        runner.run()
                    except Stopped as exc:
                        check(str(exc) == "Reached renderer", "stop at unrecorded program")
                    else:
                        raise AssertionError("No renderer was recorded for this failure")
                    decision = next(e["design"] for e in runner.trace if e["node"] == "Planner decision")
                    check(decision == {**plan["design"], "interactions": descriptions}, "field patch only")
                else:
                    doc = runner.run()
                    check(doc["code"] == original["code"] and doc["tables"] == tables, "reused program/data")
                    check(doc["design"] == {**plan["design"], "libraries":["d3"]}, "library change only")
                    check(signal(doc, verify(ARCHIVE)["reference"][name])["pass"], "real browser after fixture approval")
                sql.assert_called_once()
                check(not queue and runner.repairs.used == 1, "one correction")
            print(name, "one simulated repair, one actual SQL execution. Not a new model result.")


def main():
    prepare()
    with patch("requests.sessions.Session.request", side_effect=AssertionError("No provider in diagnostics")):
        old = dict(original_queries())
        check(len(old) == 12, "complete original pairs")
        print("All 12 initial SQL answers agree with the raw-snapshot counts.")
        _, direct = old["topics", "direct"]
        try:
            validate(json.loads(direct[0]["content"])["code"])
        except ValueError as exc:
            check("bounded counter loop on line 5" in str(exc), "direct loop policy")
        else:
            raise AssertionError("R2 loop diagnostic changed")
        _, internal = old["internal", "harness"]
        try:
            actions.PLAN.validate(internal[0]["arguments"])
        except ValueError as exc:
            check("design.interactions" in str(exc), "early schema error")
        else:
            raise AssertionError("R2 malformed plan accepted")
        print("The original loop remains rejected. The malformed plan is now rejected before SQL.")

        tables, records = old["bibliography", "harness"]
        plan = json.loads(records[0]["arguments"])["design"]
        drawing = json.loads(records[2]["arguments"])
        runner = Run("Offline component check")
        try:
            runner._verify(drawing, tables, plan, None, None, None)
        except VerificationError as exc:
            check(exc.checks.get("missing_host_aliases") == {"d3": (20,)}, "dependency location")
        else:
            raise AssertionError("R2 dependency diagnostic changed")
        amended = {**plan, "libraries": ["d3"]}
        checks, gate, contract = runner._verify(drawing, tables, amended, None, None, None)
        candidate = dict(tables=tables, checks=checks, gate=gate, contract=contract)
        expected = verify(ARCHIVE)["reference"]["bibliography"]
        check(signal(candidate, expected)["pass"], "unchanged program after dependency correction")
        check(runner.calls == 0, "offline only")
        print("With only the missing dependency, the same 5 marks pass at 3 sizes. No score changed.")
        exercise_repairs(old)


if __name__ == "__main__":
    main()
