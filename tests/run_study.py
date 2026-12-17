"""External acceptance requests. Never imported by the application."""

import sys, json
from pathlib import Path
from engine.agents import Run, dump
from engine.data import prepare

prepare()
folder = Path("evidence/runs")
folder.mkdir(exist_ok=True)


def study(name, q, parent=None, sel=None):
    dest = folder / (name + ".json")
    if dest.exists():
        return json.loads(dest.read_text("utf-8"))
    print(name, q, flush=True)
    doc = Run(q, parent, sel, lambda e: print(e, flush=True)).run()
    dest.write_text(dump(doc), encoding="utf-8")
    return doc


a = study(
    "years",
    "How did cross-institution collaboration change by year? Use all articles as the denominator. Show the share in a clean line chart. Label each percentage directly. Include total papers and confirmed multi-institution counts in tooltips. Let me click years. Emphasize the change with a zoomed vertical scale and subtle grid.",
)
sel = {next(iter(a["checks"]["byTable"])): list(range(6))}
b = study(
    "network",
    "For the years I selected, explore the 42 authors with the most papers. Build an interactive force-directed coauthor network on these authors. Include every author, weighted links with paper IDs, and highlight neighbors on hover. Color by primary institution in the snapshot. Make links and authors selectable. Label the leading authors clearly. Return only two tables of authors and their ties, with deterministic ranks and no duplicate pairs. Spread the layout across the canvas after simulation. Use vivid colored nodes. Avoid a long legend or label collisions.",
    a,
    sel,
)
c = study(
    "bundle",
    "Keep exactly the same authors, edges, and weights. Use hierarchical edge bundling. Arrange the author leaves in a D3 radial cluster grouped by institution. Route each tie along the tree path from source leaf to target leaf via their lowest common ancestor with a bundle curve. Match the same institution colors as before. No legend. Show readable short author labels, highlight neighbors on hover, let me change bundling strength with a slider and select authors or links.",
    b,
)
print("Done")
