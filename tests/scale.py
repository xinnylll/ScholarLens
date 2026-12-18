"""Offline, scripted full-population acceptance run. Never calls a real provider."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from engine.agents import Run, dump
from engine.data import STATE, RELATIONS, prepare, profile
from engine.frame import frame, offline
from engine.vis.dependencies import available
from engine.vis.profile import DataProfiler
from engine.vis.retrieval import retrieve
from tests.tool_replies import replies

OUT = STATE / "scale"
CASES = {
    "shared_works": "Show the full network of collaborations among all authors, including isolates.",
    "internal_references": "Show all internal citations between papers, with external reference counts.",
}


def renderer(name):
    return (Path(__file__).parent / "renderers" / (name + ".js")).read_text("utf8")


def canvas_fixture():
    data = dict(samples=[dict(name="First", x=50, y=80), dict(name="Second", x=240, y=80)],
                lines=[dict(source=0, target=1)])
    design = dict(libraries=[], primitives=[], renderer="canvas", selected="Canvas test",
                  marks=[dict(table=k, tag="canvas") for k in data])
    doc = dict(tables=data, design=design, code=renderer("canvas"))
    (OUT / "canvas.html").write_text(frame(doc, probe=True), encoding="utf8")


def responses(key):
    question = CASES[key]
    record = RELATIONS[key]
    graph = record["graph"]
    cards = retrieve(question, DataProfiler.infer(question, profile()), available())
    assert cards and all(c["renderer"] == "webgl" for c in cards), cards
    card = cards[0]
    plan = dict(mode="query", title=card["name"], needs=[], scope=record["description"], goal=question,
                design=dict(
                    selected=card["name"], renderer=card["renderer"], card=card["id"],
                    rationale="The complete population exceeds the available SVG node limits.",
                    options=[
                        dict(card=card["id"], name=card["name"], basis="Local GPU renderer and stable IDs"),
                        dict(name="SVG", basis="Native per-row hit targets",
                             rejection="No compatible card covers the requested full population"),
                    ],
                    libraries=["d3", *[v["package"] for v in card["libraries"]]],
                    primitives=["Graphology", "Sigma", "d3.pack"],
                    interactions=["hover", "zoom", "pan", "selection", "group totals"],
                    marks=[dict(table=graph["table"], key=graph["key"], tag="canvas"),
                           dict(table=graph["edges"], tag="canvas")],
                ))
    operators = [] if graph["directed"] else [
        dict(op="graph.louvain", **{k: v for k, v in graph.items() if k != "directed"})
    ]
    analyst = dict(projection=key, queries={}, operators=operators, method=record["description"])
    review = dict(decision="pass", note="Benchmark mock. Check the measured coverage separately.",
                  caption="Zoom for detail or choose Group totals. Colors repeat across groups.")
    return [plan, analyst, renderer("population"), review]


def study(key):
    with patch("engine.agents.configuration", return_value=(
        dict(provider="mock", model="mock-population", live=True), "local-scale-fixture-private", "http://127.0.0.1/"
    )), patch("engine.agents.requests.post", side_effect=replies(responses(key))) as mock:
        doc = Run(CASES[key]).run()
    assert mock.call_count == 4
    assert doc["projection"] == key and doc["vis_ir"]["renderer"] == "webgl"
    for view in doc["checks"]["views"]:
        assert all(t["coverage"] == 1 for t in view["bindings"])
        assert view["select"] and view["tooltip"] and view["keyboard_select"]
    (OUT / (key + ".json")).write_text(dump(doc), encoding="utf8")
    (OUT / (key + ".html")).write_text(offline(doc), encoding="utf8")
    (OUT / (key + ".frame")).write_text(frame(doc), encoding="utf8")
    print(key, doc["fingerprint"], [(v["width"], v["visible"], v["render_ms"])
                                     for v in doc["checks"]["views"]], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--canvas", action="store_true")
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    prepare()
    canvas_fixture()
    if not args.canvas:
        for key in ([args.case] if args.case else CASES):
            study(key)
