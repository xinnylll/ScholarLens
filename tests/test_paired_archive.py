"""Every preallocated task remains in the record, including requests with no usage."""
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
