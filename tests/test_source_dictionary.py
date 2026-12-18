"""Relational grain and lineage checks for the shared OpenAlex dictionary. No model."""
from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from engine import data
from scripts.fetch import compact
from scripts.intent_live import digest
from scripts.paired import direct_context


class SourceDictionaryTests(TestCase):
    def test_source_rows_and_distinct_ids_have_different_meanings(self):
        inst = {"id": "I1", "display_name": "One", "country_code": None}

        def entry(aid, affiliations):
            return {"author": {"id": aid, "display_name": "Byline"}, "institutions": affiliations}

        def work(pid, people, refs):
            return compact({"id": pid, "title": "test", "publication_year": 2020, "doi": None,
                            "primary_topic": None, "cited_by_count": 0, "authorships": people,
                            "referenced_works": refs})

        rows = [work("W1", [entry("A1", [inst, inst]), entry("A1", []), entry(None, [inst])],
                     ["W2", "W2", "W3"]),
                work("W2", [], [])]
        zipped = gzip.compress(json.dumps(rows).encode())
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "data").mkdir()
        (root / "data/works.json.gz").write_bytes(zipped)
        with patch.multiple(data, ROOT=root, DB=root / "test.db", META={"sha256": digest(zipped)}):
            data.prepare()
            with closing(sqlite3.connect(data.DB)) as db:
                self.assertEqual(db.execute("SELECT team_size, institutions, missing_affiliations "
                                            "FROM papers ORDER BY paper_id").fetchall(), [(3, 1, 1), (0, 0, 0)])
                self.assertEqual(db.execute("SELECT * FROM credits").fetchall(), [("W1", "A1")])
                self.assertEqual(db.execute("SELECT works,home FROM authors").fetchall(), [(1, "One")])
                self.assertEqual(db.execute("SELECT country FROM affiliations").fetchall(), [(None,)])
                self.assertEqual(db.execute("SELECT * FROM refs ORDER BY cited_id").fetchall(),
                                 [("W1", "W2"), ("W1", "W3")])
            description = direct_context("Read metadata")["dictionary"]
            self.assertEqual(description, data.NOTES)
            for clause in ("length of the source authorships list", "before ID filtering or deduplication",
                           "resolved IDs only", "distinct directed (paper_id,cited_id)"):
                self.assertIn(clause, description)

    def test_author_counts_against_every_input_list(self):
        data.prepare()
        payload = (data.ROOT / "data/works.json.gz").read_bytes()
        self.assertEqual(digest(payload), data.META["sha256"])
        records = json.loads(gzip.decompress(payload))
        expected = {work[0]: (len(work[6]), len({aid for aid, _, _ in work[6] if aid}))
                    for work in records}
        with closing(sqlite3.connect(data.DB.as_uri() + "?mode=ro", uri=True)) as db:
            actual = {pid: (n, authors) for pid, n, authors in db.execute(
                "SELECT p.paper_id,p.team_size,COUNT(c.author_id) "
                "FROM papers p LEFT JOIN credits c ON p.paper_id=c.paper_id GROUP BY p.paper_id")}
        self.assertEqual(actual, expected)
        # These descriptive figures are tied to this pinned public snapshot only.
        raw = {pid for pid, (n, _) in expected.items() if n == 1}
        resolved = {pid for pid, (_, n) in expected.items() if n == 1}
        self.assertEqual(sum(n for n, _ in actual.values()), 12428)
        self.assertEqual(sum(not aid for w in records for aid, _, _ in w[6]), 515)
        self.assertEqual(sum(a != b for a, b in actual.values()), 397)
        self.assertEqual((len(raw), len(resolved), len(raw - resolved), len(resolved - raw)), (35, 48, 1, 14))
