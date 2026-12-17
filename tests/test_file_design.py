from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from engine.files.measures import calculate
from engine.files.planner import plan
from engine.files.reader import FileError, read
from engine.files.visual import compile_design
from engine.frame import frame, validate
from tests.file_visuals import cases

HERE = Path(__file__).parent / "fixtures/files"


class LocalDesignTests(unittest.TestCase):
    def test_changing_data_does_not_generate_executable_code(self):
        code = set()
        for key, method, data in cases():
            with self.subTest(key=key):
                intent = plan(data)
                result = calculate(intent)
                spec = compile_design(intent, result)
                self.assertEqual(method, intent.config["method"])
                self.assertEqual(set(result.tables), {m["table"] for m in spec["design"]["marks"]})
                self.assertEqual(spec["card"]["parameters"]["local"]["accepts"], result.semantics)
                self.assertTrue(spec["vis_ir"]["technique"]["options"][1]["rejection"])
                self.assertIn("d3", spec["vis_ir"]["libraries"])
                validate(spec["code"])
                code.add(spec["code"])
        self.assertEqual(len(code), 1)

    def test_display_precision_preserves_raw_centrality_and_lineage(self):
        data = next(d for k, _, d in cases() if k == "padded-ids")
        intent = plan(data)
        result = calculate(intent)
        spec = compile_design(intent, result)
        marks = spec["design"]["marks"]
        column = marks[0]["channels"]["r"]
        self.assertEqual(column, "display_betweenness")
        self.assertEqual(result.lineage[-1]["display"]["source"], "betweenness")
        self.assertEqual(result.trace[-1]["display"]["decimals"], 4)
        for r in result.tables["entities"]:
            self.assertEqual(r[column], round(r["betweenness"], 4))
        self.assertAlmostEqual(result.facts["peak"], .43763528138528146, places=14)
        self.assertNotEqual(round(result.facts["peak"], 4), result.facts["peak"])

    def test_new_compatible_card_needs_no_control_flow_change(self):
        data = read(".csv", b"x,y\n1,2\n4,5\n", None)
        intent = plan(data)
        result = calculate(intent)
        original = compile_design(intent, result)
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            with self.assertRaises(FileError):
                compile_design(intent, result, directory=directory)
            new = dict(original["card"], id="new-geometry", name="Independent observation pairs")
            del new["matched"], new["score"]
            (directory / "new-geometry.yaml").write_text(json.dumps(new), "utf8")
            updated = compile_design(intent, result, directory=directory)
            self.assertEqual(updated["design"]["selected"], new["name"])
            self.assertEqual(original["code"], updated["code"])

    def test_host_escapes_cells_and_column_names(self):
        raw = b'{"</script><script>bad()":[1,2],"tag":["</script><script>evil()","Normal"]}'
        source = read(".json", raw, None)
        intent = plan(source, config={"method":"compare"})
        result = calculate(intent)
        spec = compile_design(intent, result)
        doc = frame(dict(tables=result.tables, **spec))
        self.assertNotIn("</script><script>evil()", doc)
        self.assertNotIn("</script><script>bad()", doc)
        self.assertIn(r"\u003c/script>\u003cscript>evil()", doc)
        self.assertNotIn("evil()", spec["code"])

    def test_open_datasets_are_the_expected_bytes(self):
        for name, digest in [
            ("penguins.csv", "f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93"),
            ("co2-annmean-mlo.csv", "b1548ededea6f9b7eecac370753de8d8da6e0afafe1041f749a11db78c2e33c4"),
        ]:
            self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), digest)
