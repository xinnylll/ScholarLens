"""Validate and lay out an offline, paired-input example from browser downloads."""

import csv
from decimal import Decimal
from html import escape
from pathlib import Path
from shutil import copyfile

from .file_gallery import ROOT, check, load

BASE = ROOT / ".local/file-questions"
NAME = "月度记录.csv"
KEYS = ("month-increase", "region-low", "region-high", "region-count", "month-decrease", "summary-only")


def require(value):
    if not value:
        raise ValueError("Inconsistent controlled upload. Rerun npm run check:questions.")


def collect(output):
    """Recalculate from each source before displaying any comparison."""
    rows, pairs, headers = {}, {}, {}
    group = load(BASE / "questions.json")
    require([case["tag"] for case in group] == list(KEYS))
    for case in group:
        channel, tag = case["input"], case["tag"]
        require(channel in {"A", "B"})
        path = BASE / channel / NAME
        check(path, case["digest"])
        if channel not in rows:
            with path.open(encoding="utf-8-sig", newline="") as f:
                headers[channel], *records = csv.reader(f)
            rows[channel] = records
            (output / channel).mkdir()
            copyfile(path, output / channel / NAME)
        record = BASE / (tag + ".json")
        check(record, case["record"])
        doc = load(record)
        data = doc["file"]
        cfg = data["config"]
        require(data["name"] == NAME and case["method"] == cfg and case["digest"] == data["digest"])
        require(doc["calls"] == 0 and doc["caption"] == case["caption"] and doc["question"] == case["question"])
        require(data["facts"]["used"] == len(rows[channel]) == data["facts"]["scope"])
        require(data["positions"] == list(range(2, 2+len(rows[channel]))))
        copyfile(record, output / record.name)
        copyfile(BASE / (tag + ".png"), output / (tag + ".png"))
        if tag not in (KEYS[0], KEYS[4]):
            continue
        figure = BASE / (tag + ".html")
        check(figure, case["html"])
        require(escape(doc["caption"]) in figure.read_text("utf8"))
        require(cfg["stat"] == "sum" and cfg["period"] == "month")
        monthly = {}
        for index, row in enumerate(rows[channel]):
            monthly.setdefault(row[cfg["x"]][:7], []).append(index)
        points = doc["tables"]["observations"]
        require([pt["date"] for pt in points] == sorted(monthly) and len(points) == 2)
        for j, point in enumerate(points):
            indexes = monthly[point["date"]]
            total = sum(Decimal(rows[channel][i][cfg["y"]]) for i in indexes)
            require(total == Decimal(str(point["value"])) and data["members"]["observations"][j] == indexes)
        delta = Decimal(str(points[-1]["value"])) - Decimal(str(points[0]["value"]))
        require(delta == Decimal(str(data["facts"]["change"])))
        copyfile(figure, output / figure.name)
        pairs[channel] = (case, points, delta)
    require(headers["A"] == headers["B"])
    require(pairs["A"][0]["question"] == pairs["B"][0]["question"])
    require(pairs["A"][0]["method"] == pairs["B"][0]["method"])
    require(pairs["A"][2] * pairs["B"][2] < 0)
    copyfile(BASE / "questions.json", output / "questions.json")
    return headers["A"], rows, pairs


def build_change(output):
    output.mkdir()
    headers, rows, pair = collect(output)
    table = ["<tr>" + "".join("<th>" + escape(v) + "</th>" for v in headers) + "</tr>"]
    changes = []
    for i, (a, b) in enumerate(zip(rows["A"], rows["B"], strict=True)):
        cells = []
        for j, (before, after) in enumerate(zip(a, b, strict=True)):
            values = escape(before)
            if before != after:
                changes.append((i+2, j))
                values = f"<mark>{values} → {escape(after)}</mark>"
            cells.append("<td>" + values + "</td>")
        table.append("<tr>" + "".join(cells) + "</tr>")
    require(len(changes) == 1 and changes[0][1] == pair["A"][0]["method"]["y"])
    index, field = changes[0]
    page = (Path(__file__).with_name("file_change.html")).read_text("utf8")
    caption = escape(pair["A"][0]["question"])
    page = page.replace("{{question}}", caption).replace("{{file}}", escape(NAME))
    page = page.replace("{{table}}", "\n".join(table)).replace("{{row}}", str(index))
    page = page.replace("{{column}}", escape(headers[field]))
    panels = []
    for key in ("A", "B"):
        case, points, change = pair[key]
        tag = case["tag"]
        numbers = " → ".join(f"{pt['value']:,g}" for pt in points)
        panels.append(f"""
        <section>
          <div class="result">
            <div><strong>File {key}</strong> <code>{case['digest'][:12]}</code></div>
            <span class="numbers">{numbers} <b>({change:+g})</b></span>
          </div>
          <iframe src="{tag}.html" title="Monthly result for file {key}"
                  referrerpolicy="no-referrer" sandbox="allow-scripts"></iframe>
          <div class="downloads">
            <a href="{key}/{NAME}" download>CSV {key}</a>
            <a href="{tag}.html" target="_blank" rel="noopener">Open figure ↗</a>
            <a href="{tag}.json" target="_blank" rel="noopener">Study JSON</a>
            <a href="{tag}.png" target="_blank" rel="noopener">Screenshot</a>
          </div>
        </section>""")
    (output / "index.html").write_text(page.replace("{{panels}}", "\n".join(panels)), "utf8")
