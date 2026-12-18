"""Audit the public demonstrations separately from the analysis engine."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from tests.file_audit import check_numbers

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "docs/file-runs/sol-v1"
EXAMPLES = ROOT / "docs/browser/examples"
DATASETS = {
    "csv": ("penguins.csv", "species"),
    "xlsx": ("atmosphere.xlsx", "climate"),
    "json": ("club.json", "club"),
}


class FileDemonstrations(unittest.TestCase):
    def test_release_uses_only_original_public_data_and_matching_exports(self):
        manifest = json.loads((RELEASE / "manifest.json").read_bytes())
        self.assertEqual(manifest["release"], RELEASE.name)
        self.assertRegex(manifest["service_revision"], r"^[0-9a-f]{40}$")
        self.assertEqual(set(manifest["files"]), set(DATASETS))
        self.assertEqual({x.name for x in RELEASE.iterdir()},
                         {"manifest.json"} | {k + ext for k in DATASETS for ext in (".html", ".json")})
        for stem, (filename, case) in DATASETS.items():
            with self.subTest(file=filename):
                meta = manifest["files"][stem]
                self.assertEqual(meta["source"], filename)
                source = EXAMPLES / filename
                self.assertEqual(sha256(source.read_bytes()).hexdigest(), meta["source_sha256"])
                for suffix in ("html", "json"):
                    body = (RELEASE / (stem + "." + suffix)).read_bytes()
                    self.assertEqual(sha256(body).hexdigest(), meta[suffix + "_sha256"])
                    for marker in [b"chatgpt.site", b"168hours.top", b"FILE_ACCESS_CODE", b"X-ScholarLens-Session",
                                   b"Authorization:", b"FILE_PROVIDER_KEY", b"FILE_SIGNING_KEY"]:
                        self.assertNotIn(marker, body)
                doc = json.loads((RELEASE / (stem + ".json")).read_bytes())
                self.assertEqual((doc["file"]["name"], doc["file"]["digest"]), (filename, meta["source_sha256"]))
                self.assertEqual(check_numbers(case, doc, source), doc["file"]["facts"]["used"])
                self.assertEqual(doc["model"], manifest["model"])
                self.assertEqual(doc["tokens"], meta["tokens"])

    def test_stage_receipts_scope_and_visual_checks(self):
        for stem in DATASETS:
            with self.subTest(file=stem):
                doc = json.loads((RELEASE / (stem + ".json")).read_bytes())
                stages, receipts = doc["agents"], doc["receipts"]
                self.assertEqual(doc["model"], "gpt-6.2-sol")
                self.assertEqual([r["role"] for r in receipts], ["planner", "analyst", "visualization", "reviewer"])
                self.assertEqual(doc["calls"], len(receipts))
                self.assertEqual(doc["tokens"], sum(r["tokens"] for r in receipts))
                for r in receipts:
                    self.assertEqual(r["model"], doc["model"])
                    self.assertEqual(r["prompt"], "file-" + r["role"] + ".v1")
                    self.assertGreater(r["elapsed_ms"], 0)
                    self.assertIsNone(r["cost"])
                self.assertTrue(stages["reviewer"]["approved"])
                self.assertEqual(doc["question"], stages["question"])
                self.assertEqual(stages["planner"]["method"], doc["file"]["config"]["method"])
                self.assertEqual(stages["visualization"]["view"], doc["design"]["variant"])
                counts = stages["measurements"]
                self.assertEqual(counts["used"] + counts["excluded"], stages["profile"]["size"])
                self.assertEqual(counts["tables"], {k: len(v) for k, v in doc["tables"].items()})
                for field in stages["profile"]["fields"]:
                    self.assertEqual(set(field), {"index", "name", "kind", "unit", "valid", "missing", "invalid", "distinct"})
                    self.assertEqual(field["valid"] + field["missing"] + field["invalid"], stages["profile"]["size"])
                self.assertEqual([(v["width"], v["height"]) for v in stages["checks"]],
                                 [(900, 560), (390, 844), (1440, 900)])
                for v in stages["checks"]:
                    self.assertEqual(v["marks"], sum(counts["tables"].values()))
                    self.assertEqual(v["marks"], v["covered"])
                    self.assertTrue(v["keyboard"] and v["click"] and v["tooltip"])
                spotlight = doc["spotlight"]
                values = [r[spotlight["field"]] for r in doc["tables"][spotlight["table"]]]
                high = spotlight["order"] == "high"
                threshold = sorted(values, reverse=high)[min(spotlight["count"], len(values)) - 1]
                self.assertEqual(spotlight["indices"], [i for i, v in enumerate(values)
                                                        if (v >= threshold if high else v <= threshold)])
