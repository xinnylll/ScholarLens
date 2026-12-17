"""Playwright-backed proof of measured mark contracts for files. Uses loopback only."""
import json
from pathlib import Path

import networkx as nx

from engine.agents import preflight, VerificationError
from engine.files.measures import calculate
from engine.files.planner import plan
from engine.files.reader import read
from engine.files.visual import compile_design
from engine.frame import frame
from engine.data import STATE


def cases():
    graph = nx.karate_club_graph()
    yield "ties", "connections", read(".json", json.dumps([
        dict(source=i, target=j, weight=d["weight"]) for i, j, d in graph.edges(data=True)
    ]).encode(), None)
    yield "padded-ids", "connections", read(".json", json.dumps([
        dict(source=f"P{i:02}", target=f"P{j:02}", weight=d["weight"])
        for i, j, d in graph.edges(data=True)
    ]).encode(), None)
    for key, method, rows in [
        ("negative", "compare", "Region,Cost\nEast,3\nSouth,-5\nWest,0\nWest,0\n"),
        ("counts", "counts", "Group\nalpha\nbeta\nalpha\ngamma\nbeta\nbeta\n"),
        ("numeric", "distribution", "Duration\n" + "".join(f"{i % 17}\n" for i in range(99))),
        ("pairs", "pairs", "length,ratio,group\n1,2,A\n3,4,A\n3,4,B\n2,3,A\n8,9,D\n8,2,C\n"),
        ("intervals", "rates", "Group,success,total\nA,2,11\nB,6,10\nC,0,9\nD,5,5\n"),
        ("cells", "crosstab", "Region,Day\nEU,Fri\nCN,Mon\nEU,Tue\nEU,Mon\nEU,Mon\n"),
        ("series", "series", "date,Value\n2020,80\n2021,75\n2023,85\n2024,77\n"),
        ("single", "distribution", "constant\n0\n"),
    ]:
        yield key, method, read(".csv", rows.encode(), None)
    for name, method in [("penguins.csv","pairs"), ("co2-annmean-mlo.csv","series")]:
        p = Path(__file__).parent / "fixtures/files" / name
        if p.exists():
            yield name, method, read(".csv", p.read_bytes(), None)


def main():
    import sys
    root = STATE / "files-qa"
    root.mkdir(exist_ok=True, parents=True)
    errors = []
    for key, expected, data in cases():
        if sys.argv[1:] and key not in sys.argv[1:]:
            continue
        try:
            intent = plan(data)
            assert intent.config["method"] == expected, intent.config
            result = calculate(intent)
            design = compile_design(intent, result)
            doc = dict(tables=result.tables, network=result.network, **design)
            (root / (key + ".html")).write_text(frame(doc), "utf8")
            checks = preflight(result.tables, design["code"], design=design["design"], network=result.network)
            (root / (key + ".json")).write_text(json.dumps(checks), "utf8")
            assert len(checks["views"]) == 3
            for view in checks["views"]:
                assert all(b["coverage"] == 1 for b in view["bindings"])
                assert all(e["ok"] for e in view["encodings"])
                assert view["select"] and view["tooltip"] and view["keyboard_select"]
                assert view["layout"]["clipped"] == 0 and view["layout"]["label_overlap"] == 0, view["layout"]
            print(key, design["design"]["selected"], checks["marks"], [v["issues"] for v in checks["views"]], flush=True)
        except Exception as exc:
            if isinstance(exc, VerificationError):
                (root / (key + ".json")).write_text(json.dumps(exc.checks), "utf8")
            print(key, type(exc).__name__, str(exc)[:500], flush=True)
            errors.append(key)
    assert not errors, errors
    print("All file designs passed on three viewports.")


if __name__ == "__main__":
    main()
