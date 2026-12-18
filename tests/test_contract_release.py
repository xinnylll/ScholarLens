"""Pure replay of successful and unsuccessful uses of the real model."""
from copy import deepcopy
import gzip
import json
import unittest

from scripts.release_contract import RECORDS, verify
from tests.contract_audit import relationships, verify_scales
from tests.intent_audit import DATA, read


class RealSequence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.works = json.loads(gzip.decompress(DATA.read_bytes()))
        cls.second = read(RECORDS/"q2.json")
        cls.capture = read(RECORDS/("q2-attempt-%s" % read(RECORDS/"q2.audit.json")["attempt"])/"display.json")
        cls.years = read(RECORDS/"q1.audit.json")["summary"]["selected_years"]

    def test_receipts_measurements_and_archive(self):
        result = verify()
        self.assertTrue(any(read(p)["status"]=="failed" for p in RECORDS.glob("q*-attempt-*/attempt.json")))
        self.assertEqual(result["timing"]["wall"]["n"], 3)
        self.assertEqual(result["timing"]["compute"]["n"], 2)

    def test_work_references_cannot_be_replaced_with_different_works(self):
        doc = deepcopy(self.second)
        first = next(iter(doc["tables"].values()))[0]
        first["paper_ids"] = first["paper_ids"].replace("W","Q",1)
        with self.assertRaisesRegex(ValueError, "work IDs"):
            relationships(self.works, doc, self.capture, self.years)

    def test_derived_rank_and_tooltip_are_audited(self):
        doc = deepcopy(self.second)
        node = next(t for t in doc["tables"].values() if "cross_group_rank" in t[0])
        node[0]["cross_group_rank"] = -1
        with self.assertRaisesRegex(ValueError, "ranking"):
            relationships(self.works, doc, self.capture, self.years)
        capture = deepcopy(self.capture)
        capture["marks"][0]["label"] += " 999"
        with self.assertRaisesRegex(ValueError, "tooltip"):
            relationships(self.works, self.second, capture, self.years)

    def test_hidden_mark_and_changed_encoding_cannot_pass(self):
        for key in ["visible","encodings"]:
            doc = deepcopy(self.second)
            view = doc["checks"]["views"][-1]
            if key == "visible":
                view[key] -= 1
            else:
                view[key][0]["field"] = "wrong"
            with self.assertRaises(ValueError):
                verify_scales(doc)
