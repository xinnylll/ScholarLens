from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from engine import artifacts
from engine.compute import execute as reference
from engine.sandbox import environment, execute, guard
from tests.test_compute import GRAPH, triangles


class WorkerTests(unittest.TestCase):
    def test_bounded_worker_reproduces_rows_and_lineage(self):
        tables = triangles()
        expected = reference(tables, GRAPH)
        actual = execute(tables, GRAPH)
        self.assertEqual(actual.tables, expected.tables)
        self.assertEqual(actual.lineage, expected.lineage)
        self.assertEqual([v.get("seed") for v in actual.trace],[v.get("seed") for v in expected.trace])
        self.assertEqual(tables, triangles())

    def test_environment_and_capability_boundaries(self):
        with patch.dict(os.environ, {"PROVIDER_ACCESS_TOKEN":"private", "PYTHONPATH":"untrusted",
                                     "HTTP_PROXY":"private", "OPENAI_API_KEY":"private"}):
            self.assertNotIn("private", environment().values())
            self.assertNotIn("PYTHONPATH", environment())
        for event, args in [("subprocess.Popen",()),("socket.connect",()),("open",("name","w",os.O_CREAT))]:
            with self.assertRaises(PermissionError):
                guard(event, args)
        with self.assertRaises(ValueError):
            execute(triangles(), [{"op":"eval"}])
        with self.assertRaisesRegex(ValueError, "time limit"):
            execute(triangles(), GRAPH, timeout=0)
        seen = []
        def cancel():
            seen.append(1)
            if len(seen)>1:
                raise RuntimeError("cancelled")
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            execute(triangles(), GRAPH, check=cancel)

    def test_checked_disk_references_and_bounded_context(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(artifacts, "DIRECTORY", Path(tmp)):
            data = {"big":[{"value": str(i)*300} for i in range(200)], "small":[{"value":"ok"}]}
            refs = artifacts.persist(data)
            self.assertEqual(refs["small"]["storage"], "inline")
            ident = refs["big"]["id"]
            self.assertEqual(artifacts.restore(ident), data["big"])
            manifest = artifacts.context(data, 2, refs)
            self.assertEqual(manifest["big"]["id"], ident)
            self.assertNotIn(tmp, json.dumps(manifest))
            self.assertLess(len(json.dumps(manifest)), 1024)
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)
            with self.assertRaises(ValueError):
                artifacts.restore("../data")
            next(Path(tmp).iterdir()).write_text("[]")
            with self.assertRaisesRegex(ValueError,"Changed"):
                artifacts.restore(ident)
            self.assertEqual(artifacts.persist(data), refs)
            self.assertEqual(artifacts.restore(ident), data["big"])
