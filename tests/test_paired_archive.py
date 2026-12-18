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

    def test_same_questions_and_one_attempt_per_arm_after_fixes(self):
        from datetime import datetime
        from scripts.intent_live import read
        from scripts.paired import POST_FIX, REPEAT, protocol

        old = PUBLIC.with_name(REPEAT.name)
        new = PUBLIC.with_name(POST_FIX.name)
        stats = verify(new)
        self.assertEqual(stats["reference"], verify(old)["reference"])
        self.assertEqual(len(stats["trials"]), 12)
        self.assertEqual({r["revision"] for r in stats["trials"]},
                         {"5e16900c8c25ac78bc6b0bc5a91430252fdcd609"})
        self.assertEqual({(t["case"],t["mode"]) for t in stats["trials"] if not t["score"]["pass"]},
                         {("solo","harness"), ("countries","direct")})
        self.assertEqual(sum(t["calls"] for t in stats["trials"]), 27)
        self.assertEqual(sum(t["tokens"] for t in stats["trials"]), 108919)
        self.assertTrue(all(r["repairs"] == 0 and r["unknown"] == 0 for r in stats["trials"]))
        previous = None
        run_ids = set()
        for n, case, question, arm in protocol():
            path = new/case["id"]/arm
            trial = read(path/"attempt.json")
            self.assertNotIn(trial["run_id"], run_ids)
            run_ids.add(trial["run_id"])
            self.assertEqual(trial["question"], question)
            start = datetime.fromisoformat(trial["started"])
            if previous:
                self.assertLessEqual(previous, start)
            previous = datetime.fromisoformat(trial["finished"])
            self.assertLessEqual(start, previous)
            self.assertEqual(trial["number"], n)
            before = read(old/case["id"]/arm/"receipts"/"01.json")
            now = read(path/"receipts"/"01.json")
            self.assertEqual(now["prompt_sha256"], before["prompt_sha256"])
            if arm == "direct":
                self.assertEqual(trial["calls"], 1)
                self.assertEqual(now["body_sha256"], before["body_sha256"])

    def test_post_fix_failure_stages(self):
        import sqlite3
        from engine.data import prepare, query
        from scripts.intent_live import read
        from scripts.paired import POST_FIX
        prepare()
        new = PUBLIC.with_name(POST_FIX.name)
        plan = read(new/"solo/harness/responses.json")
        self.assertEqual([r["function"] for r in plan], ["declare_plan"])
        self.assertEqual(json.loads(plan[0]["arguments"])["mode"], "clarify")
        self.assertFalse((new/"solo/harness/result.json").exists())
        response, = read(new/"countries/direct/responses.json")
        statement = json.loads(response["content"])["sql"]
        self.assertIn("CHAR(", statement.upper())
        with self.assertRaisesRegex(sqlite3.DatabaseError, "Function is not authorized"):
            query({"answer": statement})
        for case in ("internal", "bibliography"):
            result = read(new/case/"harness/result.json")
            self.assertEqual((result["calls"], result["repairs"]), (4, 0))
            self.assertIsInstance(result["design"]["interactions"], list)
        self.assertIn("d3", read(new/"bibliography/harness/result.json")["design"]["libraries"])

    def test_recovery_check_is_separate_from_both_scores(self):
        path = PUBLIC.parent / "availability-20261219" / "h1"
        receipt = json.loads((path / "receipts/01.json").read_bytes())
        summary = json.loads((path / "q1-attempt-1/summary.json").read_bytes())
        self.assertTrue(summary["accepted"])
        self.assertEqual((receipt["http"], receipt["function"]), (200, "confirm_catalog"))
        self.assertEqual(receipt["usage"]["total_tokens"], summary["tokens"])
        self.assertEqual((summary["calls"], summary["tokens"]), (1, 148))
        self.assertIsNone(receipt["cost_usd"])
