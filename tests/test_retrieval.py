import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from engine.data import ROOT, profile, prepare
from engine.frame import frame
from engine.vis.dependencies import REGISTRY, available, read_bundle, resolve
from engine.vis.ir import VisIR, choose, compile_ir
from engine.vis.profile import DataProfiler
from engine.vis.retrieval import catalog, retrieve, shortlist
from tests.test_workflow import plan


def setUpModule():
    prepare()


def search_probes():
    questions = json.loads((ROOT / "tests/retrieval_cases.json").read_text("utf8"))
    libs, db = available(), profile()
    output = []
    for q in questions:
        data = DataProfiler.infer(q, db)
        candidates = retrieve(q, data, libs)
        output.append({"question": q, "candidates": len(candidates),
                       "first": candidates[0]["name"] if candidates else None})
    return output


class TechniqueTests(unittest.TestCase):
    def test_ids_are_data(self):
        cards = catalog()
        self.assertTrue(25 <= len(cards) <= 35)
        for root in ("engine", "src", "scripts"):
            for file in (ROOT / root).rglob("*"):
                if file.suffix not in (".py", ".tsx", ".ts", ".js", ".mjs", ".md"):
                    continue
                if "node_modules" in file.parts:
                    continue
                src = file.read_text("utf8")
                for name in cards:
                    self.assertNotIn(name, src, f"Hardcoded technique ID {name} in {file}")

    def test_ir_schema_and_failed_choice(self):
        schema = json.loads((ROOT / "engine/vis/schema.json").read_text("utf8"))
        self.assertEqual(schema, VisIR.model_json_schema())
        with self.assertRaisesRegex(ValueError, "retrieved"):
            choose({"card": "never-retrieved"}, [])
        with self.assertRaisesRegex(ValueError, "justify"):
            choose({}, [])

    def test_profiling_and_scale(self):
        rows = dict(items=[{"id": i} for i in range(4)],
                    pairs=[dict(source=0, target=1, weight=3), dict(source=1, target=2, weight=1)])
        p = DataProfiler.observe(rows)
        self.assertEqual((p["nodes"], p["edges"], p["weighted"]), (4, 2, True))
        self.assertAlmostEqual(p["density"], 1 / 3)
        p = DataProfiler.infer("Show all author collaborations", profile())
        self.assertEqual(p["items"], profile()["authors"]["count"])
        self.assertIsNone(p["edges"])
        hits = retrieve("Show all author collaborations", p, REGISTRY)
        self.assertTrue(hits)
        self.assertTrue(all(c["renderer"] == "webgl" for c in hits))
        self.assertEqual(retrieve("Show all author collaborations", p, {}), [])
        p = DataProfiler.infer("2019 到 2024 年合作占比的抽样误差", profile())
        self.assertEqual(p["abstractions"][0], "temporal")
        self.assertIn("uncertainty", p["tasks"])
        prev = dict(tables=rows, operators=[dict(op="graph.louvain")])
        p = DataProfiler.infer("保持同一批实体和连接", profile(), prev)
        self.assertEqual((p["items"], p["edges"]), (4, 2))
        self.assertEqual(p["abstractions"][0], "network+hierarchy")

    def test_ten_intents_are_reproducible(self):
        results = search_probes()
        self.assertEqual(len(results), 10)
        self.assertEqual(results, search_probes())
        self.assertTrue(all(r["candidates"] <= 5 for r in results))
        if set(available()) == set(REGISTRY):
            self.assertTrue(all(r["first"] for r in results))

    def test_scale_and_dependency_constraints(self):
        q = "How does the annual rate vary with sampling uncertainty?"
        candidates = retrieve(q, DataProfiler.infer(q, profile()), available())
        selected = candidates[0]
        response = plan(selected["name"], [dict(table="records", tag="circle")], [])
        design = response["design"]
        del design["proposal"]
        design.update(card=selected["id"], libraries=[])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            choose(design, candidates)
        del design["libraries"]
        card = choose(design, candidates)
        ir = compile_ir(response, shortlist(candidates), card, {"records": [{"year": i} for i in range(5)]}, [])
        self.assertEqual(ir["technique"]["options"][0]["score"], selected["score"])
        with self.assertRaisesRegex(ValueError, "scale"):
            compile_ir(response, candidates, card, {"records": [{}] * (card["size"]["max"] + 1)}, [])

    def test_library_boundaries(self):
        self.assertEqual(list(resolve(["sigma"])), ["graphology", "sigma"])
        with self.assertRaisesRegex(ValueError, "Unapproved"):
            resolve(["../new"])
        no_lib = frame(dict(code="function render(){}", tables={}, design={"libraries": []}))
        self.assertLess(len(no_lib), 30000)
        self.assertLess(len(no_lib), len(read_bundle("d3")))
        with tempfile.TemporaryDirectory() as tmp, patch("engine.vis.dependencies.STATE", Path(tmp)):
            with self.assertRaisesRegex(ValueError, "Missing"):
                read_bundle("d3")
            lib = Path(tmp) / "lib"
            lib.mkdir()
            (lib / "d3.js").write_text("modified", "utf8")
            with self.assertRaisesRegex(ValueError, "integrity"):
                read_bundle("d3")


if __name__ == "__main__":
    for case in search_probes():
        print(case["candidates"], case["first"], "·", case["question"])
