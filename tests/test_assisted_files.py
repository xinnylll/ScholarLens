"""Black-box browser worker contract. No credentials, HTTP or provider calls."""
from copy import deepcopy
import json
import unittest

from engine.files.assisted import MODEL, ROLES
from engine.files.reader import FileError
from tests.test_pages import make_session, measured


def receipts():
    return [dict(role=r, model=MODEL, prompt="file-" + r + ".v1", tokens=10, cost=None,
                 elapsed_ms=400, seed=None, temperature=.15) for r in ROLES]


class LiveBoundary(unittest.TestCase):
    def setUp(self):
        self.engine = make_session()
        self.job = self.open(b"region,sales,secret\nWest,9,private-A\nWest,3,private-B\nEast,1,private-C\nEast,,private-D")
        self.job["question"] = "Compare average sales by region"

    def open(self, raw):
        record = self.engine.handle("open", {"name": "private-workbook.csv"}, raw)["result"]
        return dict(uploadId=record["id"], scope="all", question="Explore the table")

    def approved(self, job=None, method="compare", **overrides):
        job = job or self.job
        profile = self.engine.handle("disclosure", dict(job=job))
        fields = dict(x=0, y=1, z=None, period=None, stat="mean", focus="highest", reason="Measured roles")
        return dict(question=job["question"], profile=profile, planner=dict(
            goal="Group comparison", method=method, reason="Compare the groups", alternative="Counts omit amounts"),
            analyst=fields | overrides)

    def layout(self, job=None, context=None, first=False):
        job = job or self.job
        ctx = context or self.approved(job)
        report = self.engine.handle("measure", dict(job=job, context=ctx))
        action = dict(field=report["selectable"][0], order="high", count=1) if report["selectable"] else None
        vis = dict(view=report["views"][0 if first else -1], accent="blue", spotlight=action,
                   reason="Show magnitudes on a common scale.")
        return dict(ctx, measurements=report, visualization=vis)

    def verified(self, job=None, context=None, first=False):
        ctx = self.layout(job, context, first)
        draft = self.engine.handle("design", dict(context=ctx))
        checked = measured(draft)
        summary = [dict(width=v["width"], height=v["height"], marks=v["marks"],
                        covered=v["marks"], tooltip=True, keyboard=True, click=True) for v in checked["views"]]
        final = dict(ctx, checks=summary, reviewer=dict(approved=True, reason="Method fits"))
        return dict(checked, context=final, receipts=receipts())

    def test_minimal_disclosure_and_authorized_marks(self):
        review = self.verified()
        outbound = json.dumps(review["context"])
        for private in ("West", "East", "private-", "digest", "indices", "fileName", "members", "positions",
                        '"min":', '"max":', '"rows":', self.job["uploadId"]):
            self.assertNotIn(private, outbound)
        self.assertEqual(review["context"]["profile"]["fields"][1]["missing"], 1)
        study = self.engine.handle("publish", review)["study"]
        self.assertEqual(study["tables"]["observations"][0]["value"], 6)
        self.assertEqual(study["file"]["members"]["observations"], [[0, 1], [2]])
        self.assertEqual(study["spotlight"]["indices"], [0])
        self.assertEqual(study["design"]["marks"][0]["tag"], "circle")
        self.assertEqual(study["design"]["grammar"]["accent"], "#285f9f")
        self.assertEqual((study["calls"], study["model"], study["tokens"], study["costs"]), (4, MODEL, 40, None))
        self.assertEqual([r["role"] for r in study["trace"] if r.get("model")], list(ROLES))
        follow = dict(self.job, parent=study["id"], scope="selected", selection={"observations": [0]})
        preview = self.approved(follow)["profile"]
        self.assertEqual((preview["size"], preview["fields"][1]["missing"]), (2, 0))
        self.assertEqual(preview["fields"][0]["distinct"], 1)
        self.assertEqual(preview["previous"]["method"], "compare")
        self.assertNotIn("West", json.dumps(preview))
        second = self.engine.handle("publish", self.verified(follow, first=True))["study"]
        self.assertEqual(second["file"]["indices"], [0, 1])
        self.assertEqual(second["design"]["marks"][0]["tag"], "rect")

    def test_aliases_replace_names_without_losing_provenance(self):
        job = dict(self.job, aliases=True, question="Average F2 grouped by F1")
        approved = self.approved(job)
        self.assertEqual([f["name"] for f in approved["profile"]["fields"]], ["F1", "F2", "F3"])
        self.assertNotIn("region", json.dumps(approved))
        with self.assertRaises(FileError):
            self.engine.handle("measure", dict(job=self.job, context=approved))
        doc = self.engine.handle("publish", self.verified(job, approved))["study"]
        self.assertEqual(doc["file"]["fields"][0]["name"], "region")
        self.assertEqual(doc["file"]["members"]["observations"], [[0, 1], [2]])

    def test_invalid_config_and_stale_profile_never_fall_back(self):
        invalid = [self.approved(method="auto"), self.approved(y=2), self.approved(x=True),
                   self.approved(stat="total"), self.approved(focus=None), self.approved(sql="SELECT ...")]
        invalid.append(self.approved())
        invalid[-1]["profile"]["size"] = 300
        for ctx in invalid:
            with self.assertRaises(FileError):
                self.engine.handle("measure", dict(job=self.job, context=ctx))
        self.assertFalse(self.engine.state()["runs"])

    def test_untrusted_visual_payload_and_cancel(self):
        for change in (dict(view="unknown"), dict(accent="url(https://invalid)"), dict(code="ignore"),
                       dict(spotlight=dict(field="label", order="high", count=1))):
            ctx = self.layout()
            ctx["visualization"].update(change)
            with self.assertRaises(FileError):
                self.engine.handle("design", dict(context=ctx))
        ctx = self.layout()
        ctx["measurements"]["used"] += 1
        with self.assertRaises(FileError):
            self.engine.handle("design", dict(context=ctx))
        ctx = self.layout()
        self.engine.handle("cancel", {})
        with self.assertRaises(FileError):
            self.engine.handle("design", dict(context=ctx))

    def test_review_cannot_be_omitted_or_substituted(self):
        for attempt in ("receipt", "review", "context", "coverage", "marks", "model", "tokens", "duplicate"):
            data = deepcopy(self.verified())
            if attempt == "receipt":
                data["receipts"].pop()
            if attempt == "review":
                data["context"]["reviewer"]["approved"] = False
            if attempt == "context":
                data["context"]["analyst"]["stat"] = "median"
            if attempt == "coverage":
                data["context"]["checks"][0]["covered"] = 0
            if attempt == "marks":
                data["views"][1]["marks"] += 1
            if attempt == "model":
                data["receipts"][1]["model"] = "unrelated"
            if attempt == "tokens":
                data["receipts"][0]["tokens"] = -1
            if attempt == "duplicate":
                data["views"][2]["bindings"] *= 2
            with self.assertRaises(FileError, msg=attempt):
                self.engine.handle("publish", data)
        self.assertFalse(self.engine.state()["runs"])

    def test_time_pairs_counts_intervals_and_graph(self):
        cases = [
            ("series", b"year,amount\n2022,1\n2023,5\n2024,4", dict(period="year", focus=None)),
            ("pairs", b"distance,speed\n2,10\n3,11\n4,4", dict(stat=None, focus=None)),
            ("distribution", b"speed\n1\n2\n3\n4\n9", dict(y=None, focus=None)),
            ("counts", b"word\nblue\nblack\nblue", dict(y=None, stat=None)),
            ("rates", b"arm,wins,trials\nA,2,12\nB,4,8\nA,0,3", dict(z=2, stat=None)),
            ("crosstab", b"fruit,origin\nA,X\nA,Y\nB,Y", dict(stat=None)),
            ("connections", b"source,target\nA,B\nB,C\nC,D\nA,C", dict(focus=None, stat=None)),
        ]
        for method, raw, fields in cases:
            with self.subTest(method=method):
                job = self.open(raw)
                reviewed = self.verified(job, self.approved(job, method=method, **fields))
                reviewed["receipts"][0]["tokens"] = None
                result = self.engine.handle("publish", reviewed)["study"]
                self.assertIsNone(result["tokens"])
                self.assertEqual(result["file"]["config"]["method"], method)
                self.assertEqual(result["file"]["facts"]["used"], len(raw.splitlines()) - 1)
                self.assertTrue(result["spotlight"]["indices"])
                if method == "connections":
                    self.assertEqual(result["design"]["grammar"]["directLabels"]["by"], "betweenness")
