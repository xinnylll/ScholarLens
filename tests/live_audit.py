"""Independent checks for a recorded, metered, three-turn public corpus study.

This module reads source articles, operator declarations and rendered mark labels.
It never calls the model or the application data / measurement pipeline. The
only shared statistical dependency is the pinned Louvain implementation.
"""

import argparse
from collections import defaultdict
from hashlib import sha256
import gzip
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess

from tests.intent_audit import (
    DATA, check, fingerprint, near, partition_reference, read, shortest_path_reference,
    yearly_reference,
)

QUESTIONS = read(Path(__file__).with_name("intent-questions.json"))
SIZES = {(390, 844), (900, 560), (1440, 900)}


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                    "utf8", newline="\n")


def specs(doc):
    operations = {op["op"]: op for op in doc["operators"]}
    check(len(operations) == len(doc["operators"]), "duplicate measurement")
    return operations


def year_targets(doc):
    ops = specs(doc)
    series = ops["proportion.wilson"]["table"]
    score = next(o["order"] for o in ops.values() if "order" in o)
    rows = doc["tables"][series]
    # Apply a real subset before the follow-up, including the latest year.
    return [f"{series}:{i}" for i in sorted(range(len(rows)), key=lambda i: rows[i][score])[-3:]]


def match_ids(row, expected):
    if "paper_ids" in row:
        ids = row["paper_ids"]
        observed = json.loads(ids) if ids.startswith("[") else ids.split(",")
        check(sorted(observed) == sorted(expected), "contributing work IDs")


def verify_receipts(doc, meta, receipts, turn, *, version="v3", questions=QUESTIONS, outputs=None):
    calls = [r for r in receipts if r["run_id"] == doc["id"]]
    field = "prompt_version" if version == "v5" else "output_hash"
    trace = [e for e in doc["trace"] if field in e]
    check(doc["id"] == meta["run_id"] and meta["turn"] == turn and meta["mode"] == "live"
          and meta["status"] == "rendered" and not doc.get("mock"), "live run identity")
    check(doc["question"] == questions[turn-1] and meta["snapshot"] == sha(DATA), "source and question")
    check(1 <= meta["attempt"] and (meta["attempt"] <= 3 or meta.get("continuation")) and receipts,
          "run limits")
    check(all(r["ordinal"] <= 30 or r.get("continuation") for r in receipts), "additional request record")
    check(all(r.get("continuation", False) == meta.get("continuation", False) for r in calls), "scope record")
    check([r["ordinal"] for r in receipts] == list(range(1, len(receipts)+1)), "receipt sequence")
    check(len(trace) == len(calls) == meta["calls"] == doc["calls"] <= 9, "request counts")
    check({r["role"] for r in calls} == ({"Planner", "Analyst", "Visualization", "Reviewer"}
          if turn != 3 else {"Planner", "Visualization", "Reviewer"}), "role coverage")
    for r, e in zip(calls, trace, strict=True):
        check(r["turn"] == turn and r["attempt"] == meta["attempt"] and r["status"] == "returned"
              and r["http"] == 200 and r["role"] == e["node"] and e["run_id"] == doc["id"]
              and r["requested_model"] == e["model"] == meta["model"] == doc["model"]
              and r["prompt_version"] == e["prompt_version"] == meta["prompt_version"] == version
              and r["usage"]["total_tokens"] == e["tokens"], "role receipt")
        check(all(re.fullmatch(r"[a-f0-9]{64}", r[k])
                  for k in ("prompt_sha256", "body_sha256", "content_sha256")), "receipt digest")
    check(sum(e["tokens"] for e in trace) == doc["tokens"] == meta["tokens"] <= 46000, "token sum")
    check(doc["snapshot"] == meta["snapshot"], "article snapshot")
    check(doc["fingerprint"] == fingerprint(doc["tables"]), "table fingerprint")
    final_code = [r for r in calls if r["role"] == "Visualization"][-1]
    final_trace = [e for e in trace if e["node"] == "Visualization"][-1]
    if version == "v5":
        from tests.function_audit import verify_functions
        check(isinstance(outputs, list), "missing function outputs")
        verify_functions(doc, calls, outputs)
    else:
        check(sha256(doc["code"].encode()).hexdigest() == final_code["content_sha256"]
              and fingerprint(doc["code"]) == final_trace["output_hash"], "renderer content hashes")
    check(doc["trace"][-1]["node"] == "Reviewer" and doc["history"][-1]["action"] == "Ready for inspection",
          "terminal review")
    check([e for e in doc["trace"] if e["node"] == "Verifier"][-1]["checks"] == doc["checks"],
          "final diagnostics")
    decision = next(e for e in doc["trace"] if e["node"] == "Planner decision")
    check(decision["design"] == doc["design"] and decision["candidates"] == doc["candidates"]
          and decision["card"] == doc["card"], "recorded design")
    check(doc["design"]["selected"] in {o["name"] for o in doc["design"]["options"]}, "design option")
    if doc["card"]:
        check(doc["card"]["id"] in {c["id"] for c in doc["candidates"]}, "retrieval")


def verify_bindings(doc, display):
    views = doc["checks"]["views"]
    check(len(views) == 3 and {(v["width"], v["height"]) for v in views} == SIZES, "viewports")
    contracts = {m["table"]: m["tag"] for m in doc["design"]["marks"]}
    expected = {f"{k}:{i}": tag for k, tag in contracts.items() for i in range(len(doc["tables"][k]))}
    actual = {m["ref"]: m["tag"] for m in display["marks"]}
    check(len(actual) == len(display["marks"]) and actual == expected, "rendered table:index coverage")
    check(display["offline_keyboard"] and all(m["label"] for m in display["marks"]), "mark access")
    for v in views:
        check(v["select"] and v["keyboard_select"] and v["tooltip"], "browser interaction")
        check({b["table"] for b in v["bindings"]} == contracts.keys(), "checked bindings")
        for b in v["bindings"]:
            check(b["coverage"] == 1 and b["covered"] == b["total"] == len(doc["tables"][b["table"]]),
                  "per-viewport coverage")
    return len(actual)


def numbers(text):
    return [float(n) for n in re.findall(r"[-+]?\d+(?:\.\d+)?", text.replace("−", "-"))]


def annual_display(rows, diff, doc, display, name, output):
    """Reconstruct the recorded label grammar and invert both displayed axes."""
    marks = {m["ref"]: m for m in display["marks"]}
    spans = {m["ref"]: m for m in display["intervals"]}
    labels = display["labels"]
    check(display["text"] == [l["text"] for l in labels], "captured text")
    check(spans.keys() == marks.keys() and len(display["intervals"]) == len(marks), "interval coverage")
    rate_ticks = [l for l in labels if re.fullmatch(r"\d+%", l["text"])]
    delta_ticks = [l for l in labels if re.fullmatch(r"[−+-]?\d{1,2}", l["text"])]
    pct = lambda v: float(f"{100*v:.2f}")

    def scale(ticks):
        lower, upper = ticks[0], ticks[-1]
        a, b = [numbers(t["text"])[0] for t in (lower, upper)]
        check(a < b and lower["y"] > upper["y"], "axis direction")
        def y(value):
            return lower["y"] + (value-a)/(b-a)*(upper["y"]-lower["y"])
        for tick in ticks:
            check(abs(y(numbers(tick["text"])[0])-tick["y"]) < 1, "nonlinear tick")
        return y

    def encoding(key, y, row, field):
        mark, whisker = marks[key], spans[key]
        near(mark["x"], whisker["x"], "interval x", 1e-4)
        for value, column in ((mark["y"], field), (whisker["top"], "high95"), (whisker["bottom"], "low95")):
            # Glyph bounds and the center of the printed tick text can differ by one CSS pixel.
            check(abs(y(100*row[column])-value) < 1.5, "interval readback " + key + " " + column)

    y = scale(rate_ticks)
    for i, row in enumerate(rows):
        ref = f"{name}:{i}"
        encoding(ref, y, row, "rate")
        check(numbers(marks[ref]["label"]) == [row["year"], pct(row["rate"]), 95, pct(row["low95"]),
              pct(row["high95"]), row["all"], row["success"], row["total"], row["uncertain"]],
              "annual tooltip " + ref)
        for text in (str(row["year"]), f"{row['uncertain']} 篇"):
            check(any(e["text"] == text and abs(e["x"]-marks[ref]["x"]) < 2 for e in labels),
                  "year or unknown count " + ref)
    key = output + ":0"
    encoding(key, scale(delta_ticks), diff, "difference")
    last, first = diff["last"], diff["first"]
    d, lo, hi = (pct(diff[k]) for k in ("difference","low95","high95"))
    check(numbers(marks[key]["label"]) == [last, first, d, 95, lo, hi], "difference tooltip")
    check(any(numbers(t) == [last, first, d, lo, hi] for t in display["text"]), "printed contrast")
    check(numbers(doc["caption"]) == [last, first, abs(d), 95, lo, hi, 0] and
          ("低" if d < 0 else "高") in doc["caption"] and lo <= 0 <= hi and
          "证据不足" in doc["caption"] and any("区间含 0" in t for t in display["text"]),
          "direction, contrast or inference in v3 recording")


def annual_reference(works, doc, display):
    ops = specs(doc)
    rate = ops["proportion.wilson"]
    name = rate["table"]
    year = next(o["order"] for o in ops.values() if "order" in o)
    rows = doc["tables"][name]
    # The recorded estimand excludes papers with indeterminate status.
    # A pair of distinct known affiliations suffices even with an incomplete byline.
    all_years, _, _ = yearly_reference(works)
    known = [w for w in works if len({a[0] for p in w[6] for a in p[2]}) >= 2 or all(p[2] for p in w[6])]
    annual, diff, trend = yearly_reference(known)
    for item, full in zip(annual, all_years, strict=True):
        check(item["year"] == full["year"] and item["total"] == full["total"]-full["uncertain"],
              "classifiable denominator")
        item.update(all=full["total"], uncertain=full["uncertain"], paper_ids=full["paper_ids"])
    indexes = sorted(range(len(rows)), key=lambda i: rows[i][year])
    check(len(rows) == len(annual), "one row per year")
    for i, expected in zip(indexes, annual, strict=True):
        row = rows[i]
        for field, column in (("success", rate["success"]), ("total", rate["total"]), ("year", year),
                              ("all", "total_papers"), ("uncertain", "unknown_papers"),
                              ("rate", "rate"), ("low95", "low95"), ("high95", "high95")):
            near(row[column], expected[field], f"year {i} {field}")
        match_ids(row, expected["paper_ids"])
    parents = {name: [[i] for i in range(len(rows))]}
    summaries = {}
    for key, expected in (("proportion.newcombe", diff), ("proportion.cochran_armitage", trend)):
        if key not in ops:
            continue
        spec = ops[key]
        check(spec["order"] == year and all(spec[k] == rate[k] for k in ("total", "success", "table")),
              "inconsistent statistical inputs")
        target = spec["output"]
        parents[target] = [indexes if key.endswith("armitage") else [indexes[0], indexes[-1]]]
        result = doc["tables"][target]
        check(len(result) == 1 and result[0].keys() == expected.keys(), "summary schema")
        for col, value in expected.items():
            near(result[0][col], value, f"{key} {col}")
        summaries[key] = expected
    check("proportion.newcombe" in summaries, "missing inference for change")
    annual_display(annual, diff, doc, display, name, ops["proportion.newcombe"]["output"])
    check({m["table"]: [r["indexes"] for r in m["rows"]] for m in doc["lineage"]} == parents,
          "annual lineage")
    targets = year_targets(doc)
    expected_selection = {name: indexes[-3:]}
    check(display["selection"] == expected_selection and display["sequence"] ==
          [{name: indexes[-3:][:j+1]} for j in range(len(targets))], "three additive browser selections")
    return dict(annual=[{k:v for k,v in a.items() if k != "paper_ids"} for a in annual],
                summaries=summaries, selected_years=[rows[i][year] for i in indexes[-3:]])


def graph_reference(works, years, doc, display=None):
    ops = specs(doc)
    spec = ops["graph.louvain"]
    nodes = doc["tables"][spec["table"]]
    ties = doc["tables"][spec["edges"]]
    check("graph.betweenness" in ops and 1 < len(nodes) <= 250, "missing or oversized audit cohort")
    key = spec["key"]
    refs, names = defaultdict(set), {}
    for wid, _, year, *_, people, _ in works:
        seen = set()
        for aid, name, _ in people:
            if not aid or aid in seen:
                continue
            names[aid] = name or aid
            seen.add(aid)
            if year in years:
                refs[aid].add(wid)
    rank = sorted(refs, key=lambda k: (-len(refs[k]), k))
    keys = sorted(n[key] for n in nodes)
    check(len(nodes) == 50 and [n[key] for n in nodes] == rank[:50], "recorded top 50 and tie ordering")
    cutoff = len(refs[rank[len(nodes)-1]])
    tied = sum(len(refs[k]) == cutoff for k in rank[len(nodes):])
    check(keys == sorted(rank[:len(nodes)]), "author population by paper count and ID")
    edges = {(a,b): refs[a] & refs[b] for a,b in combinations(keys,2) if refs[a] & refs[b]}
    adjacent = {k: set() for k in keys}
    incident = {k: [] for k in keys}
    seen = set()
    for i, edge in enumerate(ties):
        pair = tuple(sorted((edge[spec["source"]], edge[spec["target"]])))
        check(pair in edges and pair not in seen, "unknown or duplicate tie")
        seen.add(pair)
        if "weight" in spec:
            near(edge[spec["weight"]], len(edges[pair]), "coauthor strength")
        match_ids(edge, edges[pair])
        a, b = pair
        check(edge["pair_id"] == a+":"+b and edge["source_name"] == names[a]
              and edge["target_name"] == names[b], "coauthor identity")
        adjacent[a].add(b)
        adjacent[b].add(a)
        incident[a].append(i)
        incident[b].append(i)
    check(seen == edges.keys(), "missing induced edges")
    comp, scores = shortest_path_reference(keys, adjacent)
    weighted = edges if "weight" in spec else {pair: [1] for pair in edges}
    groups, modularity = partition_reference(keys, weighted)
    measurement = next(m for m in doc["measurements"] if m["op"] == "graph.louvain")
    check(measurement["seed"] == 42, "partition seed")
    near(measurement["modularity"], modularity, "partition quality")
    for i, n in enumerate(nodes):
        k = n[key]
        check(n["name"] == names[k] and n["paper_count"] == len(refs[k]), "author name or frequency")
        check(n["productivity_rank"] == i+1 and n["publication_rank"] ==
              1+sum(len(articles)>len(refs[k]) for articles in refs.values()), "rank and tie handling")
        check(n["cutoff_paper_count"] == cutoff and n["cutoff_tied_excluded"] == tied, "boundary ties")
        check(n["community"] == groups[k], "community membership")
        near(n["betweenness"], scores[k], "shortest path fractions")
        if "component" in n:
            check(n["component"] == comp[k], "component membership")
        match_ids(n, refs[k])
        for line in doc["lineage"]:
            check(line["rows"][i] == {"indexes":[i], "id":k, "incident":incident[k]},
                  "graph row lineage")
    outside = {k: [v for v in adjacent[k] if groups[v] != groups[k]] for k in keys}
    other = {k: len({groups[v] for v in outside[k]}) for k in keys}
    bridges = sorted((k for k in keys if outside[k]), key=lambda k: (-other[k], -scores[k], k))
    leaders = bridges[:5]
    summary = dict(selected_years=years, authors=len(nodes), pairs=len(edges),
                   communities=len(set(groups.values())), components=len(set(comp.values())),
                   cutoff=cutoff, tied_excluded=tied, direct_bridges=len(bridges),
                   seed=42, modularity=modularity, cross_group_pairs=sum(groups[a]!=groups[b] for a,b in edges),
                   leaders=[dict(name=names[k], id=k, betweenness=scores[k], community=groups[k],
                                 other_groups=other[k], outside_collaborators=len(outside[k])) for k in leaders])
    if display and doc["queries"]:
        by_id = {m["ref"]:m for m in display["marks"]}
        labels, colors = {}, {}
        minimum = min(float(by_id[f"{spec['table']}:{i}"]["r"][:-2]) for i in range(len(nodes)))
        for i, n in enumerate(nodes):
            k = n[key]
            mark = by_id[f"{spec['table']}:{i}"]
            label = (f"{names[k]} · 社群 {groups[k]} · 发文 {len(refs[k])} 篇 · 跨群合作者 {len(outside[k])} 人"
                     f" · 连接其他社群 {other[k]} 个 · 介数 {scores[k]*100:.2f}%")
            if not adjacent[k]:
                label += " · 在入选作者中无合著邻居"
            labels[k] = label
            check(mark["label"] == label, "author tooltip " + k)
            check(colors.setdefault(groups[k], mark["fill"]) == mark["fill"], "group color")
            near(float(mark["r"][:-2])/minimum, 1+2*(scores[k]/max(scores.values()))**0.5,
                 "relative node radius", 1e-5)
        check(len(set(colors.values())) == len(set(groups.values())), "merged community colors")
        maximum = max(map(len, edges.values()))
        for i, edge in enumerate(ties):
            a, b = edge[spec["source"]], edge[spec["target"]]
            mark = by_id[f"{spec['edges']}:{i}"]
            count = len(edges[a,b])
            line, papers = mark["label"].split("\n对应论文：")
            check(line == f"{names[a]} × {names[b]} · 合著 {count} 篇", "coauthor tooltip")
            if papers != "See the embedded data":
                check(sorted(papers.split(",")) == sorted(edges[a,b]), "visible coauthor publications")
            near(float(mark["strokeWidth"][:-2]), 1.5+4.5*count/maximum, "edge width", 1e-5)
        listing = [f"{i}. {labels[k]}" for i, k in enumerate(bridges, 1)]
        check(display["controls"][4:] == listing, "bridge ranking")
        lines = display["visibleText"].splitlines()
        check(lines[0] == f"入选门槛 {cutoff} 篇 · 同篇数未入选 {tied} 人", "cutoff annotation")
        check(lines[5:] == [str(g) for g in sorted(set(groups.values()))]
              + [f"直接桥梁排行 · {len(bridges)} 人", *listing], "legend or bridge list")
        match = re.fullmatch(r"(.+)（社群 (\d+)）与 (.+)（社群 (\d+)）至少合著过 (\d+) 篇论文，因此两人都是这 (\d+) 位作者网络中的直接桥梁候选。", doc["caption"])
        check(match is not None, "reviewer claim format")
        first, c1, last, c2, lower, population = match.groups()
        a, b = (next(k for k in keys if names[k] == name) for name in (first, last))
        actual = len(edges[tuple(sorted((a,b)))])
        check(groups[a] == int(c1) and groups[b] == int(c2) and a in outside[b]
              and 0 < int(lower) <= actual and int(population) == len(keys), "caption lower bound")
        summary["caption_pair"] = dict(first=first, second=last, shared_papers=actual)
    if display and not doc["queries"]:
        tree = doc["hierarchy"]
        check(tree["operator"] == spec["op"] and tree["field"] == "community" and
              tree["table"] == spec["table"], "computed hierarchy")
        actual = [(group["key"], item["key"], item["index"])
                  for group in tree["children"] for item in group["children"]]
        check(sorted(actual) == sorted((groups[n[key]], n[key], i) for i,n in enumerate(nodes)),
              "group and original index for each leaf")
        check(display["text"] == list(map(str, sorted(set(groups.values())))), "community labels")
        check(display["controls"] == ["直连对照"], "direct-path comparison control")
        by_id = {m["ref"]:m for m in display["marks"]}
        colors = {}
        for i, n in enumerate(nodes):
            k = n[key]
            mark = by_id[f"{spec['table']}:{i}"]
            check(mark["label"] == f"{names[k]} · 社群 {groups[k]} · 发文 {len(refs[k])} 篇",
                  "revision author tooltip")
            check(colors.setdefault(groups[k], mark["fill"]) == mark["fill"], "revision color")
        check(len(set(colors.values())) == len(set(groups.values())), "revision distinct groups")
        maximum = max(map(len, edges.values()))
        for i, edge in enumerate(ties):
            a, b = edge[spec["source"]], edge[spec["target"]]
            mark = by_id[f"{spec['edges']}:{i}"]
            count = len(edges[a,b])
            check(mark["label"] == (f"{names[a]}（社群 {groups[a]}） × {names[b]}（社群 {groups[b]}）"
                  f" · 合著 {count} 篇"), "revision tie tooltip")
            near(float(mark["strokeWidth"][:-2]), 1+4.2*count/maximum, "revision stroke width", 1e-5)
    return summary


def audit_turn(home, turn, attempt, *, capture=False, accept=False, public=False):
    folder = home / f"q{turn}-attempt-{attempt}"
    if public:
        check(not capture and not accept, "read-only public audit")
        meta = next(a for a in read(home / "attempts.json") if a["turn"] == turn and a["attempt"] == attempt)
        result = home / f"q{turn}.json"
        display_file = home / f"q{turn}.display.json"
        receipts = read(home / "receipts.json")
    else:
        meta = read(folder / "attempt.json")
        result = folder / "result.json"
        display_file = folder / "display.json"
        receipts = [read(p) for p in sorted((home / "receipts").glob("*.json"), key=lambda p: int(p.stem))]
    doc = read(result)
    verify_receipts(doc, meta, receipts, turn)
    targets = year_targets(doc) if turn == 1 else []
    if capture:
        save(folder / "targets.json", targets)
        subprocess.run(["node", "scripts/live-capture.mjs", str(folder)], check=True)
    display = read(display_file)
    marks = verify_bindings(doc, display)
    works = json.loads(gzip.decompress(DATA.read_bytes()))
    if turn == 1:
        check(not doc["parent"] and not doc["selection"], "root")
        summary = annual_reference(works, doc, display)
    else:
        previous = home / f"q{turn-1}.json"
        parent = read(previous)
        proof = read(home / f"q{turn-1}.audit.json")
        check(proof["passed"] and proof["study_sha256"] == sha(previous) and doc["parent"] == parent["id"],
              "changed parent chain")
        check(doc["selection"] == proof["selection"], "wrong selected records")
        if turn == 2:
            check(any("picked_" in sql.lower() for sql in doc["queries"].values()), "selection SQL")
        else:
            check(not doc["queries"] and doc["fingerprint"] == parent["fingerprint"]
                  and doc["tables"] == parent["tables"] and doc["lineage"] == parent["lineage"]
                  and doc["operators"] == parent["operators"], "reuse without another query or data change")
            check(not doc["hierarchy"] or doc["hierarchy"]["parent"] == parent["id"], "grouping lineage")
        summary = graph_reference(works, proof["summary"]["selected_years"], doc, display)
    report = dict(passed=True, turn=turn, attempt=attempt, study_sha256=sha(result), snapshot=sha(DATA),
                  display_sha256=sha(display_file), selection=display["selection"], marks=marks,
                  viewports=len(doc["checks"]["views"]), summary=summary)
    if accept:
        accepted = home / f"q{turn}.json"
        with accepted.open("xb") as f:
            f.write(result.read_bytes())
        save(home / f"q{turn}.audit.json", report)
    return report


def verify_ledger(home):
    home = Path(home)
    manifest = read(home / "manifest.json")
    files = manifest["files"]
    check({p.name for p in home.iterdir()} == set(files) | {"manifest.json"}, "unexpected release file")
    for name, expected in files.items():
        f = home / name
        check(f.is_file() and not f.is_symlink() and expected == sha(f), "changed release file " + name)
    receipts = read(home / "receipts.json")
    attempts = read(home / "attempts.json")
    check(manifest["mode"] == "recorded live" and manifest["snapshot"] == sha(DATA), "archive scope")
    check(len(receipts) == manifest["requests"] and receipts, "reservation count")
    check(manifest["responses"] == sum(r.get("http") == 200 for r in receipts), "successful responses")
    for r in receipts:
        if r.get("http") != 200:
            continue
        usage = r["usage"]
        check(usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"], "token split")
        check(r["requested_model"] == r["returned_model"], "gateway model label")
    check(sum(r.get("usage",{}).get("total_tokens",0) for r in receipts) == manifest["reported_tokens"],
          "usage total")
    check(sum("total_tokens" not in r.get("usage", {}) for r in receipts) == manifest["unknown_usage"],
          "unreported usage")
    check({(r["run_id"],r["turn"],r["attempt"]) for r in receipts} ==
          {(a["run_id"],a["turn"],a["attempt"]) for a in attempts}, "attempt inventory")
    for a in attempts:
        runs = [r for r in receipts if r["run_id"] == a["run_id"]]
        check(0 < len(runs) == a["calls"] <= 9 and 1 <= a["attempt"]
              and (a["attempt"] <= 3 or a.get("continuation")), "attempt scope")
        check(all(r.get("continuation", False) == a.get("continuation", False) for r in runs),
              "authorization context")
        check(a["tokens"] == sum(r.get("usage", {}).get("total_tokens", 0) for r in runs), "attempt tokens")
    return manifest, receipts, attempts


def public_audit(home):
    home = Path(home)
    manifest, receipts, _ = verify_ledger(home)
    check(manifest["turns"] == list(range(1, len(manifest["turns"])+1)) and
          1 <= len(manifest["turns"]) <= 3, "nonconsecutive turns")
    for turn in manifest["turns"]:
        report = read(home / f"q{turn}.audit.json")
        verified = audit_turn(home, turn, report["attempt"], public=True)
        check(verified == report, "changed report")
        print(f"Q{turn} · {verified['marks']} traceable marks · {verified['viewports']} verified viewports")
    print("Live archive checked.", len(receipts), "provider requests.", manifest["reported_tokens"],
          "reported tokens.", manifest["unknown_usage"], "requests without usage.")
    return manifest



def rendered_geometry(home):
    """Use the exact embedded programs, never eval code from a study JSON file."""
    from html import unescape
    from tempfile import TemporaryDirectory
    from tests.layout_reference import audit_layout

    with TemporaryDirectory(dir=".local") as root:
        folder = Path(root)
        turns = read(home / "manifest.json")["turns"]
        check(turns in ([1,2,3], [1,2,3,4]), "complete figure inventory")
        for i in turns:
            doc = home / f"q{i}.json"
            (folder / doc.name).write_bytes(doc.read_bytes())
            page = (home / f"q{i}.embed.html").read_text("utf8")
            payload = re.findall(r'srcdoc="([^"]*)"></iframe>', page)
            check(len(payload)==1, "sandboxed figure source")
            html = unescape(payload[0])
            check(read(doc)["code"] in html, "recorded program missing in embedded view")
            (folder / f"q{i}.frame").write_text(html, "utf8", newline="\n")
        return audit_layout(folder, turns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--turn", type=int, choices=(1,2,3), required=True)
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--accept", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"live-[a-z0-9-]{4,40}", args.study):
        parser.error("Invalid study label")
    report = audit_turn(Path(".local/intent") / args.study, args.turn, args.attempt,
                        capture=args.capture, accept=args.accept)
    print(f"Q{args.turn} verified. {report['marks']} marks across {report['viewports']} viewports.")
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
