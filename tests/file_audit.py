"""Recalculate the downloaded study records from the chosen file bytes.

Intentionally independent of engine files, planning, reader, analysis and captions.
The graph reference enumerates the full shortest-path set on the 34-member fixture.
Community comparison reuses NetworkX, constructing the original labeled graph anew.
"""

from collections import Counter, defaultdict, deque
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import median, mean

import networkx as nx
from openpyxl import load_workbook
import xlrd

BASE = Path(__file__).resolve().parents[1] / ".local/file-review"
CASES = {"penguins", "species", "climate", "club", "rates", "durations", "margins", "orders", "legacy", "decline"}


def close(value, expected):
    assert isclose(value, expected, rel_tol=1e-11, abs_tol=1e-12), (value, expected)


def csv_rows(p, delimiter=","):
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def excel_rows(path, sheet):
    book = load_workbook(path, data_only=True)
    try:
        return list(book[sheet].values)[1:]
    finally:
        book.close()


def groups_by(items):
    groups = defaultdict(list)
    for i, key in items:
        groups[key].append(i)
    return groups


def all_paths(adjacency, start):
    distance, previous = {start:0}, defaultdict(list)
    todo = deque([start])
    while todo:
        here = todo.popleft()
        for there in adjacency[here]:
            if there not in distance:
                distance[there] = distance[here] + 1
                todo.append(there)
            if distance[there] == distance[here] + 1:
                previous[there].append(here)

    def paths(end):
        if end == start:
            yield [start]
        else:
            for node in previous[end]:
                for path in paths(node):
                    yield path + [end]
    return paths


def graph_answer(inp, doc):
    raw = json.loads(inp.read_text("utf8"))["edges"]
    expected_edges = {(r["source"],r["target"]): r["weight"] for r in raw}
    original = nx.karate_club_graph()
    assert expected_edges == {(f"P{i:02}", f"P{j:02}"): d["weight"] for i,j,d in original.edges(data=True)}
    nodes = doc["tables"]["entities"]
    links = doc["tables"]["links"]
    members = doc["file"]["members"]
    adjacency = defaultdict(set)
    incident = defaultdict(list)
    for i, r in enumerate(raw):
        a, b = r["source"], r["target"]
        adjacency[a].add(b)
        adjacency[b].add(a)
        incident[a].append(i)
        incident[b].append(i)
    for row, addresses in zip(links, members["links"], strict=True):
        assert len(addresses) == 1 and row["n"] == 1
        assert row == {**raw[addresses[0]], "n":1}
    assert sorted(i for ref in members["links"] for i in ref) == list(range(len(raw)))
    credit = Counter()
    for start in sorted(adjacency):
        paths = all_paths(adjacency, start)
        for end in sorted(adjacency):
            if start >= end:
                continue
            routes = list(paths(end))
            assert routes
            for path in routes:
                for through in path[1:-1]:
                    credit[through] += 1/len(routes)
    normalizer = (len(adjacency)-1)*(len(adjacency)-2)/2
    algorithm = next(r for r in doc["measurements"] if r["op"] == "graph.louvain")
    assert algorithm["seed"] == 42
    # Recreate the pinned partition with no engine imports or app graph conversion.
    reference = nx.community.louvain_communities(original, weight="weight", seed=42)
    observed = defaultdict(set)
    for node, refs in zip(nodes, members["entities"], strict=True):
        pid = node["id"]
        assert refs == incident[pid]
        assert node["degree"] == len(adjacency[pid]) and node["component"] == 1
        close(node["betweenness"], credit[pid]/normalizer)
        close(node["display_betweenness"], round(credit[pid]/normalizer, 4))
        observed[node["community"]].add(int(pid[1:]))
    assert {frozenset(s) for s in observed.values()} == {frozenset(s) for s in reference}
    facts = doc["file"]["facts"]
    assert len(nodes) == facts["nodes"] == len(adjacency)
    assert len(links) == facts["links"] == len(raw)
    assert facts["components"] == 1 and facts["groups"] == len(reference)
    leader, score = credit.most_common(1)[0]
    close(facts["peak"], score/normalizer)
    assert all(v in doc["caption"] for v in (leader, f"{score/normalizer:.4f}", f"{len(reference)} Louvain",
                                           f"{len(nodes)} endpoints", f"{len(links)} distinct links"))
    return len(raw), set(range(len(raw)))


def check(key, doc):
    file, cap = doc["file"], doc["caption"]
    info = file["facts"]
    path = BASE / "inputs" / file["name"]
    raw = path.read_bytes()
    assert file["digest"] == doc["snapshot"] == sha256(raw).hexdigest()
    assert not doc["calls"] and not doc["tokens"] and doc["model"] == "Local calculations"
    assert len(doc["checks"]["views"]) == 3 and doc["fingerprint"] and doc["trace"][-1]["cost"] == 0
    assert all(v["keyboard_select"] and v["select"] and v["tooltip"] and
               all(b["coverage"] == 1 for b in v["bindings"]) and
               all(e["ok"] for e in v["encodings"]) for v in doc["checks"]["views"])
    assert len(doc["file"]["fields"]) > 0
    assert doc["checks"]["marks"] == sum(len(t) for t in doc["tables"].values())
    assert doc["trace"][-1]["facts"] == info
    assert doc["history"][-1]["detail"] == cap
    return check_numbers(key, doc, path)


def check_numbers(key, doc, path):
    """Recompute numerical claims independently of host-specific render checks."""
    file, cap = doc["file"], doc["caption"]
    info = file["facts"]
    raw = path.read_bytes()
    assert file["digest"] == doc["snapshot"] == sha256(raw).hexdigest()
    out = doc["tables"].get("observations", [])
    refs = file["members"].get("observations", [])
    groups = list(zip(out, refs, strict=True))
    if key == "penguins":
        rows = csv_rows(path)
        pairs = {i: (float(r["bill_length_mm"]), float(r["bill_depth_mm"])) for i,r in enumerate(rows)
                 if r["bill_length_mm"] != "NA" and r["bill_depth_mm"] != "NA"}
        used = set(pairs)
        by_pair = groups_by(pairs.items())
        assert len(out) == len(by_pair)
        for r, ids in groups:
            assert ids == by_pair[r["first"],r["second"]] and len(ids) == r["n"]
            assert {rows[i]["species"] for i in ids} == {r["group"]}
        xs, ys = zip(*pairs.values())
        ax, ay = mean(xs), mean(ys)
        corr = sum((x-ax)*(y-ay) for x,y in pairs.values()) / sqrt(
            sum((x-ax)**2 for x in xs) * sum((y-ay)**2 for y in ys))
        close(info["pearson"], corr)
        assert info["pairs"] == len(xs) and f"{corr:.4f}" in cap and f"{len(xs)} complete pairs" in cap
    elif key in ("species", "margins"):
        if key == "species":
            rows = csv_rows(path)
            labels = [r["species"] for r in rows]
            values = [None if r["body_mass_g"] == "NA" else int(r["body_mass_g"]) for r in rows]
            stat = median
        else:
            rows = json.loads(raw)
            labels = [r["market"] for r in rows]
            values = [r["finance"]["margin"] for r in rows]
            stat = mean
        used = {i for i, v in enumerate(values) if v is not None}
        expected = groups_by((i, labels[i]) for i in sorted(used))
        assert len(out) == info["groups"] == len(expected)
        for r, ids in groups:
            assert ids == expected[r["label"]]
            close(r["value"], stat([values[i] for i in ids]))
        peak = max(expected, key=lambda k:stat([values[i] for i in expected[k]]))
        score = stat([values[i] for i in expected[peak]])
        close(score, info["peakShown"])
        assert peak in cap and f"{score:,}" in cap and f"{len(expected[peak])} source rows" in cap
    elif key in ("climate", "legacy", "decline"):
        if key == "climate":
            rows = excel_rows(path, "Annual means")
            original = csv_rows(Path(__file__).parent/"fixtures/files/co2-annmean-mlo.csv")
            assert rows == [(int(r["Year"]), float(r["Mean"]), float(r["Uncertainty"])) for r in original]
            pairs = [(str(r[0]), r[1]) for r in rows]
        elif key == "legacy":
            book = xlrd.open_workbook(str(path))
            sheet = book.sheet_by_name("Readings")
            rows = [sheet.row_values(i) for i in range(1, sheet.nrows)]
            pairs = [(xlrd.xldate_as_datetime(r[0], book.datemode).date().isoformat(), r[2]) for r in rows]
            book.release_resources()
        else:
            rows = csv_rows(path)
            pairs = [(r["Year"], int(r["Output"])) for r in rows]
        used = set(range(len(rows)))
        assert len(out) == info["periods"] == len(rows)
        for (r, ids),(i,(s,v)) in zip(groups, sorted(enumerate(pairs), key=lambda x:x[1]), strict=True):
            assert ids == [i] and r["date"] == s and r["value"] == v and r["n"] == 1
            stamp = datetime.strptime(s, "%Y" if len(s)==4 else "%Y-%m-%d").replace(tzinfo=timezone.utc)
            assert r["instant"] == stamp.timestamp()*1000
        (t0,v0), (t1,v1) = min(pairs), max(pairs)
        assert info["first"] == v0 and info["last"] == v1
        close(info["change"], v1-v0)
        sign = "increased" if v1 > v0 else "decreased" if v1 < v0 else "no net change"
        assert all(v in cap for v in (t0,t1,sign, f"{v0:g}",f"{v1:g}",f"{abs(v1-v0):g}"))
    elif key == "rates":
        rows = excel_rows(path, "渠道统计")
        used = set(range(len(rows)))
        expected = groups_by((i, a[0]) for i, a in enumerate(rows))
        assert len(out) == len(expected)
        for r, ids in groups:
            assert ids == expected[r["label"]]
            x = sum(rows[i][1] for i in ids)
            n = sum(rows[i][2] for i in ids)
            assert x == r["successes"] and n == r["trials"]
            p, z = x/n, 1.959963984540054
            center = (p+z*z/(2*n))/(1+z*z/n)
            half = z*sqrt(p*(1-p)/n + z*z/(4*n*n))/(1+z*z/n)
            close(r["rate"], p)
            close(r["low95"], center-half)
            close(r["high95"], center+half)
        lead = max(out, key=lambda r:r["rate"])
        close(lead["rate"], info["peak"])
        assert all(v in cap for v in (lead["label"], f"{lead['rate']*100:g}%",
                   f"{lead['successes']} of {lead['trials']}", f"{lead['low95']*100:.4f}%", f"{lead['high95']*100:.4f}%"))
    elif key == "orders":
        rows = csv_rows(path, "\t")
        used = set(range(len(rows)))
        expected = groups_by((i,(r["District"],r["Service"])) for i,r in enumerate(rows))
        assert len(out) == len(expected) == info["nonempty"]
        for r, ids in groups:
            assert ids == expected[r["column"],r["row"]] and r["value"] == len(ids)
        peak = max(map(len, expected.values()))
        assert info["peak"] == peak and f"count is {peak}" in cap and f"across {len(rows)} records" in cap
    elif key == "durations":
        rows = csv_rows(path)
        used = set(range(len(rows)))
        values = [float(r["Transit hours"]) for r in rows]
        assert len(rows) == 12000 and info["bins"] == 15
        for k, (r, ids) in enumerate(groups):
            expected = [i for i,v in enumerate(values) if r["lower"] <= v and
                        (v < r["upper"] or k==len(groups)-1 and v == r["upper"])]
            assert ids == expected and r["value"] == len(ids)
            close(r["midpoint"], (r["lower"]+r["upper"])/2)
        assert info["median"] == median(values) and info["min"] == min(values) and info["max"] == max(values)
        close(info["mean"], mean(values))
        assert all(v in cap for v in (f"{median(values):g}", f"{len(rows):,}", f"{min(values):g}", f"{max(values):g}"))
    elif key == "club":
        total, used = graph_answer(path, doc)
        rows = range(total)
    else:
        raise AssertionError("Unknown test input")
    if key != "club":
        assert all(r["n"] == len(ids) for r, ids in groups)
        assert sorted(i for ids in refs for i in ids) == sorted(used)
    total = len(rows)
    assert file["count"] == info["scope"] == total
    assert info["used"] == len(used) and info["excluded"] == total-len(used)
    first = 1 if path.suffix == ".json" else 2
    assert file["positions"] == list(range(first, first+total))
    assert file["indices"] == list(range(total))
    return len(used)


def audit():
    cases = json.loads((BASE / "review.json").read_text("utf8"))
    assert {c["key"] for c in cases} == CASES and len(cases) == len(CASES)
    report = []
    for c in cases:
        key = c["key"]
        raw = (BASE / "records" / (key+".json")).read_bytes()
        doc = json.loads(raw)
        assert c["caption"] == doc["caption"] and c["facts"] == doc["file"]["facts"]
        used = check(key, doc)
        html = (BASE / "figures" / (key+".html")).read_bytes()
        assert (BASE / "screens" / (key+".png")).stat().st_size > 10000
        # A broken membership and a stale caption must fail even if the rest of the study is intact.
        for changed in ("membership","caption"):
            bad = json.loads(raw)
            if changed == "membership":
                next(iter(bad["file"]["members"].values()))[0][0] = len(doc["file"]["positions"])+1
            else:
                bad["caption"] = bad["history"][-1]["detail"] = "A fixed answer."
            try:
                check(key, bad)
            except (AssertionError, IndexError):
                pass
            else:
                raise AssertionError(f"Undetected {changed} change for {key}")
        views = doc["checks"]["views"]
        report.append(dict(key=key, input=c["input"], digest=doc["snapshot"], html=sha256(html).hexdigest(),
                           record=sha256(raw).hexdigest(), marks=doc["checks"]["marks"], rows=used,
                           warnings=sorted({w for v in views for w in v["issues"]})))
        print(key, used, "source records pass. Deliberately wrong caption and provenance rejected.")
    (BASE / "audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", "utf8")
    print("Verified", len(report), "downloads and", len(report)*2, "independent negative cases.")


if __name__ == "__main__":
    audit()
