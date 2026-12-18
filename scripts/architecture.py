"""Editable source for Option A. The legacy docs/architecture.* files are never written.

Regeneration uses requirements-figure.txt and the installed npm lockfile offline.
The application itself does not import either optional font dependency.
Option A describes the article workflow. The separate engine/files/reader.py input
boundary feeds value-only tables into engine/files/profile.py outside that scope.
The local planner and measures retain a separate source index for each result row.
File bindings use the same mark host and three-view verification as the article path.
Their revisions remain in the loopback FileStore and bypass durable article history.
The file panels share the article host's selection, compare and verification controls.
File score display precision is recorded separately from the raw operator output.
The independent tests/file_audit.py operates on downloads, outside runtime planning.
The offline figure index is a distribution of checked outputs with no input to the planner.
The reviewer entry point binds the same local server with all provider settings removed.
File intent preserves the selected columns, period, aggregation, scope and extremum direction.
The paired-input example verifies two original exports outside the application.
The HTTP test uses the same snapshot initialization as the shared startup endpoint.
A separate capacity test checks the browser limit and both table bounds at the reader.
The default Pages route replays audited article studies from docs/agent-runs/.
It reuses the comparison component after checking the parent, source rows and settings.
The reader matches both guides to recording digests and links a paired geometry report.
The recordings and bilingual reading guides never enter fresh-question retrieval.
The Planner gets supported tags and channel keys. Visualization and the parser read
the same renderer policy. Neither capability list chooses a drawing technique.
The follow-up archive inherits its first selection by hash. Its independent question
starts from the shared snapshot without a parent. Both audits run outside the agents.
The separate Pages file route runs a WebAssembly worker in place of the loopback server.
It shares analysis.py, encoding.py, render.js and the source index. A browser-only
binding and sample interaction check gates publication to that tab's FileStore.
The separate service/worker.mjs handles the optional Planner, Analyst, Visualization
and Reviewer calls over an approved file profile. Raw records remain in the tab.
A separate read-only file replay consumes an integrity-checked record from docs/file-runs/.
The file service is outside the article diagram and the old review deployment.
"""

from base64 import b64encode
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "figures"
NAME = "scholarlens-option-a"
WIDTH, HEIGHT = 1008, 624  # Two drawing units per final typographic point.
NAVY, INK, TEAL = "#163a58", "#142f45", "#006f65"
MUTED, LINE = "#415e70", "#b5c6ce"
HONEY, SAND = "#835006", "#fff4dc"
MINT, WHITE = "#e6f5f1", "#fff"


def typeface():
    """Use the existing locked OFL font. Include the notice in the standalone SVG."""
    key = "node_modules/@fontsource-variable/source-sans-3"
    entry = json.loads((ROOT / "package-lock.json").read_text("utf8"))["packages"][key]
    font = (ROOT / key / "files/source-sans-3-latin-wght-normal.woff2").read_bytes()
    license_file = (ROOT / key / "LICENSE").read_bytes()
    if (entry["version"] != "5.2.5" or entry["license"] != "OFL-1.1"
            or entry["integrity"] != "sha512-E1H9AwACTF9dBWUpBfqHbn//OU08phTFWC1KZ08Ifjhjd7uzFfPyEMXZYNTYAPlTXvXYqb1+APIZ8WbHaSvNkg=="
            or sha256(font).hexdigest() != "c9015686cf54e5e643e2bffe8cf0aa2c3140f56b0d84c1a315845e8a31601db4"
            or sha256(license_file).hexdigest() != "18aabf190848725e2576eefb5c29ba06aac1029d02132252a7f312eac2e50cf3"):
        raise ValueError("Source Sans 3 font, lock entry or license changed")
    # Chrome can produce Type 3 glyph programs for variable fonts.
    # Freeze three weights to obtain searchable, embedded TrueType subsets.
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    original = TTFont(BytesIO(font), recalcTimestamp=False)
    rights = original["name"].getDebugName(0)
    css = []
    for weight, style in [(480, "Book"), (600, "Semibold"), (710, "Bold")]:
        fixed = instantiateVariableFont(original, {"wght": weight})
        fixed.flavor = None
        # Respect the OFL reserved family name when producing static instances.
        names = fixed["name"]
        for i, label in {1: "SL Figure", 2: style, 3: "SLFigure-" + style + "-1",
                         4: "SL Figure " + style, 6: "SLFigure-" + style,
                         16: "SL Figure", 17: style}.items():
            names.removeNames(nameID=i)
            names.setName(label, i, 3, 1, 0x409)
        stream = BytesIO()
        fixed.save(stream)
        data = b64encode(stream.getvalue()).decode("ascii")
        css.append('@font-face{font-family:SLFigure;src:url(data:font/ttf;base64,'
                   + data + ') format("truetype");font-style:normal;font-weight:' + str(weight) + '}')
    return "".join(css), escape(rights + "\n" + license_file.decode("utf8"))


def corner_path(points):
    """Round orthogonal bends without changing the attachment points."""
    def direction(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        if bool(dx) == bool(dy):
            raise ValueError("Only nonempty orthogonal segments are allowed")
        n = abs(dx) + abs(dy)
        return dx / n, dy / n, n

    path = ["M%d %d" % points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        ux, uy, n = direction(a, b)
        vx, vy, m = direction(b, c)
        r = min(8, n // 2, m // 2)
        if r < 6:
            raise ValueError("Not enough room for a corner")
        path.append("L%d %d Q%d %d %d %d" % (
            b[0] - r*ux, b[1] - r*uy, *b, b[0] + r*vx, b[1] + r*vy))
    direction(points[-2], points[-1])
    path.append("L%d %d" % points[-1])
    return " ".join(path)


def diagram():
    styles, license_text = typeface()
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="7in" height="4.33333333in" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="{NAME}-title {NAME}-desc">',
        f'<title id="{NAME}-title">ScholarLens local analysis workflow</title>',
        f'<desc id="{NAME}-desc">A selected mark supplies source rows to a new question, '
        'four roles work with deterministic tools, and verified studies can be inspected or replayed.</desc>',
        f'<metadata>Source Sans 3 Latin, @fontsource-variable/source-sans-3 5.2.5. {license_text}</metadata>',
        '<defs><style>' + styles + 'text{font-family:SLFigure,"Source Sans 3",Arial,sans-serif}'
        '</style>',
    ]
    put = out.append
    for key, color in (("flow", NAVY), ("turn", TEAL)):
        put(f'<marker id="{key}" viewBox="0 0 9 9" markerUnits="userSpaceOnUse" markerWidth="9" '
            'markerHeight="9" refX="8.8" refY="4.5" orient="auto">'
            f'<path d="M0 0 L9 4.5 L0 9 L2 4.5 Z" fill="{color}"/></marker>')
    put('</defs>')
    put(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{WHITE}"/>')

    def text(x, y, content, size=15.6, color=INK, weight=460, align="middle", width=None):
        weight = 480 if weight < 550 else 600 if weight < 665 else 710
        bounds = f' data-max="{width}"' if width else ''
        put(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}"{bounds}>{escape(content)}</text>')

    def rect(x, y, w, h, fill=WHITE, stroke="none", radius=0, sw=1.4):
        put(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}" rx="{radius}"/>')

    def note(x, y, w, h, cut=12):
        put(f'<path d="M{x} {y}h{w-cut}l{cut} {cut}v{h-cut}h-{w}Z" '
            f'fill="{SAND}" stroke="{HONEY}" stroke-width="1.4"/>')
        put(f'<path d="M{x+w-cut} {y}v{cut}h{cut}" fill="none" stroke="{HONEY}" stroke-width="1.2"/>')

    def connector(name, points, mode="flow", dotted=False):
        dash = ' stroke-dasharray="6 4"' if dotted else ''
        color = TEAL if mode == "turn" else NAVY
        put(f'<path data-route="{name}" d="{corner_path(points)}" fill="none" stroke="{color}" '
            f'stroke-width="1.85" marker-end="url(#{mode})"{dash}/>')

    def tag(cx, lane, title, w, color=TEAL):
        rect(cx-w/2, lane-26, w, 20)
        text(cx, lane-10, title, 14.8, color, 690, width=w-2)

    def box(name, kind, x, y, w, h, title, lines, *, title_size=18):
        put(f'<g id="{name}" data-box="{x} {y} {w} {h}" data-kind="{kind}">')
        if kind == "role":
            rect(x, y, w, h, NAVY, NAVY, 8)
            heading, body = WHITE, WHITE
        elif kind == "tool":
            rect(x, y, w, h, MINT, TEAL, 1)
            heading, body = TEAL, INK
        elif kind == "data":
            note(x, y, w, h)
            heading, body = HONEY, INK
        else:
            raise ValueError(kind)
        cy = y + h/2 - 10.5*len(lines) + 6.5
        text(x+w/2, cy, title, title_size, heading, 710, width=w-12)
        for i, line in enumerate(lines):
            text(x+w/2, cy+23+i*19.5, line, 15.4, body, 480, width=w-10)
        put('</g>')

    # The legend uses the same silhouettes as the drawing for grayscale reproduction.
    text(14, 31, "ScholarLens", 25, NAVY, 760, "start")
    text(170, 31, "Local analysis workflow", 18, MUTED, 520, "start")
    rect(507, 16, 23, 16, NAVY, radius=4)
    text(538, 30, "Model role", 15.6, INK, 600, "start")
    rect(645, 16, 23, 16, MINT, TEAL)
    text(676, 30, "Deterministic tool", 15.6, INK, 600, "start")
    note(845, 16, 22, 16, 5)
    text(876, 30, "Data artifact", 15.6, INK, 600, "start")
    rect(14, 48, 980, 1.2, LINE)
    for number, (x, title, room) in enumerate([
        (15, "Ask & select", 120), (173, "Understand", 132), (389, "Compute & compose", 193),
        (649, "Test & revise", 129), (810, "Inspect & follow up", 156),
    ], 1):
        put(f'<circle cx="{x+11}" cy="76" r="11.5" fill="{TEAL}"/>')
        text(x+11, 81.5, str(number), 16, WHITE, 710)
        text(x+30, 82, title, 18, INK, 710, "start", room)

    # Two independent feedback lines enter the role that can address the defect.
    connector("clarify", [(249, 183), (249, 130), (81, 130), (81, 183)], "turn", True)
    tag(165, 130, "CLARIFY", 91)
    connector("repair-sql", [(805, 338), (837, 338), (837, 123), (414, 123), (414, 183)], "turn", True)
    connector("repair-js", [(805, 314), (819, 314), (819, 163), (570, 163), (570, 183)], "turn", True)
    tag(625, 123, "REVISE SQL", 106)
    tag(694, 163, "REVISE CODE", 117)
    text(924, 121, "Up to 2 repairs", 16, TEAL, 700, width=143)
    text(924, 143, "Stop if unresolved", 15.3, MUTED, 500, width=143)

    # Main handoffs. Reuse joins at the data contract and bypasses SQL.
    connector("input", [(81, 273), (81, 299)])
    connector("profile", [(148, 347), (172, 347)])
    connector("candidates", [(249, 299), (249, 273)])
    connector("query", [(326, 216), (350, 216)])
    connector("execute", [(414, 273), (414, 299)])
    connector("rows", [(478, 347), (502, 347)])
    connector("reuse", [(326, 252), (338, 252), (338, 439), (570, 439), (570, 395)], "turn", True)
    tag(454, 439, "REUSE ROWS", 120)
    connector("compose", [(570, 299), (570, 273)])
    connector("preflight", [(638, 228), (662, 228)])
    connector("review", [(733, 273), (733, 299)])
    connector("pass", [(805, 377), (856, 377)])
    tag(830, 377, "PASS", 40, NAVY)
    connector("inspect", [(917, 299), (917, 273)])
    connector("follow-up", [(978, 228), (994, 228), (994, 485), (81, 485), (81, 395)], "turn")
    tag(536, 485, "FOLLOW UP", 106)
    text(97, 474, "Selected marks resolve to original table rows", 15.6, TEAL, 580, "start", 369)
    text(976, 474, "SQL can read the picked_annual rows", 15.6, TEAL, 580, "end", 365)

    # The selected glyph refers to the concrete zero-based index used in the study fixture.
    put('<g id="selection" data-box="15 183 133 90" data-kind="input">')
    rect(15, 183, 133, 90, "#f7fafb", LINE, 6)
    text(81.5, 204, "“What changed?”", 15.8, INK, 660, width=125)
    for k in range(6):
        x = 34 + 19*k
        if k == 2:
            put(f'<circle cx="{x}" cy="227" r="10" stroke="{TEAL}" stroke-width="1.6" fill="none"/>')
        color = TEAL if k == 2 else "#95a9b6"
        put(f'<circle cx="{x}" cy="227" r="5.2" fill="{color}"/>')
    text(81, 258, "annual[2]", 15.5, TEAL, 690)
    put('</g>')
    box("request", "data", 15, 299, 133, 96, "Request",
        ["Question", "Parent ID", "Table + indices"])
    box("profiler", "tool", 172, 299, 154, 96, "Profile & retrieve",
        ["Validate selection", "Infer type and size", "Find up to 5 cards"], title_size=17)
    box("planner", "role", 172, 183, 154, 90, "Planner",
        ["Compare designs", "Choose and justify", "Query or reuse"])
    box("analyst", "role", 350, 183, 128, 90, "Analyst", ["Declare queries", "and operators"])
    box("analysis", "tool", 350, 299, 128, 96, "Execution", ["Read-only SQL", "Run operators", "Track lineage"])
    box("contract", "data", 502, 299, 136, 96, "Rows + VisIR",
        ["Field roles", "Design choices", "Library set"])
    box("visualization", "role", 502, 183, 136, 90, "Visualization", ["Write interactive", "JavaScript"])
    # Layout includes the dominant-component footprint, named labels and interior overflow.
    # All are readbacks in this verifier, with the same existing repair route.
    box("verifier", "tool", 662, 183, 143, 90, "Verifier",
        ["AST + 3 viewports", "Marks + encodings", "Layout + picking"])
    box("reviewer", "role", 662, 299, 143, 96, "Reviewer",
        ["Read evidence", "Accept or request", "a repair"])
    box("store", "data", 856, 299, 122, 96, "Saved study",
        ["Tables + code", "Checks + trace", "Parent + picks"], title_size=17.3)
    box("viewer", "tool", 856, 183, 122, 90, "Inspect",
        ["Isolated iframe", "Compare, export", "mark / pick"])
    text(694, 429, "Failed checks can skip the Reviewer.", 15, MUTED, 480, "start", 288)

    # This linked path reuses a saved child query and code. It never invokes a model.
    rect(14, 502, 980, 48, "#eff8f6", "#b9dcd3", 4)
    text(29, 532, "Linked replay", 16.6, TEAL, 720, "start", 108)
    text(209, 532, "New selection", 15.6, INK, 520, width=118)
    text(446, 532, "Saved SQL + operators", 15.6, INK, 520, width=198)
    text(692, 532, "Retest saved code", 15.6, INK, 520, width=156)
    text(967, 532, "Save · 0 model calls", 15.6, TEAL, 660, "end", 177)
    for i, (start, end) in enumerate(((283, 338), (553, 608), (769, 813))):
        connector("replay-" + str(i), [(start, 526), (end, 526)], "turn")

    rect(14, 565, 980, 48, "#f0f4f7", radius=3)
    for i, (x, w, title, body) in enumerate([
        (14, 236, "Data", "OpenAlex + temporary tables"),
        (250, 277, "Budget checks", "9 calls · 46k tokens · 360 s"),
        (527, 226, "Isolation", "Browser sandbox + CSP"),
        (753, 241, "History", "Events + SQLite versions"),
    ]):
        if i:
            rect(x, 573, 1.2, 32, LINE)
        text(x+w/2, 584, title, 15.4, NAVY, 720, width=w-12)
        text(x+w/2, 604, body, 15.3, MUTED, 510, width=w-12)
    put('</svg>')
    return "\n".join(out)


def png_density(raw):
    """Write one standard pHYs chunk using pixels per metre, verifying chunk CRCs."""
    result = bytearray(raw[:8])
    if result != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG signature")
    at = 8
    while at < len(raw):
        length = int.from_bytes(raw[at:at+4], "big")
        chunk = raw[at:at+length+12]
        kind = chunk[4:8]
        if len(chunk) != length+12 or zlib.crc32(chunk[4:-4]) != int.from_bytes(chunk[-4:], "big"):
            raise ValueError("PNG checksum mismatch")
        if kind != b"pHYs":
            result.extend(chunk)
        if kind == b"IHDR":
            if struct.unpack(">II", chunk[8:16]) != (2100, 1300):
                raise ValueError("Expected 7-inch, 300 dpi raster")
            p = b"pHYs" + struct.pack(">IIB", 11811, 11811, 1)
            result.extend(struct.pack(">I", 9) + p + struct.pack(">I", zlib.crc32(p)))
        at += len(chunk)
    return bytes(result)


def render(directory):
    svg = diagram()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (NAME + ".svg")).write_text(svg + "\n", "utf8", newline="\n")
    page = ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>ScholarLens local analysis workflow</title>'
            '<style>@page{size:672px 416px;margin:0}body{margin:0;background:white}'
            'svg{display:block;width:100%;height:auto}main{max-width:1512px;margin:auto}'
            '@media print{main{width:672px;height:416px}svg{height:416px}}</style>'
            '<main>' + svg + '</main></html>\n')
    (directory / (NAME + ".html")).write_text(page, "utf8", newline="\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["--density"]:
        sys.stdout.buffer.write(png_density(sys.stdin.buffer.read()))
    else:
        render(Path(sys.argv[1]) if len(sys.argv) == 2 else OUTPUT)
