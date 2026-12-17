"""Independently rebuild every endpoint, weight, source and count from gzip."""

import gzip
import json
import unittest
from collections import defaultdict
from itertools import combinations

from engine.compute import execute
from engine.data import ROOT, RELATIONS, prepare, profile, query
from engine.vis.dependencies import REGISTRY
from engine.vis.profile import DataProfiler
from engine.vis.retrieval import retrieve
from tests.scale import CASES


class PopulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prepare()
        cls.works = json.loads(gzip.decompress((ROOT / "data/works.json.gz").read_bytes()))

    def test_population_scale_filters_even_with_secondary_numeric_attribute(self):
        for key, question in CASES.items():
            p = DataProfiler.infer(question, profile())
            expected = 2601 if RELATIONS[key]["graph"]["directed"] else 6493
            self.assertEqual(p["items"], expected)
            candidates = retrieve(question, p, REGISTRY)
            self.assertTrue(candidates)
            self.assertTrue(all(c["renderer"] == "webgl" for c in candidates))

    def test_all_author_rows_and_unordered_pairs(self):
        result = query({}, projection="shared_works")
        refs, pairs = defaultdict(set), defaultdict(set)
        for wid, *_, people, _ in self.works:
            ids = sorted({p[0] for p in people if p[0]})
            for key in ids:
                refs[key].add(wid)
            for edge in combinations(ids, 2):
                pairs[edge].add(wid)
        self.assertEqual([n["id"] for n in result["entities"]], sorted(refs))
        for n in result["entities"]:
            self.assertEqual(n["works"], len(refs[n["id"]]))
            self.assertEqual(set(n["paper_ids"].split(",")), refs[n["id"]])
        self.assertEqual([(r["source"], r["target"]) for r in result["relations"]], sorted(pairs))
        for edge in result["relations"]:
            papers = pairs[edge["source"], edge["target"]]
            self.assertEqual(edge["paper_ids"].split(","), sorted(papers))
            self.assertEqual(edge["weight"], len(papers))
        self.assertEqual((len(refs), len(pairs)), (6493, 23080))
        self.assertEqual(len(refs.keys() - {v for pair in pairs for v in pair}), 12)

    def test_internal_direction_and_external_attributes(self):
        result = query({}, projection="internal_references")
        ids = {work[0] for work in self.works}
        refs = {work[0]: set(work[-1]) for work in self.works}
        pairs = {(source, target) for source, values in refs.items() for target in values & ids}
        self.assertEqual([x["id"] for x in result["entities"]], sorted(ids))
        for item in result["entities"]:
            key = item["id"]
            self.assertEqual(item["paper_ids"], key)
            self.assertEqual(item["internal_refs"], len(refs[key] & ids))
            self.assertEqual(item["external_refs"], len(refs[key] - ids))
        self.assertEqual([(e["source"], e["target"]) for e in result["relations"]], sorted(pairs))
        self.assertEqual([e["paper_ids"] for e in result["relations"]], [a + "," + b for a, b in sorted(pairs)])
        self.assertEqual(len(pairs), 6800)
        self.assertEqual(sum(len(r - ids) for r in refs.values()), 136254)
        self.assertEqual(len(ids - {v for pair in pairs for v in pair}), 435)

    def test_population_cannot_lift_sql_or_selection_limits(self):
        with self.assertRaisesRegex(ValueError, "Too many results"):
            query({"result": "SELECT author_id FROM authors"})
        with self.assertRaisesRegex(ValueError, "registered"):
            query({"result": "SELECT 1"}, projection="internal_references")
        with self.assertRaisesRegex(ValueError, "registered"):
            query({}, projection="unregistered")
        with self.assertRaisesRegex(ValueError, "selection"):
            query({}, selection={"years": [1]}, projection="shared_works")
        with self.assertRaisesRegex(ValueError, "Undirected"):
            execute({}, [{"op": "graph.components"}], projection="internal_references")
        with self.assertRaisesRegex(ValueError, "components or Louvain"):
            execute({}, [{"op": "graph.betweenness"}], projection="shared_works")
