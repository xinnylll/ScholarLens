"""Independent small answers and perturbations of labels, rows and selected fields."""

from copy import deepcopy
from math import sqrt
import unittest
from unittest.mock import patch

from engine.files.measures import calculate
from engine.files.planner import METHODS, plan
from engine.files.reader import FileError, read


def table(lines):
    return read(".csv", lines.encode(), None)


def check(lines, question="", cfg=None, indices=None):
    data = table(lines)
    before = deepcopy(data)
    intent = plan(data, question, cfg, indices)
    result = calculate(intent)
    assert before == data
    return intent, result


class FileMeasureTests(unittest.TestCase):
    def test_registry_and_rank_do_not_depend_on_the_filename_or_saved_material(self):
        from engine.files.measures import OPERATIONS
        self.assertEqual(set(METHODS), set(OPERATIONS))
        with patch("requests.post", side_effect=AssertionError), patch("engine.agents.Run.ask", side_effect=AssertionError):
            data = table("w,v,site\n2,3,A\n4,7,B\n6,11,B\n")
            a = plan(dict(data, name="invoices.xlsx"))
            b = plan(dict(data, name="something-else.csv"))
            self.assertEqual(a.config, b.config)
            self.assertEqual(a.config["method"], "pairs")
            self.assertAlmostEqual(calculate(a).facts["pearson"], 1)
            self.assertEqual(calculate(a).tables, calculate(b).tables)

    def test_series_sorts_groups_and_recomputes_direction(self):
        src = "year,units\n2024,6\n2018,20\n2023,8\n2024,4\n"
        intent, a = check(src)
        self.assertEqual(intent.config["method"], "series")
        self.assertEqual(a.members["observations"], [[1], [2], [0, 3]])
        self.assertEqual(a.facts["change"], -15)
        self.assertIn("decreased by 15", a.caption)
        self.assertTrue(a.tables["observations"][1]["gap"])
        for outcome, word in ((1, "increased"), (5, "no net change")):
            _, b = check(src.replace("2018,20", f"2018,{outcome}"))
            self.assertIn(word, b.caption)
        _, b = check(src, "sum trend")
        self.assertEqual(b.facts["change"], -10)
        _, c = check("date,cost\n2026-01-01,10\n2026-01-07,4\n2026-02-01,2\n", "每月总和趋势")
        self.assertEqual([r["value"] for r in c.tables["observations"]], [14, 2])
        with self.assertRaises(FileError):
            check(src, "monthly trend")

    def test_change_fields_filter_and_pool_other_labels_without_discarding_rows(self):
        lines = "city,cost,units\nA,3,1\nB,10,2\nA,5,100\nA,80,3\nB,,1000\n"
        intent, a = check(lines, "Compare median cost across city")
        self.assertEqual(intent.config["method"], "compare")
        self.assertEqual(a.facts["excluded"], 1)
        self.assertEqual(a.facts["peakShown"], 10)
        _, b = check(lines, cfg=dict(method="compare", x=0, y=2, stat="sum"), indices=[1, 2, 3])
        self.assertEqual(b.facts["peakShown"], 103)
        self.assertEqual(b.members["observations"][0], [2, 3])
        _, c = check("type,val\n" + "".join(f"A{i},{i}\n" for i in range(22)),
                     cfg=dict(method="compare", x=0, y=1, stat="mean"))
        self.assertEqual(c.facts["groups"], 22)
        self.assertEqual(c.facts["used"], 22)
        self.assertEqual(len(c.tables["observations"]), 14)
        ids = c.members["observations"][-1]
        self.assertEqual(c.tables["observations"][-1]["value"], sum(ids)/len(ids))
        self.assertIn("recalculated", c.notes[0])

    def test_distribution_uses_every_inclusive_boundary_once(self):
        a, result = check("calories\n0\n1\n2\n3\n4\n5\n6\n7\n")
        self.assertEqual(a.config["method"], "distribution")
        self.assertEqual(result.members["observations"], [[0, 1], [2, 3], [4, 5], [6, 7]])
        self.assertEqual(result.facts["median"], 3.5)
        _, b = check("calories\n2\n2\n2\n")
        self.assertEqual(b.facts["bins"], 1)
        self.assertEqual(b.tables["observations"][0]["value"], 3)
        _, c = check("date,visits\n2000,3\n2001,2\n", "visits distribution")
        self.assertEqual(c.facts["median"], 2.5)

    def test_correlation_is_preaggregation_and_not_chosen_for_its_strength(self):
        a, r = check("x,y,z,w\n3,2,1,A\n3,2,1,B\n1,4,3,A\n2,,4,A\n1,1,3,A\n")
        self.assertEqual((a.config["x"], a.config["y"]), (0, 1))
        self.assertEqual(r.facts["pairs"], 4)
        self.assertEqual(len(r.tables["observations"]), 3)
        self.assertAlmostEqual(r.facts["pearson"], -1/sqrt(4*4.75))
        _, degenerate = check("a,b\n1,4\n1,4\n", cfg={"method": "pairs"})
        self.assertIsNone(degenerate.facts["pearson"])
        self.assertIn("undefined", degenerate.caption)
        _, many = check("a,b\n" + "".join(f"{i},{2*i}\n" for i in range(2000)))
        self.assertTrue(many.facts["pooled"])
        self.assertAlmostEqual(many.facts["pearson"], 1)
        self.assertEqual(many.facts["used"], 2000)

    def test_categorical_labels_repeated_and_unique(self):
        _, a = check("place\n甲\n乙\n甲\n乙\n")
        self.assertEqual(a.facts["tiesShown"], 2)
        self.assertIn("same", a.caption)
        p, b = check("area,kind\n甲,A\n乙,B\n甲,A\n甲,B\n")
        self.assertEqual(p.config["method"], "crosstab")
        self.assertEqual(b.facts["nonempty"], 3)
        self.assertEqual(b.facts["peak"], 2)
        p, c = check("name\n" + "".join(f"ID{i}\n" for i in range(100)))
        self.assertEqual(p.config["method"], "counts")
        self.assertEqual(c.facts["used"], 100)
        self.assertEqual(len(c.members["observations"][-1]), 87)

    def test_binomial_constraints_provenance_and_wilson_values(self):
        lines = "batch,successes,trials\nA,1,2\nB,1,9\nA,3,8\n"
        p, r = check(lines)
        self.assertEqual(p.config["method"], "rates")
        group = r.tables["observations"][0]
        self.assertAlmostEqual(group["rate"], .4)
        self.assertAlmostEqual(group["low95"], .16818033)
        self.assertAlmostEqual(group["high95"], .68732623)
        self.assertEqual(r.members["observations"], [[0, 2], [1]])
        for bad in ("3,2", "-1,4", "0,0", "0.3,1"):
            with self.assertRaises(FileError):
                check(lines.replace("1,2", bad))

    def test_undirected_aggregation_uses_operators_and_preserves_all_incidents(self):
        lines = "source,target,weight\na,b,2\nb,a,1\nb,c,1\nd,e,2\n"
        p, r = check(lines)
        self.assertEqual(p.config["method"], "connections")
        self.assertEqual((r.facts["components"], r.facts["links"], r.facts["nodes"]), (2, 3, 5))
        self.assertEqual([r["op"] for r in r.trace], ["graph.components", "graph.louvain", "graph.betweenness"])
        self.assertEqual(r.trace[1]["seed"], 42)
        self.assertAlmostEqual(r.facts["peak"], 1/6)
        self.assertIn("Node b", r.caption)
        self.assertEqual(r.tables["links"][0]["weight"], 3)
        self.assertEqual(r.members["links"][0], [0, 1])
        self.assertEqual(r.members["entities"][1], [0, 1, 2])
        _, b = check(lines.replace("b,c,1", "c,a,1"))
        self.assertIn("Node a", b.caption)
        with self.assertRaises(FileError):
            check(lines.replace("b,c,1", "c,c,1"))

    def test_manual_controls_and_unsupported_cases(self):
        lines = "x,y\n1,2\n3,4\n"
        for cfg in ({"x": -1}, {"x": True}, {"x": 0, "y": 0}, {"y": "script"}, {"method": "invented"},
                    {"stat": "executable"}, {"method": "rates"}, {"query": "select"}, {"z": 3}):
            with self.assertRaises(FileError):
                check(lines, cfg=cfg)
        with self.assertRaises(FileError):
            check(lines, indices=[0, 0])
        with self.assertRaises(FileError):
            check("cost\nNA\nnull\n")
        with self.assertRaises(FileError):
            check("a,b\nnorth,50%\nsouth,60%\n", cfg={"method": "compare", "stat": "sum"})
        intent, _ = check(lines, "Predict the future?")
        self.assertIn("No supported", intent.warnings[0])
