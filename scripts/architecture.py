"""Render the portable paper figure from editable labels and coordinates."""

from pathlib import Path
from html import escape

out = Path("docs")
ink = "#122f48"
teal = "#007e72"
dim = "#405d70"
s = [
    """<svg xmlns="http://www.w3.org/2000/svg" width="1360" height="780" viewBox="0 0 1360 780" role="img" aria-labelledby="sl-title sl-desc">
<title id="sl-title">ScholarLens analysis and feedback loop</title>
<desc id="sl-desc">An interactive question passes through planning, optional read-only SQL, visualization generation, and review. Browser tests and reviewer feedback trigger bounded repairs. Users select rows in saved figures for further analysis.</desc>
<defs><pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r=".9" fill="#dae4e9"/></pattern>"""
]
for color, marker in [(ink, "arrow"), (teal, "loop")]:
    s.append(
        f'<marker id="{marker}" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 0 8Z" fill="{color}"/></marker>'
    )
s.append(
    '</defs><rect width="1360" height="780" fill="white"/><rect width="1360" height="780" fill="url(#dots)"/>'
)


def text(x, y, t, n=18, c=ink, b=400, font="Segoe UI,Arial,sans-serif", center=False):
    s.append(
        f'<text x="{x}" y="{y}" font-family="{font}" font-size="{n}" fill="{c}" font-weight="{b}" text-anchor="{"middle" if center else "start"}">{escape(t)}</text>'
    )


def mono(x, y, t, c=teal):
    text(x, y, t, 16, c, 600, "Consolas,monospace")


def box(x, y, w, h, c="white", stroke="#b2c5ce"):
    s.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{c}" stroke="{stroke}" stroke-width="1.5"/>'
    )


def arrow(d, loop=False, dash=False):
    a = "loop" if loop else "arrow"
    s.append(
        f'<path d="{d}" fill="none" stroke="{teal if loop else ink}" stroke-width="2" stroke-dasharray="{"7 5" if dash else "none"}" marker-end="url(#{a})"/>'
    )


mono(48, 44, "SCHOLARLENS    /    SYSTEM ARCHITECTURE")
text(48, 104, "From a research question to an executable figure", 43, ink, 400, "Georgia,serif")
box(48, 152, 1264, 88, ink, ink)
text(76, 204, "Research workspace", 23, "white", 650)
text(392, 204, "Question + selection", 20, "#9fe2d9")
text(764, 204, "Inspect and compare", 20, "#9fe2d9")
text(986, 204, "History, comparison & export", 20, "white")
arrow("M180 240 V336")
arrow("M1180 336 V240", True)
mono(196, 278, "INPUT")
mono(1196, 278, "RETURN")
arrow("M312 368 H360")
arrow("M656 368 H704")
arrow("M1000 368 H1048")
arrow("M292 336 V292 H852 V336", True, True)
text(386, 282, "Reuse unchanged rows", 17, teal, 600)
for x, w, num, name, rows in [
    (48, 264, "01", "Planner", ["Evaluate design options", "Set scope and contracts"]),
    (360, 296, "02", "Analyst", ["Declare SQL and operators", "Retain row provenance"]),
    (704, 296, "03", "Visualization", ["Implement the chosen design", "Bind marks to original rows"]),
    (1048, 264, "04", "Reviewer", ["Check design and SQL", "Read view and picking checks"]),
]:
    box(x, 336, w, 140)
    mono(x + 20, 374, num)
    text(x + 56, 375, name, 22, ink, 680)
    for i, t in enumerate(rows):
        text(x + 20, 420 + 26 * i, t, 17, dim)
    arrow(f"M{x+w//2} 476 v72")
arrow("M1100 476 V512 H864 M840 512 H580 V476", True, True)
arrow("M916 512 V476", True, True)
text(596, 536, "Up to two repair attempts", 16, teal, 600)
for x, w, name, lines in [
    (48, 264, "OpenAlex snapshot", ["Schema, samples and", "publication metadata"]),
    (360, 296, "Analysis runtime", ["Read-only SQL and operators", "on source or selected rows"]),
    (
        704,
        296,
        "Verifier",
        ["Observed calls and geometry", "Encodings and interactions"],
    ),
    (1048, 264, "Version store", ["Tables, code, events,", "parent ID and row indices"]),
]:
    box(x, 548, w, 120, "#edF7F6", "#a5cfc9")
    text(x + 20, 585, name, 20, teal, 670)
    for i, t in enumerate(lines):
        text(x + 20, 618 + i * 24, t, 17, dim)
arrow("M48 724 H112")
text(128, 730, "Execution and tool calls", 17, dim)
arrow("M396 724 H460", True, True)
text(476, 730, "Conditional paths", 17, dim)
text(736, 730, "Selected marks resolve to versioned rows for the next turn.", 18, teal, 600)
svg = "".join(s) + "</svg>"
(out / "architecture.svg").write_text(svg, encoding="utf-8")
(out / "architecture.html").write_text(
    '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ScholarLens architecture</title><style>@page{size:1360px 780px;margin:0}body{margin:0}main{overflow-x:auto}svg{display:block;min-width:1360px;margin:auto}</style></head><body><main>'
    + svg
    + "</main></body></html>",
    encoding="utf8",
)
