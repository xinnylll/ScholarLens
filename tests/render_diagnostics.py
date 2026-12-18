"""Offline Chrome regression for source coordinates, outside the paired scoring path."""
import json

from engine.agents import VerificationError, preflight
from engine.data import prepare, query
from engine.frame import render_arguments
from engine.repairs import locations
from tests.paired_score import PUBLIC


def expect_error(tables, code, design, number):
    try:
        preflight(tables, code, design=design, observe=True)
    except VerificationError as exc:
        if f"on line {number}" not in str(exc):
            raise AssertionError("Missing JavaScript location: " + str(exc)) from exc
        return exc
    raise AssertionError("Expected an execution error")


def main():
    prepare()
    path = PUBLIC.with_name("paired-20261219-r2") / "bibliography/harness/responses.json"
    plan, preparation, drawing = [json.loads(r["arguments"]) for r in json.loads(path.read_bytes())[:3]]
    design = plan["design"]
    tables = query(preparation["queries"])
    assert "d3" not in render_arguments(design)
    failed = expect_error(tables, drawing["code"], design, 20)
    assert failed.checks["missing_host_aliases"] == {"d3": (20,)}
    excerpts = locations(drawing["code"], str(failed))
    assert [e["line"] for e in excerpts] == [20] and "d3.select" in excerpts[0]["source"]
    # Different bundle lengths and newline conventions must not shift source lines.
    code = "// A runtime failure\r\nfunction render(){\r\n throw Error('fixture')\r\n}"
    for libs in ([], ["d3"], ["@observablehq/plot"]):
        problem = expect_error(tables, code, {**design, "libraries": libs}, 3)
        assert "missing_host_aliases" not in problem.checks
    print("Mapped one archived error and three multi-bundle controls to their original JavaScript lines.")


if __name__ == "__main__":
    main()
