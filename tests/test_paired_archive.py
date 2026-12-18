"""Every preallocated task remains in the record, including requests with no usage."""
import json
import unittest

from tests.paired_score import PUBLIC, verify


class PublishedPairs(unittest.TestCase):
    def test_initial_execution_and_missing_usage(self):
        result = verify(PUBLIC)
        self.assertEqual(len(result["trials"]),12)
        self.assertEqual(sum(t["unknown"] for t in result["trials"]),11)
        self.assertEqual(sum(t["score"]["pass"] for t in result["trials"]),1)
        self.assertEqual(sum(t["calls"] for t in result["trials"]),12)
        self.assertEqual(sum(t["tokens"] for t in result["trials"]),2228)
        for item in result["trials"]:
            if item["unknown"]:
                self.assertIn("HTTP 500",item["failure"])
                self.assertFalse(item["score"]["pass"])

    def test_registered_repeat_preserves_all_failures(self):
        result = verify(PUBLIC.with_name("paired-20261219-r2"))
        trials = result["trials"]
        self.assertEqual(len(trials), 12)
        self.assertEqual({t["revision"][:7] for t in trials}, {"9c4a785"})
        self.assertEqual(sum(t["unknown"] for t in trials), 0)
        self.assertEqual(sum(t["tokens"] for t in trials), 129955)
        self.assertEqual(sum(t["calls"] for t in trials), 30)
        self.assertEqual({(t["case"], t["mode"]) for t in trials if not t["score"]["pass"]},
                         {("topics", "direct"), ("internal", "harness"), ("bibliography", "harness")})

    def test_recovery_check_is_separate_from_both_scores(self):
        path = PUBLIC.parent / "availability-20261219" / "h1"
        receipt = json.loads((path / "receipts/01.json").read_bytes())
        summary = json.loads((path / "q1-attempt-1/summary.json").read_bytes())
        self.assertTrue(summary["accepted"])
        self.assertEqual((receipt["http"], receipt["function"]), (200, "confirm_catalog"))
        self.assertEqual(receipt["usage"]["total_tokens"], summary["tokens"])
        self.assertEqual((summary["calls"], summary["tokens"]), (1, 148))
        self.assertIsNone(receipt["cost_usd"])
