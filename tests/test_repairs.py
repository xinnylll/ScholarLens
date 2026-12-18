import unittest

from engine import actions
from engine.repairs import Repairs, apply_patch, locations


class PatchTests(unittest.TestCase):
    def test_replace_multiple_ranges_and_reject_full_or_ambiguous_changes(self):
        source = "function render() {\n const a = 1;\n return a + 2\n}"
        before = {"code":source}
        patch = dict(edits=[dict(find="= 1", replace="= 5"), dict(find="+ 2", replace="+ 4")])
        changed, log = apply_patch(before, patch, sql=False)
        self.assertIn("a + 4", changed["code"])
        self.assertNotEqual(log["before"], log["after"])
        self.assertEqual([r["line"] for r in log["locations"]["code"]], [2,3])
        self.assertEqual(before["code"], source)
        for bad in ([source], ["a"], ["missing"], ["return a", "a + 2"], [" "]):
            with self.assertRaises(ValueError):
                apply_patch(before, dict(edits=[dict(find=s,replace="c") for s in bad]), sql=False)
        with self.assertRaises(ValueError):
            actions.FIX_DRAW.validate('{"edits":[],"code":"replace everything"}')

    def test_patch_only_one_query_and_keep_other_outputs(self):
        source = {"queries":{"a":"SELECT y FROM t","b":"SELECT z FROM t"}, "operators":[]}
        edits = {"edits":[dict(table="b", find="z", replace="year")]}
        changed, log = apply_patch(source, edits, sql=True)
        self.assertEqual(changed["queries"], {"a":"SELECT y FROM t","b":"SELECT year FROM t"})
        self.assertEqual(list(log["locations"]), ["b"])
        self.assertEqual(source["queries"]["b"], "SELECT z FROM t")
        with self.assertRaisesRegex(ValueError,"Missing editable"):
            apply_patch(source, {"edits":[dict(table="x",find="z",replace="y")]}, sql=True)

    def test_shared_budget_and_located_messages(self):
        revision = Repairs()
        for stage in ["plan", "sql", "visual"]:
            feedback = revision.next(stage,"unbound name on line 2", "function render() {\noops\n}")
            self.assertEqual(feedback["locations"][0]["line"], 2)
        with self.assertRaisesRegex(ValueError,"three repairs"):
            revision.next("visual","again")
        self.assertEqual(locations("function render(){\nmark(svg,'series',i)\n}", "series: missing rows")[0]["line"], 2)
