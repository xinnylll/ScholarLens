"""Compare the stored diagnostics with a new reading of the SVG in Chrome.

The browser supplies the same arc-length samples mandated by the protocol.
All measurements below are independent of the production JavaScript metrics.
This reference covers the scripted exercise and the released SVG conversation.
"""

from collections import defaultdict
from itertools import combinations
from math import cos, floor, fsum, hypot, radians, sqrt
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from typing import NamedTuple

from tests.intent_audit import check, near, read


class Section(NamedTuple):
    edge: int
    ends: frozenset
    start: complex
    vector: complex
    length: float
    stroke: float

    def distance(self, point):
        # Resolve the query into longitudinal and normal components.
        relative = (point - self.start) / self.vector
        beyond = max(-relative.real, 0, relative.real - 1)
        return hypot(beyond, relative.imag) * self.length


def cross(a, b):
    return (a.conjugate() * b).imag


def crossings(segments):
    """Sweep along x and count pairs once, even if curves meet repeatedly."""
    def span(s):
        a, b = s.start, s.start + s.vector
        return min(a.real, b.real), max(a.real, b.real), min(a.imag, b.imag), max(a.imag, b.imag), s

    active, pairs = [], set()
    for left, right, top, bottom, s in sorted(map(span, segments), key=lambda a: a[0]):
        active = [a for a in active if a[0] >= left - 1e-6]
        for _, low, high, t in active:
            if low > bottom + 1e-6 or high < top - 1e-6 or not s.ends.isdisjoint(t.ends):
                continue
            area = cross(s.vector, t.vector)
            if abs(area) < 1e-7:
                continue
            gap = t.start - s.start
            if (-1e-7 <= cross(gap, t.vector) / area <= 1 + 1e-7
                    and -1e-7 <= cross(gap, s.vector) / area <= 1 + 1e-7):
                pairs.add(frozenset((s.edge, t.edge)))
        active.append((right, top, bottom, s))
    return len(pairs)


def ink(segments, width, height):
    """Check disk-swept segments only at pixel centers, using two sets."""
    fixed, weighted = set(), set()
    for s in segments:
        margin = max(0.75, s.stroke / 2)
        end = s.start + s.vector
        xs = sorted([s.start.real, end.real])
        ys = sorted([s.start.imag, end.imag])
        for x in range(max(0, floor(xs[0] - margin)), min(width, floor(xs[1] + margin) + 1)):
            for y in range(max(0, floor(ys[0] - margin)), min(height, floor(ys[1] + margin) + 1)):
                distance = s.distance(complex(x + 0.5, y + 0.5))
                if distance <= 0.75:
                    fixed.add((x, y))
                if distance <= s.stroke / 2:
                    weighted.add((x, y))
    return len(fixed), len(weighted)


def stress(coords, pairs):
    """Floyd–Warshall followed by normalized residuals from a one-parameter fit."""
    ids = list(coords)
    n = len(ids)
    idx = {key: i for i, key in enumerate(ids)}
    steps = [[0 if i == j else n for j in range(n)] for i in range(n)]
    for a, b in pairs:
        i, j = idx[a], idx[b]
        steps[i][j] = steps[j][i] = 1
    for k in range(n):
        for row in steps:
            for j in range(n):
                row[j] = min(row[j], row[k] + steps[k][j])
    data = [(abs(coords[ids[i]][0] - coords[ids[j]][0]), steps[i][j])
            for i, j in combinations(range(n), 2) if steps[i][j] < n]
    scale = fsum(r*d for r, d in data) / fsum(d*d for _, d in data)
    return sqrt(fsum((r-scale*d)**2 for r, d in data) / fsum(r*r for r, _ in data))


def labels(scene):
    def area(rect):
        x, y, right, bottom = rect
        return (right - x) * (bottom - y)

    boxes = scene["labels"]
    clipped = sum(x < -3 or y < -3 or r > scene["width"] + 3 or b > scene["height"] + 3
                  for x, y, r, b in boxes)
    overlap = 0
    for a, b in combinations(boxes, 2):
        w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
        h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
        overlap += w*h > 0.15 * min(area(a), area(b))
    return dict(labels=len(boxes), clipped=clipped, label_overlap=overlap)


def network(scene, tables, mapping=None):
    coords, cells, paths, detour = {}, defaultdict(list), [], []
    roles = mapping or dict(table="people", key="id", edges="ties", source="source", target="target")
    pairs = [(row[roles["source"]], row[roles["target"]]) for row in tables[roles["edges"]]]
    for mark in scene["marks"]:
        key, row = mark["key"].split(":")
        i = int(row)
        if key == roles["table"]:
            x, y, r, b = mark["bounds"]
            coords[tables[key][i][roles["key"]]] = (complex(x + r, y + b) / 2, min(r-x, b-y) / 2)
            continue
        samples = [complex(x, y) for x, y in mark["points"]]
        segments = [Section(i, frozenset(pairs[i]), p, q-p, abs(q-p), mark["width"])
                    for p, q in zip(samples, samples[1:]) if p != q]
        whole = fsum(s.length for s in segments)
        detour.append(whole / abs(samples[-1] - samples[0]))
        offset = 0
        for s in segments:
            half = offset + s.length / 2
            if min(half, whole - half) >= 8:
                mid = s.start + s.vector / 2
                cells[floor(mid.real / 8), floor(mid.imag / 8)].append(len(paths))
            offset += s.length
            paths.append(s)

    shared = set()
    for members in cells.values():
        for i, j in combinations(members, 2):
            p, q = paths[i], paths[j]
            if p.ends.isdisjoint(q.ends) and abs((p.vector / p.length / (q.vector / q.length)).real) >= cos(radians(15)):
                shared.update([i, j])
    eligible = fsum(paths[i].length for members in cells.values() for i in members)
    ambiguous = fsum(paths[i].length for i in shared)

    node_hits, label_hits = set(), set()
    overlaps = sum(abs(a - b) < r + s for (a, r), (b, s) in combinations(coords.values(), 2))
    for s in paths:
        mid = s.start + s.vector / 2
        for node, (point, radius) in coords.items():
            limit = radius + s.stroke / 2
            if node not in s.ends and abs(mid - point) <= limit + s.length / 2 and s.distance(point) < limit:
                node_hits.add((node, s.edge))
        for i, (x, y, r, b) in enumerate(scene["labels"]):
            if x < mid.real < r and y < mid.imag < b:
                label_hits.add((i, s.edge))
    fixed, weighted = ink(paths, scene["width"], scene["height"])
    return dict(edge_crossings=crossings(paths), node_edge_occlusion=len(node_hits),
                node_overlap=overlaps, label_edge_occlusion=len(label_hits),
                eligible_length=eligible, ambiguous_length=ambiguous, ambiguity=ambiguous/eligible,
                detour=fsum(detour)/len(detour), stress=stress(coords, pairs),
                ink_pixels=fixed, weighted_pixels=weighted)


def compare(view, result):
    for field, value in result.items():
        near(view.get(field), value, f"{field} readback, expected {value}")


def footprint(scene, doc, view):
    """Use a disjoint-set forest, with rectangles from a separate DOM capture."""
    from unicodedata import normalize

    spec = doc["network"]
    rows = doc["tables"][spec["table"]]
    links = doc["tables"][spec["edges"]]
    ids = [n[spec["key"]] for n in rows]
    parent = {k:k for k in ids}

    def root(k):
        while parent[k] != k:
            k = parent[k]
        return k

    for e in links:
        parent[root(e[spec["source"]])] = root(e[spec["target"]])
    sets = defaultdict(set)
    for i, key in enumerate(ids):
        sets[root(key)].add(i)
    largest = max(sets.values(), key=len)
    other = len([g for g in sets.values() if len(g) == 1])
    edges = sum(root(e[spec["source"]]) == root(ids[next(iter(largest))]) for e in links)
    marks = {int(m["key"].split(":")[1]):m for m in scene["marks"]
             if m["key"].startswith(spec["table"]+":")}
    check(len(marks) == len(rows), "complete vertex reading")
    plot_id, = {m["plot"] for m in marks.values()}
    check(plot_id >= 0, "SVG plot")
    x0, y0, x1, y1 = scene["plots"][plot_id]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(x1, scene["width"]), min(y1, scene["height"])
    xs, ys, rs, bs = zip(*(marks[i]["bounds"] for i in largest))
    box = [max(x0, min(xs)), max(y0, min(ys)), min(x1, max(rs)), min(y1, max(bs))]
    ratio = (box[2]-box[0])*(box[3]-box[1]) / ((x1-x0)*(y1-y0))
    contract = next(m for m in doc["design"]["marks"] if m["table"] == spec["table"])

    def clean(s):
        return " ".join(normalize("NFKC",s).split())

    field = contract.get("labelField", "name")
    candidates = {clean(n[field]) for n in rows}
    names = set()
    for t in scene["text"]:
        x, y, right, bottom = t["box"]
        if (t["plot"] == plot_id and not t["tick"] and t["font"] >= 11 and
                x >= x0-1 and y >= y0-1 and right <= x1+1 and bottom <= y1+1):
            name = clean(t["value"])
            if name in candidates:
                names.add(name)

    recorded = view["network"].get("component")
    if recorded:
        check(recorded["rule"] == 1 and recorded["components"] == len(sets)
              and recorded["isolates"] == other and recorded["nodes"] == len(largest)
              and recorded["edges"] == edges, "dominant set")
        for a, b in zip(recorded["bounds"]+recorded["plot"], box+[x0,y0,x1,y1], strict=True):
            near(a, b, "screen extent", 1e-5)
        near(recorded["share"], ratio, "component area", 1e-6)
        check(recorded["direct_names"] == (len(names) if "labelField" in contract else None),
              "direct name readback")
        check(scene["horizontal"] == view["layout"]["horizontal_scroll_px"], "horizontal overflow")
    return dict(component_share=ratio, component_size=len(largest), component_edges=edges,
                direct_names=sorted(names), horizontal_scroll_px=scene["horizontal"])


def verify(study, scratch, turns=(1, 2, 3)):
    base, receipt = {}, []
    for q in turns:
        doc = read(study / f"q{q}.json")
        names = [mark["table"] for mark in doc["design"]["marks"]]
        bindings = {f"{t}:{i}" for t in names for i in range(len(doc["tables"][t]))}
        for view in doc["checks"]["views"]:
            width, height = view["width"], view["height"]
            frame = read(scratch / f"{q}-{width}.json")
            check((frame["width"], frame["height"]) == (width, height), "viewport")
            check({m["key"] for m in frame["marks"]} == bindings, "all bindings in fresh DOM")
            check(len(frame["marks"]) == len(bindings) == view["visible"] == view["marks"], "visible marks")
            layout = labels(frame)
            compare(view["layout"], layout)
            record = dict(q=q, width=width, height=height, marks=len(bindings), **layout)
            if "horizontal_scroll_px" in view["layout"]:
                check(frame["horizontal"] == view["layout"]["horizontal_scroll_px"], "overflow")
            if q in (2, 3):
                values = network(frame, doc["tables"], doc.get("network"))
                if q == 2:
                    base[width] = values
                else:
                    values["ink_ratio"] = values["ink_pixels"] / base[width]["ink_pixels"]
                    values["weighted_ink_ratio"] = values["weighted_pixels"] / base[width]["weighted_pixels"]
                compare(view["network"], values)
                record.update(values)
                spec = doc.get("network")
                if spec and "text" in frame and ("name" in doc["tables"][spec["table"]][0] or any(
                        m.get("labelField") for m in doc["design"]["marks"])):
                    record.update(footprint(frame, doc, view))
            receipt.append(record)
    check(len(receipt) == 3*len(turns), "three views per question")
    print(len(receipt), "independent browser readings matched the stored measurements.")
    return receipt


def audit_layout(study, turns=(1, 2, 3)):
    env = {k: v for k, v in os.environ.items() if not re.search(
        r"auth|key|cookie|pass(word)?|token|endpoint|secret|provider|trace|debug", k, re.I)}
    with TemporaryDirectory(prefix="svg-readback-", dir=".local") as tmp:
        subprocess.run(["node", "tests/layout-capture.mjs", str(study), tmp, *map(str, turns)],
                       check=True, timeout=90, env=env)
        return verify(study, Path(tmp), turns)
