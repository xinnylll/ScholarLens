"""Negative controls for a just-rendered, local scripted study."""

import gzip
import json
from copy import deepcopy
from pathlib import Path

from tests.intent_audit import DATA, annual_audit, graph_audit, graph_reference, read


def rejected(fn, label):
    try:
        fn()
    except ValueError as exc:
        if "Intent audit failed" in str(exc):
            return
        raise
    raise AssertionError(f"Audit accepted altered {label}")


def run(folder):
    rows = json.loads(gzip.decompress(DATA.read_bytes()))
    first = read(folder / "q1.json")
    annual = read(folder / "q1.display.json")
    doc = read(folder / "q3.json")
    visible = read(folder / "q3.display.json")
    ref = graph_reference(rows, {d["year"] for d in first["tables"]["annual"]})
    tests = 0
    for name, field in (("annual", "uncertain"), ("annual", "high95"), ("contrast", "low95"),
                        ("trend", "p_two_sided")):
        bad = deepcopy(first)
        bad["tables"][name][0][field] += 0.01
        rejected(lambda: annual_audit(rows, bad, annual), field)
        tests += 1
    bad = deepcopy(annual)
    bad["ranges"][0]["high"] -= 3
    rejected(lambda: annual_audit(rows, first, bad), "whisker position")
    tests += 1
    for name, field in (("people", "community"), ("people", "betweenness"), ("people", "place"),
                        ("ties", "weight"), ("ties", "paper_ids")):
        bad = deepcopy(doc)
        row = bad["tables"][name][0]
        row[field] = "[]" if field == "paper_ids" else row[field]+1
        rejected(lambda: graph_audit(ref, bad, visible, True), field)
        tests += 1
    bad = deepcopy(visible)
    bad["pairs"][0]["selection"]["ties"].pop()
    rejected(lambda: graph_audit(ref, doc, bad, True), "pair selection")
    tests += 1
    bad = deepcopy(visible)
    bad["marks"][0]["label"] += "0"
    rejected(lambda: graph_audit(ref, doc, bad, True), "tooltip")
    tests += 1
    print(f"Audit rejected all {tests} synthetic changes without rewriting the study.")


if __name__ == "__main__":
    home = Path(".local/intent")
    run(home / read(home / "latest-mock.json")["directory"])
