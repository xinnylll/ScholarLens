import sqlite3
import unittest

from engine.compute import execute
from engine.data import prepare
from engine.design import validate_inputs
from engine.enrichment import enrich
from engine.repairs import apply_patch
from tests.test_compute import GRAPH, triangles


class EnrichmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prepare()
        cls.computed = execute(triangles(), GRAPH).tables

    def test_read_measurement_and_preserve_row_identity(self):
        sql = "SELECT t.*, dense_rank() OVER (ORDER BY t.betweenness DESC) AS position FROM prev_points t ORDER BY t.rowid"
        data, log = enrich(self.computed, {"points":sql})
        for before, after in zip(self.computed["points"],data["points"],strict=True):
            self.assertEqual(after, dict(before, position=after["position"]))
            self.assertNotIn("position", before)
            self.assertEqual(after["position"], 1 + len({r["betweenness"] for r in data["points"]
                                                          if r["betweenness"] > before["betweenness"]}))
        self.assertEqual(log[0]["fields"],["position"])
        self.assertEqual(log[0]["rows"],len(data["points"]))

    def test_no_masking_real_outputs_or_escaping_sql(self):
        for query in ["SELECT t.*, 1 AS n FROM prev_points t ORDER BY t.rowid DESC",
                      "SELECT t.*, 1 AS n FROM prev_points t LIMIT 1",
                      "SELECT t.*, 1 AS betweenness FROM prev_points t",
                      "SELECT 0 AS id FROM prev_points",
                      "SELECT t.*, random() AS n FROM prev_points t",
                      "DELETE FROM papers"]:
            with self.subTest(query=query), self.assertRaises((ValueError, sqlite3.Error)):
                enrich(self.computed, {"points":query})
        with self.assertRaisesRegex(ValueError, "only nulls"):
            validate_inputs(dict(needs=[], design=dict(marks=[dict(table="t", channels={"r":"v"})])),
                            {"t":[{"v":None}]}, [])

    def test_optional_enrichment_can_be_added_then_locally_patched(self):
        base = {"queries":{"t":"SELECT year FROM papers"}}
        new = {"enrichments":{"t":"SELECT t.*, year+1 AS n FROM prev_t t ORDER BY t.rowid"}}
        after, _ = apply_patch(base, new, sql=True)
        with self.assertRaisesRegex(ValueError, "existing enrichment"):
            apply_patch(after, new, sql=True)
        fixed, _ = apply_patch(after, dict(edits=[dict(target="enrichments",table="t",
                                                     find="year+1", replace="year-1")]), sql=True)
        self.assertIn("year-1",fixed["enrichments"]["t"])
        self.assertEqual(fixed["queries"], base["queries"])
