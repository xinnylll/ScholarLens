"""Deterministic host parity, publication protocol and static distribution checks."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from engine.files.reader import FileError
from engine.vis.dependencies import required
from engine.vis.retrieval import catalog
from pages.bridge import Session, VIEWPORTS
from scripts.pages import MODULES, LOCK, fetch_asset, recorded_selection, recording, sri, verified_recording

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "docs/browser"


def make_session():
    libs = required(None)
    cards = [c.model_dump() for c in catalog().values() if all(l.package in libs for l in c.libraries)]
    return Session(dict(cards=cards, libraries={k: v["version"] for k, v in libs.items()}))


def measured(draft):
    views = []
    for w, h in VIEWPORTS:
        bindings = [dict(table=k, covered=len(v)) for k, v in draft["tables"].items()]
        views.append(dict(width=w, height=h, bindings=bindings, select=True, keyboard_select=True,
                          tooltip=True, marks=sum(len(t) for t in draft["tables"].values())))
    return dict(id=draft["id"], views=views)


class PagesTests(unittest.TestCase):
    def test_followup_indices_belong_to_the_displayed_parent(self):
        prev = dict(id="previous", tables={"a":[{}, {}], "b":[{}]}, checks={"byTable":{"a":2}})
        self.assertEqual(recorded_selection(None, {}), {})
        self.assertEqual(recorded_selection(prev, dict(parent="previous", selection={"a":[1]})), {"a":[1]})
        for parent, selected in (("foreign", {"a":[0]}), ("previous", {"b":[0]}),
                                 ("previous", {"a":[2]}), ("previous", {"a":[1,1]})):
            with self.assertRaises(ValueError):
                recorded_selection(prev, dict(parent=parent, selection=selected))
        index = verified_recording()
        for item in index["turns"]:
            raw = ROOT / "runs" / index["edition"] / f"q{item['turn']}.json"
            result = json.loads(raw.read_bytes())
            self.assertEqual(item["usedSelection"], result["selection"])
            self.assertEqual(item["model"], result["model"])

    def test_staged_only_and_stale_or_incomplete_checks_rejected(self):
        engine = make_session()
        raw = b"Year,Value\n2023,2\n2024,5\n2025,11\n"
        record = engine.handle("open", {"name":"years.csv"}, raw)["result"]
        job = dict(uploadId=record["id"], scope="all")
        old = engine.handle("prepare", job)
        draft = engine.handle("prepare", job)
        self.assertNotEqual(old["id"], draft["id"])
        with self.assertRaises(FileError):
            engine.handle("publish", measured(old))
        for flaw in ("missing", "duplicate", "keyboard", "bindings"):
            checks = measured(engine.handle("prepare", job))
            if flaw == "missing":
                checks["views"].pop()
            elif flaw == "duplicate":
                checks["views"][-1] = checks["views"][0]
            elif flaw == "keyboard":
                checks["views"][0]["keyboard_select"] = False
            else:
                checks["views"][1]["bindings"][0]["covered"] = 0
            with self.assertRaises(FileError):
                engine.handle("publish", checks)
        self.assertEqual(engine.handle("state", {})["runs"], [])
        published = engine.handle("publish", measured(engine.handle("prepare", job)))
        doc = published["study"]
        self.assertEqual(doc["file"]["facts"]["change"], 9)
        self.assertEqual(doc["snapshot"], sha256(raw).hexdigest())
        self.assertEqual(doc["calls"], 0)
        self.assertEqual(doc["trace"][-1]["facts"], doc["file"]["facts"])
        engine.handle("prepare", job)
        engine.handle("remove", job)
        with self.assertRaises(FileError):
            engine.handle("study", {"id": doc["id"]})
        with self.assertRaises(FileError):
            engine.handle("publish", measured(draft))
        self.assertEqual(engine.state()["files"]["active"], [])

    def test_decoding_failures_do_not_publish_private_fragments(self):
        engine = make_session()
        for name, raw in [("bad.json", b'{"private-text"'), ("bad.xlsx", b"private-text"),
                          ("bad.csv", b"private-text,private-text\n1,3\n")]:
            with self.assertRaises(FileError) as error:
                engine.handle("open", {"name": name}, raw)
            self.assertNotIn("private-text", str(error.exception))
        self.assertEqual(engine.state()["files"]["active"], [])
        with self.assertRaises(FileError):
            engine.handle("unrecognized", {})

    def test_distribution_has_exact_hashes_and_no_provider_credentials(self):
        manifest = json.loads((PUBLIC / "manifest.json").read_bytes())
        paths = {path.relative_to(PUBLIC).as_posix() for path in PUBLIC.rglob("*") if path.is_file()}
        self.assertEqual(paths, set(manifest) | {"manifest.json"})
        for file, record in manifest.items():
            data = (PUBLIC / file).read_bytes()
            self.assertEqual(sha256(data).hexdigest(), record["sha256"])
            self.assertEqual(len(data), record["bytes"])
        index = (ROOT / "docs/index.html").read_text("utf8")
        for name in ("app.css", "app.js"):
            self.assertIn(sri((PUBLIC / name).read_bytes(), "sha384"), index)
        for name in ("app.js", "worker.js"):
            js = (PUBLIC / name).read_bytes()
            self.assertNotIn(b"/api/", js)
            for forbidden in (b"Authorization:", b"FILE_PROVIDER_KEY", b"FILE_SIGNING_KEY",
                              b"/chat/completions", b"FILE_ACCESS_CODE", b"168hours.top"):
                self.assertNotIn(forbidden, js)
        settings = json.loads((ROOT / "pages/file-access.json").read_bytes())
        self.assertEqual(set(settings), {"origin", "audience"})
        self.assertIn(settings["audience"], ("owner", "reviewers"))
        self.assertIn("connect-src 'self' " + settings["origin"] + ";", index)
        with ZipFile(PUBLIC / "engine.zip") as archive:
            permitted = {"engine/" + path for path in MODULES}
            self.assertEqual({n for n in archive.namelist() if n.startswith("engine/")}, permitted)
            for name in permitted:
                self.assertEqual(archive.read(name), (ROOT / name).read_bytes(), name)
            self.assertEqual(archive.read("bridge.py"), (ROOT / "pages/bridge.py").read_bytes())
            self.assertTrue(all(name.startswith(("engine/", "networkx/", "openpyxl/", "xlrd/", "et_xmlfile/",
                                                "defusedxml/")) or name in ("bridge.py", "catalog.json")
                                for name in archive.namelist()))
        self.assertTrue((ROOT / "docs/.nojekyll").exists())

    def test_recorded_guides_require_the_matching_run(self):
        session = recording()
        self.assertEqual(session["mode"], "recorded live")
        self.assertEqual(len(session["notes"]), len(session["turns"]))
        for n, note in enumerate(session["notes"], start=1):
            self.assertEqual(note["study_sha256"], session["files"][f"q{n}.json"])
            self.assertNotIn("{", note["reading"])
        self.assertEqual(session["standalone"], [4])
        # Only the independently audited layout revision has identical source rows.
        self.assertEqual(session["pairs"], {"3": 2})
        bridge = (PUBLIC / "linked.html").read_bytes()
        self.assertNotIn(b"__PUBLISHED_EMBEDS__", bridge)
        for n in session["turns"]:
            self.assertIn(session["files"][f"q{n}.embed.html"].encode(), bridge)
        self.assertEqual(session["turns"], [1,2,3,4])
        self.assertEqual([n["study_sha256"] for n in session["chinese"]],
                         [n["study_sha256"] for n in session["notes"]])
        self.assertTrue(all("{" not in n["reading"] for n in session["chinese"]))
        self.assertEqual({a["turn"] for a in session["parent_attempts"]}, {1})
        self.assertEqual({a["turn"] for a in session["attempts"]}, {2,3,4})
        proof = session["proof"]
        self.assertEqual(proof["turn"], 2)
        self.assertIn(session["inherited"]["release"], proof["before"])
        self.assertIn(session["path"], proof["after"])
        self.assertEqual(len(proof["views"]),3)
        for pair in proof["views"]:
            before, after = pair["before"], pair["after"]
            self.assertEqual([before["width"],before["height"]],[after["width"],after["height"]])
            self.assertLess(before["share"],.30)
            self.assertGreaterEqual(after["share"],.30)
            self.assertEqual(before["names"],0)
            self.assertGreaterEqual(after["names"],2)
            self.assertEqual(after["scroll"],0)
        with TemporaryDirectory() as tmp, patch("scripts.pages.SOURCE", Path(tmp)):
            path = Path(tmp) / "recording.en.json"
            notes = json.loads((ROOT / "pages" / path.name).read_bytes())
            notes[0]["study_sha256"] = notes[1]["study_sha256"]
            path.write_text(json.dumps(notes), "utf8")
            with self.assertRaisesRegex(ValueError, "translation"):
                recording()
            path.write_text("[]", "utf8")
            with self.assertRaisesRegex(ValueError, "Missing guide"):
                recording()
            path.write_bytes((ROOT / "pages" / path.name).read_bytes())
            chinese = path.with_name("recording.zh.json")
            notes = json.loads((ROOT / "pages" / chinese.name).read_bytes())
            notes.reverse()
            chinese.write_text(json.dumps(notes), "utf8")
            with self.assertRaisesRegex(ValueError, "translation"):
                recording()

    def test_runtime_rejects_unknown_source_or_sri(self):
        spec = LOCK["runtime"]
        self.assertEqual(spec["license"], "MPL-2.0")
        with self.assertRaisesRegex(ValueError, "Invalid source"):
            fetch_asset({**spec, "url":"https://invalid.example/download"}, "registry.npmjs.org", False)
        with patch("scripts.pages.CACHE", PUBLIC):
            with self.assertRaisesRegex(ValueError, "Integrity mismatch"):
                fetch_asset({**spec, "file":"app.js"}, "registry.npmjs.org", False)
