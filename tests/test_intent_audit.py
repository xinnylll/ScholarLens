import unittest

from tests.intent import QUESTIONS, planner, scripted
from tests.intent_audit import read_labels, score_bounds, shortest_path_reference
from engine.design import validate_plan


class IndependentAuditTests(unittest.TestCase):
    def test_questions_and_design_contracts(self):
        self.assertEqual(len(QUESTIONS), 3)
        for i, q in enumerate(QUESTIONS):
            plan = planner(i)
            validate_plan(plan)
            self.assertEqual(plan["goal"], q)
            self.assertEqual(plan["mode"], "reuse" if i == 2 else "query")
        self.assertIn("picked_annual", scripted(1)[1]["queries"]["people"])
        self.assertNotIn("2019", scripted(1)[1]["queries"]["people"])
        self.assertEqual(len(scripted(2)), 3)

    def test_midpoint_and_endpoints(self):
        lo, hi = score_bounds(5, 10)
        self.assertAlmostEqual(lo, 0.236593090512564, places=10)
        self.assertAlmostEqual(lo + hi, 1)
        self.assertEqual(score_bounds(0, 5)[0], 0)
        self.assertEqual(score_bounds(5, 5)[1], 1)

    def test_fractional_paths_and_an_isolate(self):
        adjacent = {"A": {"B", "C"}, "B": {"A", "D"}, "C": {"A", "D"},
                    "D": {"B", "C"}, "E": set()}
        components, scores = shortest_path_reference(sorted(adjacent), adjacent)
        self.assertEqual(components["E"], 2)
        self.assertEqual(scores["E"], 0)
        for k in "ABCD":
            self.assertAlmostEqual(scores[k], 1 / 12)

    def test_wrong_labels_and_duplicate_marks_are_rejected(self):
        display = dict(marks=[dict(bind="sample:0", label="exact 4")],
                       text=[["estimate", "4.00"]], offline_keyboard=True)
        def verify(data):
            read_labels(data, {"estimate":"4.00"}, {"sample:0":"exact 4"})
        verify(display)
        for key, replacement in (("text", [["estimate", "4.01"]]),
                                 ("marks", [dict(bind="sample:0", label="exact 5")]),
                                 ("marks", display["marks"]*2)):
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "Intent audit"):
                verify({**display,key:replacement})
