import copy
from pathlib import Path
import json
import unittest

from pydantic import ValidationError
from engine.gates import Render, contract, evaluate


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"marks": [{"table": "points", "channels": {"r": "amount"}}]}
        self.expected = [{"table": "points", "fields": ["label"], "count": 2}]
        self.contract = contract(self.plan, self.expected)
        self.rows = {"points": [{"label": "a", "amount": 9}, {"label": "b", "amount": 5}]}
        self.view = dict(width=900, height=560, visible=2, issues=[],
                         bindings=[dict(table="points", total=2, visible=2, covered=2, accounted=1)],
                         encodings=[dict(table="points", channel="r", field="amount", ok=True)])
        self.checks = dict(visible=2, views=[self.view])

    def gate(self):
        return evaluate(self.contract, self.rows, self.checks)

    def test_schema_strict_and_representation_independent(self):
        doc = Render.model_json_schema()
        self.assertFalse(doc["additionalProperties"])
        self.assertIn("count", doc["$defs"]["Expected"]["required"])
        for bad in (True, -1, "2", 2.1):
            with self.assertRaises(ValidationError):
                Render(code="a", expected=[dict(self.expected[0], count=bad)])
        for invalid in ([], self.expected * 2, [dict(self.expected[0], table="other")]):
            with self.assertRaises(ValueError):
                contract(self.plan, invalid)

    def test_measured_data_and_locations(self):
        self.assertEqual(self.gate()["status"], "pass")
        self.rows["points"][0]["label"] = None
        outcome = self.gate()
        self.assertEqual(outcome["status"], "soft_optimize")
        self.assertEqual(outcome["tables"][0]["fields"]["label"]["null_rate"], .5)
        del self.rows["points"][0]["label"]
        self.assertEqual(self.gate()["failures"][0]["at"], "points.label")

    def test_secondary_viewport_mismatch_beats_soft_flags(self):
        self.view["issues"] = ["horizontal_scroll", "small_component", "label_overlap", "edge_crossings"]
        self.assertEqual(self.gate()["status"], "soft_optimize")
        phone = copy.deepcopy(self.view)
        phone["width"] = 390
        self.checks["views"].append(phone)
        phone["bindings"][0].update(visible=1, covered=1)
        phone["encodings"][0]["field"] = "something_else"
        report = self.gate()
        self.assertEqual(report["status"], "must_fix")
        self.assertEqual({e["kind"] for e in report["failures"]}, {"marks", "coverage", "encoding"})
        self.assertTrue(all(e["at"].startswith("render[390x560].points") for e in report["failures"]))

    def test_error_or_missing_measurements_fail_closed(self):
        for change in (dict(error="render:7 Unbound value"), dict(views=[]), dict(visible=0), dict(invalid=1)):
            self.assertEqual(evaluate(self.contract, self.rows, self.checks | change)["status"], "must_fix")
        del self.view["encodings"]
        self.assertEqual(self.gate()["failures"][0]["kind"], "encoding")

    def test_legacy_artifacts_have_no_invented_mark_counts(self):
        for number in range(1, 5):
            source = Path(f"docs/agent-runs/v4-20261218/q{number}.json")
            old = json.loads(source.read_text("utf8"))
            spec = contract(old["design"], [dict(table=m["table"], fields=list(old["tables"][m["table"]][0]),
                          count=len(old["tables"][m["table"]])) for m in old["design"]["marks"]])
            result = evaluate(spec, old["tables"], old["checks"])
            self.assertIn("marks", {r["kind"] for r in result["failures"]})
