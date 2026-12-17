"""Mutation checks for the recorded Sol case. No network requests."""

from contextlib import redirect_stdout
from copy import deepcopy
import gzip
from io import StringIO
import json
from pathlib import Path
from unittest import TestCase

from tests.live_audit import (
    DATA, annual_reference, graph_reference, public_audit, read, verify_bindings, verify_receipts,
)
from scripts.release_intent import clean, embedded, normalize_nonce
from engine.frame import frame, offline


RELEASE = Path("docs/agent-runs/v3-20261218")


class RecordedStudyTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.works = json.loads(gzip.decompress(DATA.read_bytes()))
        cls.results = [read(RELEASE / f"q{i}.json") for i in range(1, 4)]
        cls.displays = [read(RELEASE / f"q{i}.display.json") for i in range(1, 4)]
        cls.attempts = read(RELEASE / "attempts.json")
        cls.receipts = read(RELEASE / "receipts.json")

    def test_archive_recalculated_from_source_works(self):
        with redirect_stdout(StringIO()):
            manifest = public_audit(RELEASE)
        self.assertEqual(manifest["turns"], [1, 2, 3])
        self.assertEqual(manifest["responses"], sum(r.get("http") == 200 for r in self.receipts))
        self.assertIsNone(manifest["cost_usd"])
        self.assertTrue(all(r["requested_model"] == "gpt-6.2-sol" for r in self.receipts))

    def test_exports_match_original_programs_even_with_fresh_csp_nonces(self):
        for i, doc in enumerate(self.results, 1):
            for suffix, expected in (("html", offline(doc)), ("embed.html", embedded(frame(doc)))):
                actual = (RELEASE / f"q{i}.{suffix}").read_bytes().decode()
                self.assertTrue(normalize_nonce(expected) == normalize_nonce(actual), f"q{i}.{suffix}")
                clean(actual)

    def test_changed_code_and_dropped_receipt_are_rejected(self):
        d = deepcopy(self.results[0])
        meta = next(a for a in self.attempts if a["run_id"] == d["id"])
        with self.assertRaisesRegex(ValueError, "receipt sequence"):
            verify_receipts(d, meta, self.receipts[1:], 1)
        d["code"] += " "
        with self.assertRaisesRegex(ValueError, "renderer content"):
            verify_receipts(d, meta, self.receipts, 1)

    def test_wrong_classifiable_denominator_or_provenance_fails(self):
        for field in ("total_papers", "classifiable_papers", "unknown_papers", "paper_ids"):
            doc = deepcopy(self.results[0])
            row = doc["tables"]["annual"][0]
            row[field] = "W0" if field == "paper_ids" else row[field]+1
            with self.subTest(field=field), self.assertRaises(ValueError):
                annual_reference(self.works, doc, self.displays[0])

    def test_changed_figure_and_copied_selection_fail(self):
        for key in ("label", "interval", "sequence", "direction"):
            display = deepcopy(self.displays[0])
            doc = deepcopy(self.results[0])
            if key == "label":
                display["marks"][0]["label"] += " 999"
            elif key == "interval":
                display["intervals"][0]["top"] += 12
            elif key == "sequence":
                display["sequence"] = [display["selection"]]
            else:
                doc["caption"] = doc["caption"].replace("低", "高")
            with self.subTest(key=key), self.assertRaises(ValueError):
                annual_reference(self.works, doc, display)
        display["marks"].pop()
        with self.assertRaisesRegex(ValueError, "coverage"):
            verify_bindings(doc, display)

    def test_changed_graph_membership_strength_seed_and_score_fail(self):
        years = read(RELEASE / "q1.audit.json")["summary"]["selected_years"]
        for key in ("community", "betweenness", "pair", "weight", "seed"):
            doc = deepcopy(self.results[1])
            op = next(o for o in doc["operators"] if o["op"] == "graph.louvain")
            if key == "seed":
                next(m for m in doc["measurements"] if m["op"] == "graph.louvain")["seed"] += 1
            elif key == "pair":
                doc["tables"][op["edges"]].pop()
            elif key == "weight":
                doc["tables"][op["edges"]][0][op["weight"]] += 1
            else:
                doc["tables"][op["table"]][0][key] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                graph_reference(self.works, years, doc)

    def test_revision_must_retain_hierarchy_labels_and_stroke_weights(self):
        years = read(RELEASE / "q1.audit.json")["summary"]["selected_years"]
        for key in ("leaf", "label", "strokeWidth"):
            doc = deepcopy(self.results[2])
            display = deepcopy(self.displays[2])
            if key == "leaf":
                doc["hierarchy"]["children"][0]["children"][0]["index"] += 1
            else:
                mark = next(m for m in display["marks"] if m["tag"] == "path")
                mark[key] = "99px"
            with self.subTest(key=key), self.assertRaises(ValueError):
                graph_reference(self.works, years, doc, display)

    def test_candidate_rejects_credentials_local_paths_and_hidden_messages(self):
        for line in ("Bearer placeholder", "api_key=placeholder", "authorization: placeholder",
                     "reasoning_content", r"C:\Users\example\path"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                clean(line)
