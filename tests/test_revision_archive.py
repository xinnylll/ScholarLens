"""Offline mutations of a copy of the recorded follow-up, never a live call."""

from contextlib import redirect_stdout
from copy import deepcopy
import gzip
from io import StringIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from engine.frame import frame, offline
from scripts.release_intent import clean, embedded, normalize_nonce
from tests.recorded_sources import verify_sources
from tests.revision_audit import (
    DATA, check_parent, check_revision, collaboration, concentration, public_audit, read, reference_bins,
)


RELEASE = Path("docs/agent-runs/v4-20261218")


class FollowupTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.works = json.loads(gzip.decompress(DATA.read_bytes()))
        cls.attempts = read(RELEASE / "attempts.json")
        cls.receipts = read(RELEASE / "receipts.json")
        cls.years = read(RELEASE / "q1.audit.json")["summary"]["selected_years"]

    def samples(self, turn):
        return read(RELEASE / f"q{turn}.json"), read(RELEASE / f"q{turn}.display.json")

    def test_full_audit_and_no_duplicate_charges(self):
        with redirect_stdout(StringIO()):
            manifest = public_audit(RELEASE)
        self.assertEqual(manifest["standalone"], [4])
        self.assertEqual({r["turn"] for r in self.receipts}, {2, 3, 4})
        self.assertIsNone(manifest["cost_usd"])
        self.assertEqual(manifest["requests"], sum(a["calls"] for a in self.attempts))
        self.assertTrue(any(a["status"] == "failed" for a in self.attempts))

    def test_exports_are_the_same_recorded_programs(self):
        for i in (2, 3, 4):
            doc, _ = self.samples(i)
            for suffix, expected in (("html", offline(doc)), ("embed.html", embedded(frame(doc)))):
                actual = (RELEASE / f"q{i}.{suffix}").read_bytes().decode()
                self.assertTrue(normalize_nonce(expected) == normalize_nonce(actual), f"q{i}.{suffix}")
                clean(actual)

    def test_modified_renderers_prompts_and_transfers_fail_closed(self):
        doc, _ = self.samples(2)
        meta = next(a for a in self.attempts if a["run_id"] == doc["id"])
        for change in ("code", "prompt", "sequence", "scope"):
            altered = deepcopy(meta)
            altered_doc = deepcopy(doc)
            calls = deepcopy(self.receipts)
            if change == "code":
                altered_doc["code"] += " "
            elif change == "prompt":
                altered["prompts"]["planner.v4.md"] = "0"*64
            elif change == "sequence":
                calls.pop(0)
            else:
                altered["question_sha256"] = "0"*64
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_revision(altered_doc,altered,calls,2)
        for i in (2, 3, 4):
            doc, _ = self.samples(i)
            with self.subTest(turn=i), self.assertRaises(ValueError):
                check_parent(RELEASE,dict(doc,selection={"stale":[0]}),i)
        revised, _ = self.samples(3)
        with self.assertRaisesRegex(ValueError,"without SQL"):
            check_parent(RELEASE,dict(revised,queries={"other":"SELECT 1"}),3)
        revised["tables"][revised["network"]["table"]].reverse()
        with self.assertRaisesRegex(ValueError,"without SQL"):
            check_parent(RELEASE,revised,3)
        fourth, _ = self.samples(4)
        with self.assertRaisesRegex(ValueError,"standalone"):
            check_parent(RELEASE,dict(fourth,parent=revised["id"]),4)

    def test_author_provenance_scores_and_display_values(self):
        for i in (2, 3):
            for component in ("membership","weight","score","work","label","area","scroll"):
                doc, display = self.samples(i)
                op = next(x for x in doc["operators"] if x["op"]=="graph.louvain")
                person = doc["tables"][op["table"]][0]
                if component == "membership":
                    person["community"] += 1
                elif component == "score":
                    person["betweenness"] += .05
                elif component == "weight":
                    doc["tables"][op["edges"]][0][op["weight"]] += 1
                elif component == "work":
                    person["paper_ids"] = "W0"
                elif component == "label":
                    display["marks"][0]["label"] += " 998"
                elif component == "area":
                    doc["checks"]["views"][1]["network"]["component"]["share"] = .18
                else:
                    doc["checks"]["views"][0]["layout"]["horizontal_scroll_px"] = 10
                with self.subTest(turn=i, problem=component), self.assertRaises(ValueError):
                    collaboration(self.works,self.years,doc,display)

    def test_equal_count_ties_span_a_rounded_boundary(self):
        data = [[f"W{k:03}", "Title", 2022, None, 2] for k in reversed(range(23))]
        total, citations, bins = reference_bins(data)
        self.assertEqual((total,citations), (23,46))
        self.assertEqual([b["end"] for b in bins],[3,5,7,10,12,14,17,19,21,23])
        self.assertEqual(bins[0]["ids"],["W000","W001","W002"])
        self.assertAlmostEqual(bins[0]["share"],3/23)
        self.assertEqual(bins[-1]["cumulative"],1)


    def test_system_messages_include_the_historical_safety_suffix(self):
        from hashlib import sha256

        source = b'def ask(role, prompt): return prompt + " shared constraints"'
        template = b"role instructions\r\n"
        entry = dict(revision="a"*40, run_id="fixture", engine_sha256=sha256(source).hexdigest(),
                     prompts={k+".v4.md":sha256(template).hexdigest()
                              for k in ("planner","analyst","visualization","reviewer")})
        call = dict(run_id="fixture", role="Planner",
                    prompt_sha256=sha256(b"role instructions\n shared constraints").hexdigest())
        with patch("tests.recorded_sources.subprocess.check_output",
                   side_effect=lambda args:source if args[-1].endswith(".py") else template):
            self.assertEqual(verify_sources([entry],[call]),1)
            with self.assertRaisesRegex(ValueError,"message digest"):
                verify_sources([entry],[dict(call,prompt_sha256=sha256(template).hexdigest())])
            with self.assertRaisesRegex(ValueError,"agent source changed"):
                verify_sources([dict(entry,engine_sha256="1"*64)],[call])
            with self.assertRaisesRegex(ValueError,"invalid commit"):
                verify_sources([dict(entry,revision="unresolved")],[call])

    def test_independent_counts_order_and_visible_labels(self):
        for component in ("order","count","citations","paper_pct","citation_pct","cumulative_citation_pct",
                          "text","height","label","summary","tick"):
            doc, display = self.samples(4)
            row = doc["tables"][doc["design"]["marks"][0]["table"]][0]
            if component == "order":
                ids = json.loads(row["paper_ids"])
                row["paper_ids"] = json.dumps([ids[1],ids[0],*ids[2:]])
            elif component == "count":
                row["paper_count"] += 1
            elif component == "citations":
                row["citation_sum"] += 1
            elif component == "text":
                display["text"][-1] = "99.99%"
            elif component == "height":
                display["marks"][2]["top"] += 1
            elif component == "label":
                display["marks"][1]["label"] += " 12"
            elif component == "summary":
                doc["caption"] += " 12"
            elif component == "tick":
                display["labels"][3]["y"] += 1
            else:
                row[component] += .002
            with self.subTest(problem=component), self.assertRaises(ValueError):
                concentration(self.works,doc,display)

    def test_failed_layout_still_present_in_the_accepted_trace(self):
        doc, display = self.samples(3)
        measurements = [t for t in doc["trace"] if t["node"]=="Verifier"]
        self.assertEqual(len(measurements),2)
        first = next(v for v in measurements[0]["checks"]["views"] if v["width"]==390)
        self.assertIn("small_component",first["issues"])
        first["network"]["component"]["share"] = .9
        with self.assertRaisesRegex(ValueError,"area fraction"):
            collaboration(self.works,self.years,doc,display)
