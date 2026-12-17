"""Loopback API checks. Mock geometry here, exercise actual browsers in tests.file_visuals and imports.mjs."""

import http.client
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from urllib.parse import quote

from engine import server
from engine.files.reader import FileError, MAX_BYTES
from engine.files.store import FileStore
from tests.test_file_input import workbook


def setUpModule():
    # The shared startup response includes article counts even in a file-only session.
    # Prepare them before the first SQLite read, independently of test discovery order.
    server.prepare()


class Client:
    def __init__(self, port):
        self.port = port
        self.cookie = self.token = ""
        status, start = self.get("/api/start")
        assert status == 200
        self.token = start["token"]

    def request(self, method, path, body=None, **extra):
        headers = {"Cookie": self.cookie, "X-ScholarLens": self.token, **extra}
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            c.request(method, path, body, headers=headers)
            res = c.getresponse()
            cookie = res.getheader("Set-Cookie")
            if cookie:
                assert "SameSite=Strict" in cookie and "HttpOnly" in cookie
                self.cookie = cookie.split(";")[0]
            data = res.read()
            if res.getheader("Content-Type").startswith("text/event-stream"):
                return res.status, [json.loads(s[6:]) for s in data.decode().split("\n\n") if s]
            if res.getheader("Content-Type").startswith("application/json"):
                return res.status, json.loads(data)
            return res.status, data
        finally:
            c.close()

    def get(self, path):
        return self.request("GET", path)

    def post(self, addr, **values):
        return self.request("POST", "/api/" + addr, json.dumps(values))

    def upload(self, name, body, **extra):
        headers = {"X-File-Name": quote(name), "Content-Type":"application/octet-stream", **extra}
        return self.request("POST", "/api/files", body, **headers)

    def run(self, upload, **kw):
        status, steps = self.post("analyze", key="test", uploadId=upload, **kw)
        assert status == 200 and "result" in steps[-1], steps[-1]
        return self.get("/api/version/" + steps[-1]["result"])[1]


class FileServerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Path(tmp.name) / "isolated.sqlite"
        with sqlite3.connect(self.store) as c:
            c.execute("create table runs (id text primary key, doc text not null)")
        c.close()
        self.files = FileStore()
        self.enterContext(patch.object(server, "STORE", self.store))
        self.enterContext(patch.object(server, "FILES", self.files))
        self.model = self.enterContext(patch.object(server, "Run", side_effect=AssertionError))
        self.remote = self.enterContext(patch("requests.post", side_effect=AssertionError))
        self.verify = self.enterContext(patch("engine.files.run.preflight", return_value={
            "marks": 2, "views":[{}, {}, {}], "metric_version":1}))
        local = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(local.server_close)
        threading.Thread(target=local.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(local.shutdown)
        self.a = Client(local.server_port)
        self.b = Client(local.server_port)

    def tearDown(self):
        self.model.assert_not_called()
        self.remote.assert_not_called()
        self.assertEqual(server.summary(), [])

    def test_refused_uploads_finish_the_response_without_parsing_a_body(self):
        with patch.object(self.files, "ingest", side_effect=AssertionError) as ingest:
            for _ in range(10):
                for headers, expected in (({"Host":"not-loopback"}, 403), ({"X-ScholarLens":"wrong"}, 403),
                                          ({"Cookie":""}, 400), ({"Content-Type":"text/plain"}, 400)):
                    self.assertEqual(self.a.upload("t.csv", b"x\n1\n", **headers)[0], expected)
            ingest.assert_not_called()
        self.assertFalse(self.files.entries)

    def test_origin_request_guard_and_sheet_choice(self):
        self.assertEqual(self.a.upload("t.csv", b"", **{"Content-Length":str(MAX_BYTES+1)})[0], 413)
        self.assertEqual(self.a.post("files/profile", uploadId="unknown")[0], 400)
        self.assertEqual(self.a.request("POST", "/api/analyze", b"bad JSON")[0], 400)
        raw = workbook()
        status, choose = self.a.upload("预算.xlsx", raw)
        self.assertTrue(choose["chooseSheet"])
        self.assertEqual(len(self.files.entries), 0)
        self.assertEqual(status, 200)
        status, info = self.a.upload("预算.xlsx", raw, **{"X-File-Sheet":"1"})
        self.assertEqual((status, info["count"], info["sheet"]), (200, 2, "交易"))
        self.assertEqual(self.a.get("/api/start")[1]["files"]["active"][0]["name"], "预算.xlsx")
        self.assertFalse(self.b.get("/api/start")[1]["files"]["active"])

    def test_upload_evidence_selection_refresh_and_erasure(self):
        raw = b"segment,cost,note\nA,2,private-cell\nB,3,private-b\n\nA,4,private-c\nB,,private-d\n"
        _, info = self.a.upload("people.csv", raw)
        uid = info["id"]
        self.assertNotIn("private-cell", json.dumps(info))
        result = self.a.run(uid, config=dict(method="compare", x=0, y=1, stat="sum"))
        sid = result["id"]
        self.verify.assert_called_once()
        self.assertTrue(self.verify.call_args.kwargs["local_program"])
        self.assertEqual(result["calls"], 0)
        self.assertEqual(result["file"]["facts"]["excluded"], 1)
        self.assertNotIn("private-cell", json.dumps(result))
        self.assertIn("Analyst", [e["role"] for e in result["history"]])
        self.assertEqual(result["tables"]["observations"][0]["value"], 6)
        self.assertEqual(self.a.get("/api/start")[1]["runs"][0]["id"], sid)
        self.assertEqual(self.b.get("/api/start")[1]["runs"], [])
        self.assertEqual(self.a.get("/api/version/"+sid)[1]["caption"], result["caption"])
        for route in ("version/", "frame/"):
            self.assertEqual(self.b.get("/api/"+route+sid)[0], 400)
        self.assertEqual(self.b.post("files/remove", uploadId=uid)[0], 400)
        self.assertEqual(self.b.post("files/rows", uploadId=uid, study=sid)[0], 400)
        _, html = self.a.get("/api/frame/"+sid)
        self.assertIn(b"allow-scripts", html)
        self.assertNotIn(b"private-cell", html)
        sel = {"observations":[0]}
        ok, data = self.a.post("files/rows", uploadId=uid, study=sid, scope="selected", selection=sel)
        self.assertEqual(ok, 200)
        self.assertEqual([r["position"] for r in data["rows"]], [2, 5])
        self.assertEqual(data["rows"][0]["values"][-1], "private-cell")
        _, excluded = self.a.post("files/rows", uploadId=uid, study=sid, scope="excluded")
        self.assertEqual([r["position"] for r in excluded["rows"]], [6])
        new = self.a.run(uid, parent=sid, selection=sel, config={"method":"distribution","x":1})
        self.assertEqual(new["file"]["facts"]["median"], 3)
        self.assertEqual(new["file"]["facts"]["scope"], 2)
        self.assertEqual(self.a.get("/api/version/"+sid)[1]["tables"], result["tables"])
        _, all_rows = self.a.post("files/rows", uploadId=uid, study=new["id"], scope="all")
        self.assertEqual(all_rows["total"], 4)
        with self.assertRaises(ValueError):
            server.save(new)
        entry = next(iter(self.files.entries.values()))
        self.assertEqual(self.a.post("files/remove", uploadId=uid)[1]["studies"], 2)
        self.assertEqual(len(self.files.entries), 0)
        self.assertEqual(self.a.get("/api/start")[1]["runs"], [])
        self.assertEqual(self.a.get("/api/version/"+sid)[0], 400)
        with self.assertRaises(FileError):
            self.files.publish(entry.owner, entry, new)
        _, events = self.a.post("analyze", key="expired", parent=sid, question="private question")
        self.assertIn("error", events[-1])
        self.assertNotIn(b"private-cell", self.store.read_bytes())

    def test_malformed_scope_and_cross_file_requests_cannot_fall_through(self):
        _, a = self.a.upload("a.csv", b"Year,X\n2000,5\n2001,4\n")
        _, b = self.a.upload("b.csv", b"a,b\nx,1\ny,3\n")
        sid = self.a.run(a["id"])["id"]
        for options in ({"uploadId": b["id"]}, {}, {"uploadId": None}, {"linked":sid},
                        {"uploadId": a["id"], "selection":{"observations":[99]}},
                        {"uploadId": a["id"], "selection":{"observations":[True]}},
                        {"uploadId": a["id"], "config":{"method":"freeform"}},
                        {"uploadId": a["id"], "scope":"selected"}):
            _, events = self.a.post("analyze", key="invalid", parent=sid, question="private question", **options)
            self.assertIn("error", events[-1])
            self.assertNotIn("private question", json.dumps(events))
        self.assertEqual(self.a.post("files/rows", uploadId=b["id"], study=sid)[0], 400)
        status, info = self.a.post("files/profile", uploadId=a["id"], types={"0":"number"})
        self.assertEqual(status, 200)
        self.assertEqual(info["fields"][0]["kind"], "number")
        self.assertEqual(self.verify.call_count, 1)

    def test_preview_is_paged_capacity_is_bounded_and_no_replay_fallback(self):
        _, data = self.a.upload("note.csv", b"code,reading\n"+b"001,42\n"*24)
        _, part = self.a.post("files/rows", uploadId=data["id"], offset=20)
        self.assertEqual((part["total"], len(part["rows"])), (24, 4))
        self.assertEqual(part["rows"][-1]["position"], 25)
        with patch("engine.files.store.MAX_FILES", 1):
            self.assertEqual(self.b.upload("other.csv", b"w\n2\n")[0], 400)
        _, graph = self.a.upload("pairs.csv", b"source,target\nA,A\nB,C\n")
        result = self.a.run(graph["id"])
        self.assertEqual(result["file"]["config"]["method"], "counts")
        self.assertTrue(any("unavailable" in w for w in result["file"]["warnings"]))
        self.assertEqual(result["file"]["facts"]["used"], 2)
        with patch("engine.files.store.MAX_VERSIONS", 1):
            _, events = self.a.post("analyze", key="busy", uploadId=graph["id"])
            self.assertIn("error", events[-1])
