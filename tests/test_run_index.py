"""The historical ledger must account for all costs and failures exactly once."""

from contextlib import redirect_stdout
import io
import unittest

from scripts.index_runs import OUTPUT, index, load


class ArchiveIndexTests(unittest.TestCase):
    def test_public_runs_and_repair_history(self):
        with redirect_stdout(io.StringIO()):
            ledger = index()
        self.assertEqual(load(OUTPUT), ledger)
        self.assertEqual((ledger["requests"], ledger["reported_tokens"], ledger["unknown_usage"]),
                         (70, 512947, 2))
        calls = {(a["release"], r["ordinal"]) for a in ledger["attempts"] for r in a["requests"]}
        self.assertEqual(len(calls), ledger["requests"])
        self.assertEqual(len({a["run_id"] for a in ledger["attempts"]}), len(ledger["attempts"]))
        self.assertTrue(any(a["status"] == "failed" for a in ledger["attempts"]))
        self.assertTrue(any(a["repairs"] and a["status"] == "rendered" for a in ledger["attempts"]))
        first, before, after, other = ledger["turns"]
        self.assertEqual(before["parent"], first["run_id"])
        self.assertEqual(before["run_id"], after["parent"])
        self.assertEqual(before["fingerprint"], after["fingerprint"])
        self.assertIsNone(other["parent"])
