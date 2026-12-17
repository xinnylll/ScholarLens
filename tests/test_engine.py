import unittest, sqlite3, threading, time
from unittest.mock import patch
from engine.data import prepare, query, checked_rows
from engine.agents import Run, Stopped
from engine.frame import validate


def setUpModule():
    prepare()


def simple_plan():
    return dict(
        mode="query", scope="test", goal="test", title="unit", needs=[],
        design=dict(
            selected="Text", proposal="Test-only single number", rationale="One aggregate value", primitives=[],
            marks=[{"table": "out", "tag": "text"}],
            options=[
                {"name": "Text", "basis": "One value"},
                {"name": "Table", "basis": "Could show exact numbers", "rejection": "Only one value"},
            ],
        ),
    )


class HarnessTests(unittest.TestCase):
    def test_sql_boundaries(self):
        for stmt in (
            "DELETE FROM papers",
            "SELECT * FROM sqlite_master",
            'SELECT load_extension("x")',
            "SELECT * FROM authors",
            "SELECT 42; SELECT 1",
            "SELECT 1 as a, 2 as a",
        ):
            with self.subTest(stmt=stmt), self.assertRaises((ValueError, sqlite3.Error)):
                query({"result": stmt})

    def test_empty(self):
        with self.assertRaisesRegex(ValueError, "No rows"):
            query({"items": "select * from papers where year<1800"})

    def test_selection(self):
        t = {"observations": [{"amount": 2}, {"amount": 5}]}
        self.assertEqual(
            query(
                {"m": "select sum(amount) as v from picked_observations"},
                t,
                {"observations": [0, 0]},
            ),
            {"m": [{"v": 2}]},
        )
        for bad in (-1, 1.1, True, 3):
            with self.assertRaises(ValueError):
                checked_rows(t, {"observations": [bad]})

    def test_timeout_and_cancel(self):
        a = Run("test")
        a.start -= 361
        with self.assertRaisesRegex(Stopped, "limit"):
            a.run()
        b = Run("test")
        b.cancel.set()
        with self.assertRaisesRegex(Stopped, "cancelled"):
            b.run()
        with self.assertRaises(sqlite3.OperationalError):
            query({"tot": "select count(*) from credits a, papers b"}, stop=lambda: True)

    def test_guard(self):
        for body in [
            'fetch("x")',
            "eval(x)",
            "document.cookie",
            "window.parent.postMessage(1)",
            "</script>",
        ]:
            with self.assertRaises(ValueError):
                validate("function render(){" + body + "}")

    def test_repair_budget_with_injected_failure(self):
        plan = simple_plan()
        err = {"queries": {"out": "SELECT absent_field FROM papers"}, "method": "test"}
        a = Run("unit")
        with patch.object(a, "ask", side_effect=[plan, err, err, err]) as m, self.assertRaisesRegex(
            ValueError, "absent_field"
        ):
            a.run()
        self.assertEqual(m.call_count, 4)
        self.assertEqual(sum(e["action"] == "Repair requested" for e in a.events), 2)

    def test_recovery_with_injected_failure(self):
        a = Run("unit")
        with patch.object(
            a,
            "ask",
            side_effect=[
                simple_plan(),
                dict(queries={"out": "SELECT absent_field FROM papers"}, method="test"),
                dict(queries={"out": "SELECT count(*) n FROM papers"}, method="test"),
                "function render(){}",
                dict(decision="pass", note="test", caption="test"),
            ],
        ), patch("engine.agents.preflight", return_value={"visible": 1, "clipped": 0}):
            d = a.run()
        self.assertTrue(any("absent_field" in h["detail"] for h in d["history"]))
        self.assertEqual(d["tables"]["out"][0]["n"], 2601)
