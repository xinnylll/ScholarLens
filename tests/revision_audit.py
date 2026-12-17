"""Independent numerical checks for a separately metered follow-up and holdout.

Do not import the host query planner, renderer, measures or model adapter.
Source IDs, measures and mark labels are checked against the public snapshot.
"""

from collections import defaultdict
from contextlib import redirect_stdout
from hashlib import sha256
import gzip
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess

from tests.intent_audit import DATA, check, fingerprint, near, partition_reference, read, shortest_path_reference
from tests.live_audit import (
    QUESTIONS, match_ids, public_audit as original_audit, save, sha, specs,
    verify_bindings, verify_receipts,
)

QUESTIONS_V4 = QUESTIONS + read(Path(__file__).with_name("intent-extra.json"))
ROLES = ("planner", "analyst", "visualization", "reviewer")


def hash_text(text):
    return sha256(text.encode()).hexdigest()


def check_revision(doc, meta, receipts, turn):
    verify_receipts(doc, meta, receipts, turn, version="v4", questions=QUESTIONS_V4)
    check(meta["model"] == "gpt-6.2-sol" and meta["question_sha256"] == hash_text(doc["question"]),
          "model or question mismatch")
    check(meta["parent"] == doc["parent"] == doc["vis_ir"]["parent"], "parent identifier")
    check(re.fullmatch("[0-9a-f]{40}", meta["revision"]), "engine revision")
    check(len(meta["prompts"]) == len(ROLES), "prompt inventory")
    for entry in doc["trace"]:
        if "prompt_hash" not in entry:
            continue
        role = entry["node"].lower()
        path = Path("engine/prompts") / f"{role}.v4.md"
        check(role in ROLES and meta["prompts"][path.name] == sha(path)
              and fingerprint(path.read_text("utf8")) == entry["prompt_hash"], "prompt version")
    check(all(r.get("returned_model") == r["requested_model"] for r in receipts if r.get("http") == 200),
          "model response identifier")


def check_parent(home, doc, turn):
    if turn == 4:
        check(doc["parent"] is None and not doc["selection"] and doc["queries"]
              and not re.search(r"\b(?:prev|picked)_", " ".join(doc["queries"].values()), re.I),
              "standalone question")
        return
    previous = home / f"q{turn-1}.json"
    parent = read(previous)
    proof = read(home / f"q{turn-1}.audit.json")
    check(proof["passed"] and proof["study_sha256"] == sha(previous) and doc["parent"] == parent["id"]
          and doc["selection"] == proof["selection"], "parent selection or fingerprint")
    if turn == 2:
        check(any("picked_" in sql.lower() for sql in doc["queries"].values()), "selection SQL")
    if turn == 3:
        check(not doc["queries"] and not doc["selection"] and all(
            doc[k] == parent[k] for k in ("tables", "fingerprint", "lineage", "operators", "measurements")
        ), "revision must retain ordered tables, measures and provenance without SQL")
        check(not doc["hierarchy"] or doc["hierarchy"]["parent"] == parent["id"], "hierarchy source")
        check(any(e["node"] == "Reuse" and e["parent"] == parent["id"] and
                  e["fingerprint"] == parent["fingerprint"] for e in doc["trace"]), "reuse trace")


def audit_turn(home, turn, number, *, capture=False, accept=False, public=False):
    check(turn in (2, 3, 4) and number >= 1, "new run scope")
    folder = home / f"q{turn}-attempt-{number}"
    if public:
        check(not capture and not accept, "read-only release")
        meta = next(a for a in read(home / "attempts.json") if a["turn"] == turn and a["attempt"] == number)
        result = home / f"q{turn}.json"
        display_file = home / f"q{turn}.display.json"
        receipts = read(home / "receipts.json")
    else:
        meta = read(folder / "attempt.json")
        result = folder / "result.json"
        display_file = folder / "display.json"
        receipts = [read(p) for p in sorted((home / "receipts").glob("*.json"), key=lambda p: int(p.stem))]
    doc = read(result)
    check_revision(doc, meta, receipts, turn)
    check_parent(home, doc, turn)
    if capture:
        save(folder / "targets.json", [])
        subprocess.run(["node", "scripts/live-capture.mjs", str(folder)], check=True)
    display = read(display_file)
    marks = verify_bindings(doc, display)
    works = json.loads(gzip.decompress(DATA.read_bytes()))
    if turn == 4:
        summary = concentration(works, doc, display)
    else:
        years = read(home / "q1.audit.json")["summary"]["selected_years"]
        summary = collaboration(works, years, doc, display)
    report = dict(passed=True, turn=turn, attempt=number, study_sha256=sha(result), snapshot=sha(DATA),
                  display_sha256=sha(display_file), selection=display["selection"], marks=marks,
                  viewports=len(doc["checks"]["views"]), summary=summary)
    if accept:
        accepted = home / f"q{turn}.json"
        with accepted.open("xb") as f:
            f.write(result.read_bytes())
        save(home / f"q{turn}.audit.json", report)
    return report


def collaboration(works, years, doc, display):
    ops = specs(doc)
    spec = ops["graph.louvain"]
    score = ops["graph.betweenness"]
    check(all(score[k] == spec[k] for k in ("table", "key", "edges", "source", "target")),
          "inconsistent population")
    nodes = doc["tables"][spec["table"]]
    ties = doc["tables"][spec["edges"]]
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
    ranking = sorted(refs, key=lambda k: (-len(refs[k]), k))
    keys = sorted(n[key] for n in nodes)
    check(len(nodes) == 50 and [n[key] for n in nodes] == ranking[:50], "author cohort and ties")
    check({m["op"] for m in doc["measurements"]} == set(ops) ==
          {"graph.louvain", "graph.components", "graph.betweenness"}, "measured operators")
    check({m["op"] for m in doc["lineage"]} == set(ops), "measurement provenance")
    counts = {k:len(refs[k]) for k in keys}
    cutoff = min(counts.values())
    tied = sum(len(refs[k]) == cutoff for k in ranking[len(nodes):])
    edges = {(a,b): refs[a] & refs[b] for a,b in combinations(keys,2) if refs[a] & refs[b]}
    adjacent = {k:set() for k in keys}
    incident = {k:[] for k in keys}
    seen = set()
    for i, e in enumerate(ties):
        a, b = e[spec["source"]], e[spec["target"]]
        pair = tuple(sorted((a,b)))
        check(pair in edges and pair not in seen, "unknown or duplicate pair")
        seen.add(pair)
        near(e[spec["weight"]], len(edges[pair]), "number of shared papers")
        check(a < b and e["pair_id"] == a + ":" + b and
              (e["source_name"], e["target_name"]) == (names[a], names[b]) and e.get("paper_ids"),
              "relationship identity")
        match_ids(e, edges[pair])
        for u,v in ((a,b), (b,a)):
            adjacent[u].add(v)
            incident[u].append(i)
    check(seen == edges.keys(), "missing induced edges")
    comp, scores = shortest_path_reference(keys, adjacent)
    groups, modularity = partition_reference(keys, edges)
    measurement = next(m for m in doc["measurements"] if m["op"] == "graph.louvain")
    check(measurement["seed"] == 42, "partition seed")
    near(measurement["modularity"], modularity, "partition quality")
    outside = {k: [v for v in adjacent[k] if groups[v] != groups[k]] for k in keys}
    other = {k: len({groups[v] for v in outside[k]}) for k in keys}
    bridges = sorted((k for k in keys if outside[k]), key=lambda k: (-other[k], -scores[k], k))
    for i, n in enumerate(nodes):
        k = n[key]
        check(n["community"] == groups[k], "community")
        near(n["betweenness"], scores[k], "normalized shortest paths")
        if "component" in n:
            check(n["component"] == comp[k], "component")
        check(n["author_name"] == names[k] and n["selected_work_count"] == counts[k] and
              n.get("paper_ids"), "author name, work count or work list")
        match_ids(n, refs[k])
        for line in doc["lineage"]:
            check(line["rows"][i] == {"indexes":[i], "id":k, "incident":incident[k]},
                  "row lineage")
    summary = dict(selected_years=years, authors=len(nodes), pairs=len(edges),
                   communities=len(set(groups.values())), components=len(set(comp.values())),
                   cutoff=cutoff, tied_excluded=tied, direct_bridges=len(bridges),
                   isolates=sum(not a for a in adjacent.values()),
                   seed=42, modularity=modularity, cross_group_pairs=sum(groups[a]!=groups[b] for a,b in edges),
                   leaders=[dict(name=names[k], id=k, betweenness=float(scores[k]), community=groups[k],
                                 outside_collaborators=len(outside[k]), other_groups=other[k])
                            for k in bridges[:5]])
    if doc["hierarchy"]:
        tree = doc["hierarchy"]
        check(tree["operator"] == spec["op"] and tree["field"] == "community" and
              tree["table"] == spec["table"], "hierarchy source")
        leaves = [(g["key"], item["key"], item["index"]) for g in tree["children"] for item in g["children"]]
        check(sorted(leaves) == sorted((groups[n[key]], n[key], i) for i,n in enumerate(nodes)),
              "group leaf identity")
    by_id = {m["ref"]:m for m in display["marks"]}
    check(measurement["groups"] == summary["communities"] and next(
        m["count"] for m in doc["measurements"] if m["op"]=="graph.components") == summary["components"],
          "group and component counts")
    maximum = max(len(e) for e in edges.values())
    high = max(scores.values())
    colors = {}
    for v in doc["checks"]["views"]:
        area = v["network"]["component"]
        check(v["network"]["edge_coverage"] == 1 and v["layout"]["horizontal_scroll_px"] == 0,
              "incomplete relationship geometry or overflowing controls")
        check(area["threshold"] == .3 and .3 <= area["share"] <= 1 and area["direct_names"] >= 2
              and area["isolates"] == summary["isolates"], "readable initial component")
    if doc["queries"]:
        for i, n in enumerate(nodes):
            k = n[key]
            item = by_id[f"{spec['table']}:{i}"]
            check(item["label"] == f"{names[k]}｜群体 {groups[k]}｜发文 {counts[k]} 篇｜"
                  f"直接连接 {other[k]} 个其他群体｜归一化介数 {float(scores[k]):.2%}", "author tooltip")
            check(colors.setdefault(groups[k],item["fill"]) == item["fill"], "membership colour")
            near(float(item["r"][:-2]),4+8*(counts[k]/max(counts.values()))**.5, "radius", 1e-5)
            near(float(item["strokeWidth"][:-2]),.9+2.7*float(scores[k]/high), "score stroke", 1e-5)
        for i,e in enumerate(ties):
            item = by_id[f"{spec['edges']}:{i}"]
            a, b = e[spec["source"]],e[spec["target"]]
            count = len(edges[a,b])
            suffix = "（跨群体）" if groups[a] != groups[b] else ""
            text, papers = item["label"].split("｜论文编号：")
            check(text == f"{names[a]}与{names[b]}｜合著 {count} 篇{suffix}", "edge description")
            if papers == "See the embedded data":
                check(count>=3, "unexpected shortened paper list")
            else:
                check(sorted(papers.split("、")) == sorted(edges[a,b]), "individual paper IDs")
            near(float(item["strokeWidth"][:-2]), 1.15+3.85*count/maximum, "weight stroke",1e-5)
        ordered = sorted(keys,key=lambda k:(-other[k],-scores[k],k))
        legend = sorted(set(groups.values()))
        check(display["controls"][2:] ==
              [f"高亮群体 {g}（{sum(c==g for c in groups.values())} 位作者）" for g in legend], "legend counts")
        lines = display["visibleText"].splitlines()
        check(lines == [f"{len(keys)} 位作者 · 选择定位", *[f"{names[k]} · {k}" for k in ordered],
                        "群体", *map(str,legend), f"半径：发文（如 {max(counts.values())} 篇）",
                        f"描边：介数（如 {float(high):.2%}）", f"线宽：合著（如 {maximum} 篇）",
                        *display["text"]], "visible totals, rank, key and scale examples")
        check(display["text"][0] == f"名单内无合著 · {summary['isolates']} 位"
              and display["text"][1:3] == [names[k] for k in ordered[:2]]
              and set(display["text"][1:]) <= {names[k] for k in ordered[:5]}, "isolate strip and ranked labels")
        check(not re.search(r"\d", doc["caption"]) and "介数" in doc["caption"], "qualitative reading guide")
    else:
        check(doc["hierarchy"] and doc["hierarchy"]["operator"] == "graph.louvain",
              "revision needs the previously measured hierarchy")
        periods = f"{years[0]}–{years[-1]}"
        for i, n in enumerate(nodes):
            k = n[key]
            item = by_id[f"{spec['table']}:{i}"]
            suffix = "" if adjacent[k] else "｜孤立作者"
            expected = (f"{names[k]}｜群{groups[k]}｜{periods} 年去重发文 {counts[k]} 篇"
                        f"｜直接相连的其他群体 {other[k]} 个｜归一化介数 {float(scores[k]):.3f}{suffix}")
            check(item["label"] == expected, "revised author detail")
            check(colors.setdefault(groups[k], item["fill"]) == item["fill"], "revised membership colour")
            near(float(item["r"][:-2]), 4.4, "uniform radius")
        palette = {}
        for i, e in enumerate(ties):
            a, b = e[spec["source"]], e[spec["target"]]
            item = by_id[f"{spec['edges']}:{i}"]
            count = len(edges[a,b])
            scope = "跨群" if groups[a] != groups[b] else "群内"
            check(item["label"] == f"{names[a]} × {names[b]}｜{scope}合作｜去重合著 {count} 篇",
                  "revised edge class and count")
            near(float(item["strokeWidth"][:-2]), .65 + 3.6*count/maximum, "revised width", 1e-5)
            check(palette.setdefault(scope, item["stroke"]) == item["stroke"], "edge colour by class")
        check(len(set(palette.values())) == 2, "within and across groups")
        labels = display["text"]
        total_groups = summary["communities"]
        check(labels[:6] == ["捆绑", "直线", "跨群", "群内", "线宽：合著篇数",
                             f"孤立作者 · {summary['isolates']} 位"], "revision keys and isolate count")
        check(sorted(labels[6:6+total_groups]) == sorted(f"群{g}" for g in set(groups.values())),
              "group identifiers")
        check(labels[6+total_groups:] == [names[k] for k in bridges[:9]] and
              display["visibleText"].splitlines() == labels, "leading author names and order")
        check(not re.search(r"\d", doc["caption"]) and "直线" in doc["caption"], "revision guide")
        trials = [e["checks"] for e in doc["trace"] if e["node"] == "Verifier"]
        check(len(trials) == 2 and "error" in trials[0] and "error" not in trials[1], "repair trace")
        failed, repaired = (next(v for v in c["views"] if v["width"] == 390) for c in trials)
        check("small_component" in failed["issues"] and "small_component" not in repaired["issues"],
              "recorded area repair")
        old = failed["network"]["component"]
        def area(box):
            return (box[2] - box[0]) * (box[3] - box[1])
        near(old["share"], area(old["bounds"]) / area(old["plot"]), "failed area fraction")
        updated = repaired["network"]["component"]
        check(old["share"] < old["threshold"] == updated["threshold"] <= updated["share"],
              "area stop and new measurement")
        summary["repair"] = dict(width=failed["width"], height=failed["height"], before=old["share"],
                                 after=updated["share"], threshold=old["threshold"])
    check(len(set(colors.values())) == summary["communities"], "distinct category codes")
    return summary


def reference_bins(works):
    """Round the cumulative rank boundary up, including ties only by work ID."""
    articles = sorted((w for w in works if w[2] == 2022), key=lambda w:(-w[4],w[0]))
    denominator = sum(w[4] for w in articles)
    total = len(articles)
    first = so_far = 0
    bins = []
    for k in range(1, 11):
        stop = (total*k+9)//10
        papers = articles[first:stop]
        citations = sum(w[4] for w in papers)
        so_far += citations
        bins.append(dict(index=k, start=first+1, end=stop, count=len(papers),
                         citations=citations, share=citations/denominator, cumulative=so_far/denominator,
                         ids=[w[0] for w in papers], high=papers[0][4], low=papers[-1][4]))
        first = stop
    check(first == total and so_far == denominator and
          len({wid for b in bins for wid in b["ids"]}) == total, "citation population")
    return total, denominator, bins


def concentration(works, doc, display):
    total, denominator, bins = reference_bins(works)
    name = "citationDeciles2022"
    check(doc["network"] is None and doc["hierarchy"] is None and not doc["operators"] and
          set(doc["queries"]) == set(doc["tables"]) == {name}, "independent table")
    rows = doc["tables"][name]
    check(len(rows) == len(bins) and len(display["marks"]) == len(rows), "ten groups")
    first = bins[0]
    head = f"第一档贡献 {first['citations']:,} 次被引（{first['share']:.2%}）"
    rest = f"第一档占论文的 {first['count']/total:.2%}，被引集中于排名靠前的论文。"
    check(doc["caption"] == (f"第一档有 {first['count']} 篇论文，占 2022 年论文的 {first['count']/total:.2%}，"
                             f"却贡献了 {first['citations']:,} 次快照被引，占 {first['share']:.2%}，"
                             "表明被引集中在排名靠前的论文。"), "first group caption")
    ticks = list(range(0, 41, 5))
    words = (["被引占比（%）", *map(str, ticks), *[f"第 {b['index']} 档" for b in bins]] +
             ["论文数（篇）", *[str(b["count"]) for b in bins]] +
             ["被引合计（次）", *[f"{b['citations']:,}" for b in bins]] +
             ["被引占比（%）", *[f"{b['share']:.2%}" for b in bins]] +
             ["累计占比（%）", *[f"{b['cumulative']:.2%}" for b in bins]])
    labels = display["labels"]
    check(display["text"] == [t["text"] for t in labels] == words and display["visibleText"].splitlines() ==
          [head, rest, *words, "点击档位柱或按回车查看论文 ID。"], "visible shares, headings and counts")
    # Invert the vertical scale using only visible tick positions and the shared baseline.
    y0, ymax = (labels[i]["y"] for i in (1, len(ticks)))
    pixels = (y0-ymax) / (ticks[-1]-ticks[0])
    check(pixels > 0, "upright measurement axis")
    for i, tick in enumerate(ticks):
        near((y0-labels[1+i]["y"])/pixels, tick, "tick position", 1e-5)
    bars = {m["ref"]:m for m in display["marks"]}
    base = bars[f"{name}:0"]["bottom"]
    check(abs(y0-base) < 1, "zero at baseline")
    short = lambda x:f"{x*100:.10f}".rstrip("0").rstrip(".")+"%"
    last_x = -1
    for i,(r, b) in enumerate(zip(rows,bins,strict=True)):
        k = b["index"]
        check((r["tier"],r["paper_count"],r["citation_sum"]) == (k,b["count"],b["citations"]),
              "tier size or citation count")
        check(json.loads(r["paper_ids"]) == b["ids"], "article rank, ties and ordered paper IDs")
        near(r["paper_pct"], 100*b["count"]/total, "paper fraction")
        near(r["citation_pct"], 100*b["share"], "citation fraction")
        near(r["cumulative_citation_pct"], 100*b["cumulative"], "cumulative citation fraction")
        item = bars[f"{name}:{i}"]
        check(item["label"] == (f"第 {k} 档：{b['count']:,} 篇论文；被引 {b['citations']:,} 次；"
                                f"被引占比 {short(b['share'])}；累计被引占比 {short(b['cumulative'])}；"
                                f"篇数占比 {short(b['count']/total)}。"), "tier tooltip")
        check(item["tag"] == "rect" and item["x"] > last_x, "bar order")
        last_x = item["x"]
        check(all(abs(labels[j+i]["x"]-item["x"]) < 1 for j in (10,21,32,43,54)), "aligned values")
        near(item["bottom"],base,"common baseline",1e-6)
        near((base-item["top"])/pixels, 100*b["share"], "height readback", 1e-5)
    for view in doc["checks"]["views"]:
        layout = view["layout"]
        check(layout["zero_baseline"] and not layout["discrete_smoothing"] and not layout["label_overlap"]
              and not layout["clipped"], "tier layout")
    return dict(year=2022, papers=total, citations=denominator,
                bins=[{k:v for k,v in b.items() if k!="ids"} for b in bins])


def compare_cohort(source, home):
    """Match recordings by entity and pair IDs, independent of SQL aliases or row order."""
    old, new = (read(f / "q2.json") for f in (source,home))

    def normalized(doc, name, count):
        spec = specs(doc)["graph.louvain"]
        nodes = doc["tables"][spec["table"]]
        edges = doc["tables"][spec["edges"]]
        authors = {n[spec["key"]]:(n[name],n[count],n["community"],n["betweenness"],
                                   tuple(sorted(n["paper_ids"].split(",")))) for n in nodes}
        ties = {tuple(sorted((e[spec["source"]],e[spec["target"]]))):
                (e[spec["weight"]],tuple(sorted(e["paper_ids"].split(",")))) for e in edges}
        check(len(authors) == len(nodes) and len(ties) == len(edges), "duplicate cohort keys")
        return authors,ties

    check(normalized(old,"name","paper_count") == normalized(new,"author_name","selected_work_count"),
          "changed cohort, grouping, scores, edge weights or paper IDs")



def public_audit(home):
    from tests.live_audit import verify_ledger

    home = Path(home)
    manifest, receipts, attempts = verify_ledger(home)
    check(manifest["turns"] == [1, 2, 3, 4] and manifest["protocol"] == "followup-1" and
          manifest["new_turns"] == [2, 3, 4] and manifest["standalone"] == [4], "release protocol")
    check(all(r["turn"] in (2, 3, 4) and r["requested_model"] == "gpt-6.2-sol" and
              r["status"] in {"returned", "failed"} and r.get("cost_usd") is None for r in receipts),
          "new ledger scope")
    check(manifest["cost_usd"] is None, "cost unexpectedly reported")
    ref = manifest["inherited"]
    check(ref["turn"] == 1 and re.fullmatch(r"v[0-9]+-[0-9]{8}", ref["release"]), "parent source")
    source = home.parent / ref["release"]
    check(ref["manifest_sha256"] == sha(source / "manifest.json"), "parent manifest")
    with redirect_stdout(StringIO()):
        original = original_audit(source)
    check(ref["study_sha256"] == original["files"]["q1.json"] and
          ref["audit_sha256"] == original["files"]["q1.audit.json"] and
          ref["selection"] == read(source / "q1.audit.json")["selection"], "prior selection")
    inherited = {name for name in original["files"] if name.startswith("q1.") or name == "selection.png"}
    for name in inherited:
        check(sha(home / name) == original["files"][name], "edited inherited result")
    compare_cohort(source,home)
    check(len({a["run_id"] for a in attempts}) == len(attempts), "duplicate attempt identity")
    for a in attempts:
        check(a["prompt_version"] == "v4" and a["model"] == "gpt-6.2-sol" and
              a["question_sha256"] == hash_text(QUESTIONS_V4[a["turn"]-1]), "attempt identity")
        check(a["parent"] == (read(home / f"q{a['turn']-1}.json")["id"] if a["turn"] < 4 else None),
              "unexpected context")
        check(a["reservations"] == max(r["ordinal"] for r in receipts if r["run_id"] == a["run_id"]),
              "reservation inventory")
    for turn in manifest["new_turns"]:
        report = read(home / f"q{turn}.audit.json")
        check(report == audit_turn(home, turn, report["attempt"], public=True), "stale audit")
        print(f"Q{turn} · {report['marks']} verified marks · {report['viewports']} checked sizes")
    print("Verified original Q1 and selection. New ledger only.", manifest["requests"], "requests.",
          manifest["reported_tokens"], "reported tokens.", manifest["unknown_usage"], "without usage.")
    return manifest


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--turn", type=int, choices=(2, 3, 4), required=True)
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--accept", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"live-[a-z0-9-]{4,40}", args.study):
        parser.error("Invalid study label")
    home = Path(".local/intent") / args.study
    report = audit_turn(home, args.turn, args.attempt, capture=args.capture, accept=args.accept)
    print(f"Q{args.turn} attempt {args.attempt} passed. {report['marks']} marks checked.")


if __name__ == "__main__":
    main()
