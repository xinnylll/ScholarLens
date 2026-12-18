"""Read-only checks for the public question sequence. Never call a model or modify its result."""

from collections import defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import argparse
import gzip
import json
import re
import subprocess

from tests.intent_audit import DATA, check, near, read, yearly_reference, partition_reference, shortest_path_reference
from tests.live_audit import sha, save, verify_bindings, verify_receipts, year_targets


def verify_scales(doc):
    for view in doc["checks"]["views"]:
        check(view["visible"] == sum(item["count"] for item in doc["contract"]["targets"]),
              "visible primary mark count")
        contracts = {i["table"]: i for i in doc["contract"]["targets"]}
        for binding in view["bindings"]:
            target = contracts[binding["table"]]
            check(binding["visible"] == target["count"], "visible marks by table")
        expected = {(target["table"], channel, field) for target in contracts.values()
                    for channel, field in target["channels"].items()}
        observed = {(item["table"], item["channel"], item["field"]) for item in view["encodings"] if item["ok"]}
        check(expected == observed, "independent channel inventory")
    for table, rows in doc["tables"].items():
        raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
        ref = doc["artifacts"][table]
        check(ref["id"] == "sha256:" + sha256(raw).hexdigest(), "table contents")
        check(ref["rows"] == len(rows) and ref["columns"] == list(rows[0]), "table metadata")
    for stamp in doc["gate"]["tables"]:
        rows = doc["tables"][stamp["table"]]
        for key, details in stamp["fields"].items():
            check(not details["missing"], "goal field absent")
            checks = sum(r[key] is None for r in rows)
            near(details["null_rate"], checks/len(rows), "null rate")


def capture_result(home, turn, attempt):
    folder = home / f"q{turn}-attempt-{attempt}"
    doc = read(folder / "result.json")
    save(folder / "targets.json", year_targets(doc) if turn == 1 else [])
    subprocess.run(["node", "scripts/live-capture.mjs", str(folder)], check=True)
    return read(folder / "display.json")


def audit(home, turn, attempt, *, capture=False, accept=False):
    folder = home / f"q{turn}-attempt-{attempt}"
    meta = read(folder / "attempt.json")
    result = folder / "result.json"
    if not result.is_file() and not (capture or accept):
        result = home / f"q{turn}.json"
    doc = read(result)
    receipts = [read(p) for p in sorted((home / "receipts").glob("*.json"), key=lambda p:int(p.stem))]
    verify_receipts(doc, meta, receipts, turn, version="v5", outputs=read(folder / "functions.json"))
    verify_scales(doc)
    display = capture_result(home, turn, attempt) if capture else read(folder / "display.json")
    count = verify_bindings(doc, display)
    works = json.loads(gzip.decompress(DATA.read_bytes()))
    if turn == 1:
        check(not doc["parent"] and not doc["selection"], "independent first question")
        summary = annual(works, doc, display)
    else:
        parent = read(home / f"q{turn-1}.json")
        proof = read(home / f"q{turn-1}.audit.json")
        check(proof["passed"] and proof["study_sha256"] == sha(home / f"q{turn-1}.json"), "parent integrity")
        check(doc["parent"] == parent["id"] and doc["selection"] == proof["selection"], "follow-up context")
        if turn == 2:
            check(any("picked_" in sql.lower() for sql in doc["queries"].values()), "query uses real selection")
        else:
            check(doc["tables"] == parent["tables"] and not doc["queries"] and doc["lineage"] == parent["lineage"],
                  "same cohort and unchanged measurements")
            proof = next(e["execution"] for e in doc["trace"] if e["node"]=="Reuse")
            ids = {n:t["id"] for n,t in parent["artifacts"].items()}
            check(proof["parent"]==parent["id"] and proof["identical_rows_and_order"]
                  and proof["new_queries"]==proof["new_operators"]==0
                  and proof["tables_sha256"]==ids=={n:t["id"] for n,t in doc["artifacts"].items()},
                  "render-only revision")
            check(doc["measurements"]==parent["measurements"] and doc["operators"]==parent["operators"]
                  and not any(e["node"]=="Operator" for e in doc["trace"]), "inherited calculations")
        summary = relationships(works, doc, display, read(home / "q1.audit.json")["summary"]["selected_years"], turn)
    report = dict(turn=turn, attempt=attempt, passed=True, study_sha256=sha(result),
                  display_sha256=sha(folder / "display.json"), selection=display["selection"],
                  marks=count, summary=summary)
    if accept:
        for path, value in ((home / f"q{turn}.json", result.read_bytes()),
                            (home / f"q{turn}.audit.json", (json.dumps(report, ensure_ascii=False,indent=2)+"\n").encode())):
            if path.exists():
                check(path.read_bytes() == value, "cannot replace an accepted result")
            else:
                path.write_bytes(value)
    print(f"Question {turn} · {count} linked marks · {doc['calls']} requests · {doc['tokens']} tokens")
    return report


def annual(works, doc, display):
    """Use score inversion and exact-rational trend arithmetic independent of the engine."""
    specs = {s["op"]:s for s in doc["operators"]}
    target = specs["proportion.wilson"]
    table = target["table"]
    year = next(op["order"] for op in specs.values() if "order" in op)
    rows = doc["tables"][table]
    indexes = sorted(range(len(rows)), key=lambda i: rows[i][year])
    selected = display["selection"]
    check(selected == {table:indexes[-3:]}, "three most recent years picked through the host")
    unrestricted = yearly_reference(works)
    known = [w for w in works if len({a[0] for p in w[6] for a in p[2]})>=2 or all(p[2] for p in w[6])]
    determinate = yearly_reference(known)
    observed = [rows[i][target["total"]] for i in indexes]
    matched = [(label, data) for label,data in [("all",unrestricted),("classifiable",determinate)]
               if [r["total"] for r in data[0]] == observed]
    check(len(matched) == 1,"independent denominator")
    method,(expected, delta, trend) = matched[0]
    check(display["sequence"] == [{table:indexes[-3:][:n]} for n in range(1,4)], "host selection order")
    labels = {m["ref"]: m["label"].replace("−", "-") for m in display["marks"]}
    provenance = {m["table"]:[v["indexes"] for v in m["rows"]] for m in doc["lineage"]}
    check(provenance[table] == [[j] for j in range(len(rows))], "annual row references")
    values = []
    for i, source, full in zip(indexes, expected, unrestricted[0], strict=True):
        row = rows[i]
        for key,field in [("year",year), ("success",target["success"]), ("total",target["total"]),
                          ("rate","rate"), ("low95","low95"), ("high95","high95")]:
            near(row[field],source[key],"annual "+field)
        near(row["total_papers"], full["total"], "all publications")
        near(row["unknown_count"], full["uncertain"], "unresolved publications")
        check(sorted(row["paper_ids"].split(",")) == source["paper_ids"], "annual denominator members")
        shown = labels[f"{table}:{i}"]
        observed = [float(n) for n in re.findall(r"[+-]?\d+(?:\.\d+)?", shown)]
        check(observed == [source["year"],full["total"],source["total"],source["success"],
                           full["uncertain"],round(source["rate"]*100,1),95,round(source["low95"]*100,1),
                           round(source["high95"]*100,1)], "all displayed annual values")
        values.append({k:v for k,v in source.items() if k not in ("paper_ids","uncertain")} |
                      dict(all_papers=full["total"],uncertain=full["uncertain"]))
    summaries = {}
    for key, test in (("proportion.newcombe",delta),("proportion.cochran_armitage",trend)):
        if key not in specs:
            continue
        spec = specs[key]
        # A two-row endpoint extract is valid only when it has identical denominators
        # and paper membership. Check its values rather than the SQL alias.
        inputs = doc["tables"][spec["table"]]
        order = sorted(range(len(inputs)), key=lambda j: inputs[j][spec["order"]])
        population = [expected[0],expected[-1]] if key.endswith("newcombe") and len(inputs)==2 else expected
        for j, src in zip(order, population, strict=True):
            row = inputs[j]
            near(row[spec["order"]],src["year"],"test year")
            for attr in ("success","total"):
                near(row[spec[attr]],src[attr],"test "+attr)
            check(sorted(row["paper_ids"].split(","))==src["paper_ids"],"same contributing works")
        lineage = [order[0],order[-1]] if key.endswith("newcombe") else order
        check(provenance[spec["output"]]==[lineage], "test input rows")
        result = doc["tables"][spec["output"]]
        check(len(result)==1 and set(result[0])==set(test), "summary fields")
        for field, value in test.items():
            near(result[0][field],value, key+"."+field)
        shown = labels[spec["output"]+":0"]
        observed = [float(v) for v in re.findall(r"[+-]?\d+(?:\.\d+)?", shown)]
        if key.endswith("newcombe"):
            correct = [test["last"],test["first"],round(100*test["difference"],2),95,
                       round(100*test["low95"],2),round(100*test["high95"],2)]
        else:
            correct = [round(test["z"],2), round(test["p_two_sided"],3)]
        check(observed==correct,"all displayed "+key+" values")
        summaries[key] = test
    check(summaries, "missing inferential evidence")
    return dict(denominator=method, annual=values, estimates=summaries,
                selected_years=[rows[i][year] for i in selected[table]])


def relationships(works, doc, display, years, turn=2):
    """Rebuild all selected coauthor links from contributing work IDs."""
    paper_set, names = defaultdict(set), {}
    for paper,_,year,_,_,_,people,_ in works:
        for key,name,_ in people:
            if not key:
                continue
            names[key] = name or key
            if year in years:
                paper_set[key].add(paper)
    ops = {v["op"]:v for v in doc["operators"]}
    spec = ops["graph.louvain"]
    score = ops["graph.betweenness"]
    check(all(score[k] == spec[k] for k in ("table","key","edges","source","target")), "same graph")
    node_name, edge_name = spec["table"], spec["edges"]
    points, edges = doc["tables"][node_name], doc["tables"][edge_name]
    keys = sorted(r[spec["key"]] for r in points)
    check(len(set(keys)) == len(points) and set(keys) <= set(paper_set), "unique known authors")
    cut = min(len(paper_set[k]) for k in keys)
    check(all(len(p) <= cut or k in keys for k,p in paper_set.items()), "no more prolific author omitted")
    links = {(a,b):paper_set[a] & paper_set[b] for a,b in combinations(keys,2) if paper_set[a] & paper_set[b]}
    pairs = [tuple(sorted((e[spec["source"]], e[spec["target"]]))) for e in edges]
    check(len(pairs)==len(set(pairs)) and set(pairs)==set(links), "coauthor links")
    neighbors = {key:set() for key in keys}
    for row,key in zip(edges,pairs,strict=True):
        a,b = key
        neighbors[a].add(b)
        neighbors[b].add(a)
        if "weight" in spec:
            near(row[spec["weight"]], len(links[key]), "shared output count")
    component, bridge = shortest_path_reference(keys,neighbors)
    volumes = links if "weight" in spec else {key:[1] for key in links}
    # NetworkX runs on canonical integer positions in the worker. Mirror its representation,
    # then check its modularity using the separate reference implementation.
    idx = {key:i for i,key in enumerate(keys)}
    labels, quality = partition_reference(list(range(len(keys))), {(idx[a],idx[b]):v for (a,b),v in volumes.items()})
    membership = {key:labels[i] for key,i in idx.items()}
    for row in points:
        k = row[spec["key"]]
        near(row["community"], membership[k], "Louvain community")
        near(row["betweenness"], bridge[k], "unweighted shortest-path centrality")
        if "component" in row:
            near(row["component"], component[k], "component label")
    grouping = next(v for v in doc["measurements"] if v["op"]=="graph.louvain")
    check(grouping["seed"]==42, "recorded Louvain seed")
    near(grouping["modularity"], quality, "partition modularity")
    by_output = sorted(paper_set, key=lambda k: (-len(paper_set[k]), k))
    check(len(keys) == 50 and keys == sorted(by_output[:50]), "cohort size and tie break")
    external = {k:len({membership[j] for j in neighbors[k]} - {membership[k]}) for k in keys}
    ranked = sorted((k for k in keys if external[k]), key=lambda k: (-external[k], -bridge[k], k))
    rank = {k:i for i,k in enumerate(ranked,1)}
    labels_by_ref = {v["ref"]:v["label"] for v in display["marks"]}
    cross_links = 0
    for index,row in enumerate(points):
        key = row[spec["key"]]
        check(row["name"] == names[key] and row["activity_rank"] == by_output.index(key)+1, "author identity and rank")
        check(row["selected_works"] == len(paper_set[key]) and
              sorted(row["paper_ids"].split(",")) == sorted(paper_set[key]), "all author work IDs")
        check(row["external_group_count"] == external[key] and row["cross_group_rank"] == rank.get(key),
              "distinct external groups and ranking")
        if turn == 2:
            expected = (f"{names[key]}｜三年发文 {len(paper_set[key])} 篇｜社群 {membership[key]}"
                        f"｜直连 {external[key]} 个外群体｜归一化介数 {bridge[key]:.4f}")
            check(labels_by_ref[f"{node_name}:{index}"] == expected, "author tooltip")
            if key in rank:
                check(f"{rank[key]}. {names[key]} · {external[key]} 个外群体" in display["visibleText"].splitlines(),
                      "rendered cross-group rank")
    for index,(row,pair) in enumerate(zip(edges,pairs,strict=True)):
        a,b = pair
        check(row["edge_id"] == f"{a}:{b}" and row["source_name"] == names[a] and row["target_name"] == names[b],
              "edge identity")
        check(sorted(row["paper_ids"].split(",")) == sorted(links[pair]), "all shared work IDs")
        different = int(membership[a] != membership[b])
        check(row["is_cross_group"] == different, "external edge indicator")
        cross_links += different
        if turn == 2:
            check(labels_by_ref[f"{edge_name}:{index}"] == f"{names[a]} 与 {names[b]}｜共同署名 {len(links[pair])} 篇" +
                  ("｜跨社群" if different else ""),
                  "edge tooltip")
    isolates = sum(not n for n in neighbors.values())
    if turn == 2:
        check(f"孤立作者 · {isolates} 人" in display["visibleText"], "isolate label")
        for k in ranked[1:3]:
            check(names[k] in doc["caption"] and external[k] == 3, "named cross-group authors")
        check("3 个外社群" in doc["caption"] and "第 2 和第 3" in doc["caption"], "caption ranks")
    if turn == 3:
        check(display["controls"] == ["切换为直线"], "straight-edge control")
        check(sorted(int(x) for x in display["text"] if x.isdigit()) == sorted(set(membership.values())),
              "all group numbers visible")
        check(set(r["text"] for r in display["labels"] if r["text"] in names.values())
              == {names[k] for k in ranked[:6]}, "visible name labels at capture size")
        for i, row in enumerate(points):
            k = row[spec["key"]]
            expected = (f"{names[k]}｜社群 {membership[k]}｜发文 {len(paper_set[k])} 篇"
                        f"｜直连 {external[k]} 个外部社群")
            check(labels_by_ref[f"{node_name}:{i}"] == expected, "grouped node tooltip")
        for i,(a,b) in enumerate(pairs):
            expected = (f"{names[a]} × {names[b]}｜社群 {membership[a]} ↔ {membership[b]}"
                        f"｜共享论文 {len(links[a,b])} 篇")
            check(labels_by_ref[f"{edge_name}:{i}"] == expected, "grouped edge tooltip")
        tree = doc["hierarchy"]
        check(tree["operator"] == "graph.louvain" and tree["parent"] == doc["parent"]
              and tree["table"] == node_name and tree["field"] == "community", "hierarchy source")
        leaves = [(group["key"], leaf["key"], leaf["index"])
                  for group in tree["children"] for leaf in group["children"]]
        expected = [(membership[p[spec["key"]]], p[spec["key"]], i) for i,p in enumerate(points)]
        check(sorted(leaves) == sorted(expected), "original row for each leaf")
    top = max(keys, key=bridge.get)
    return dict(years=years, authors=len(keys), edges=len(links), isolates=isolates,
                external_authors=len(ranked), external_edges=cross_links, external_leader=names[ranked[0]],
                most_external_groups=external[ranked[0]],
                threshold=cut, tied_excluded=sum(len(p)==cut and k not in keys for k,p in paper_set.items()),
                components=len(set(component.values())), groups=len(set(membership.values())),
                modularity=quality, bridge_leader=names[top], peak_score=bridge[top])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("turn", type=int, choices=(1,2,3))
    parser.add_argument("number", type=int)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--accept", action="store_true")
    a = parser.parse_args()
    if (a.capture or a.accept) and not a.folder.resolve().is_relative_to(Path(".local/intent").resolve()):
        parser.error("Only a local working study may receive new captures or acceptance files")
    audit(a.folder, a.turn, a.number, capture=a.capture, accept=a.accept)
