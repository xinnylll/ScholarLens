import unittest

from tests.intent import QUESTIONS, contrast_caption, planner, scripted
from tests.intent_audit import check_review, read_labels, score_bounds, shortest_path_reference, yearly_reference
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

    def test_incompatible_conclusions_cannot_pass(self):
        previous = None
        for start, end, expectation in ((40, 41, "包含零"), (11, 68, "占比上升"),
                                        (68, 11, "占比下降"), (0, 0, "不可计算")):
            works = []
            for year, count in [(2019, start), (2024, end)]:
                for i in range(80):
                    orgs = [["I1"]] + ([["I2"]] if i < count else [])
                    works.append([str(i), "", year, None, 0, "", [["A", "A", orgs]], []])
            _, contrast, trend = yearly_reference(works)
            text = contrast_caption(contrast, trend)
            self.assertIn(expectation, text)
            check_review(text, contrast, trend)
            if previous is not None:
                with self.assertRaisesRegex(ValueError, "endpoint"):
                    check_review(previous, contrast, trend)
            previous = text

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

    def test_independent_component_area_ignores_isolates_and_detects_changed_evidence(self):
        from tests.layout_reference import footprint

        rows = [{"k": i, "n": f"Station {i}"} for i in range(9)]
        edges = [{"a": k, "b": k+1} for k in range(7)]
        roles = dict(table="v", key="k", edges="e", source="a", target="b")
        doc = dict(network=roles, tables={"v":rows, "e":edges},
                   design={"marks":[dict(table="v", labelField="n")]})
        marks = [dict(key=f"v:{i}", plot=0, bounds=[20+i*10,10+i*5,30+i*10,20+i*5]) for i in range(8)]
        marks.append(dict(key="v:8", plot=0, bounds=[180,70,190,80]))
        text = dict(value="Station 2", tick=False, plot=0, font=12, box=[22,12,77,30])
        scene = dict(plots=[[20,0,220,100]], width=200, height=100, horizontal=0,
                     marks=marks[::-1], text=[text, text, dict(text,value="Station 3",font=8)])
        record = dict(rule=1, nodes=8, components=2, isolates=1, edges=7,
                      plot=[20,0,200,100], bounds=[20,10,100,55], share=.2, direct_names=1)
        view = {"network":{"component":record}, "layout":{"horizontal_scroll_px":0}}
        self.assertEqual(footprint(scene,doc,view)["direct_names"], ["Station 2"])
        for field in ("share", "nodes", "edges", "direct_names"):
            bad = dict(view, network={"component":dict(record, **{field:0})})
            with self.subTest(field=field), self.assertRaises(ValueError):
                footprint(scene,doc,bad)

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
