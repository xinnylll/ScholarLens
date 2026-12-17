import threading
import unittest
from copy import deepcopy
from unittest.mock import patch

from engine.agents import Run, VerificationError, baseline_for, fingerprint
from engine.data import prepare
from engine.design import validate_plan
from tests.test_workflow import ANALYSIS, ANNUAL, CODE, REVIEW, reply


class MetricContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prepare()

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

    def test_measurements_survive_repair(self):
        failed = {"views": [{"width": 390, "issues": ["encoding"]}], "error": "390 binding error"}
        ok = {"views": [{"width": 390, "issues": []}], "visible": 6, "clipped": 0}
        with patch("engine.agents.configuration", return_value=(
            dict(provider="mock", model="fixture", live=True), "mock", "http://127.0.0.1/"
        )), patch("engine.agents.requests.post", side_effect=[
            reply(x) for x in (ANNUAL, ANALYSIS, CODE, CODE, REVIEW)
        ]), patch("engine.agents.preflight", side_effect=[VerificationError(failed), ok]):
            d = Run("Compare annual changes", cancel=threading.Event()).run()
        self.assertEqual([e["checks"] for e in d["trace"] if e["node"] == "Verifier"], [failed, ok])
        self.assertEqual(d["checks"], ok)
        self.assertEqual(d["calls"], 5)
