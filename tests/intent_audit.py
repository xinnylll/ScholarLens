"""Independent reference calculations. No application imports, SQL or provider."""

import gzip
import hashlib
import json
import math
from collections import defaultdict, Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path

import networkx as nx

DATA = Path("data/works.json.gz")


def check(ok, label):
    if not ok:
        raise ValueError("Intent audit failed: " + label)


def near(observed, expected, label, tolerance=1e-9):
    check(type(observed) in (float, int) and math.isfinite(observed)
          and math.isclose(observed, expected, rel_tol=tolerance, abs_tol=tolerance), label)


def read(file):
    return json.loads(file.read_text("utf8"))


def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:16]


def score_bounds(k, n):
    """Invert the score test by bisection instead of using the closed-form formula."""
    z = 1.959963984540054

    def endpoint(outside, inside):
        for _ in range(80):
            q = (outside + inside) / 2
            if (k - n*q)**2 > z*z*n*q*(1-q):
                outside = q
            else:
                inside = q
        return inside

    return endpoint(0.0, k/n), endpoint(1.0, k/n)


def yearly_reference(works):
    by_year = defaultdict(list)
    for work in works:
        by_year[work[2]].append(work)
    rows = []
    for year, articles in sorted(by_year.items()):
        k = missing = 0
        for work in articles:
            affiliations = [person[2] for person in work[6]]
            distinct = {a[0] for units in affiliations for a in units}
            k += len(distinct) >= 2
            missing += len(distinct) < 2 and any(not units for units in affiliations)
        n = len(articles)
        lo, hi = score_bounds(k, n)
        rows.append(dict(year=year, success=k, total=n, uncertain=missing,
                         paper_ids=sorted(w[0] for w in articles),
                         rate=k/n, low95=lo, high95=hi))
    first, last = rows[0], rows[-1]
    a, b = first["rate"], last["rate"]
    delta = b-a
    difference = dict(first=first["year"], last=last["year"], difference=delta,
                      low95=delta-math.sqrt((b-last["low95"])**2+(first["high95"]-a)**2),
                      high95=delta+math.sqrt((last["high95"]-b)**2+(a-first["low95"])**2))
    # Exact numerator, denominator and centered scores until the final square root.
    trials = sum(row["total"] for row in rows)
    average = Fraction(sum(r["year"]*r["total"] for r in rows), trials)
    rate = Fraction(sum(r["success"] for r in rows), trials)
    residual = sum((r["year"]-average)*r["success"] for r in rows)
    variance = rate*(1-rate)*sum(r["total"]*(r["year"]-average)**2 for r in rows)
    if not variance:
        return rows, difference, dict(z=None, p_two_sided=None)
    z = float(residual)/math.sqrt(float(variance))
    return rows, difference, dict(z=z, p_two_sided=1-math.erf(abs(z)/math.sqrt(2)))


def read_labels(capture, expected_text, expected_marks):
    check(len(capture["text"]) == len(expected_text), "missing or duplicate figure label")
    check(dict(capture["text"]) == expected_text, "changed visible text or number")
    check(len(capture["marks"]) == len(expected_marks), "missing or duplicate mark")
    labels = {m["bind"]: m["label"] for m in capture["marks"]}
    check(labels == expected_marks, "bound tooltip number or identity")
    check(capture["offline_keyboard"], "offline keyboard")
    return dict(labels=len(expected_text), tooltips=len(expected_marks))


def check_review(text, diff, trend):
    # Derive the expected relation independently from the original count intervals.
    delta = diff["difference"]
    a, b = diff["low95"], diff["high95"]
    possible = ("区间整体低于零，首尾占比下降", "区间包含零，尚无法确定首尾变化的方向",
                "区间整体高于零，首尾占比上升")
    direction = int(a > 0) - int(b < 0)
    check([s for s in possible if s in text] == [possible[direction + 1]], "endpoint conclusion")
    check(f"{diff['last']} 年减 {diff['first']} 年为 {100*delta:+.2f} 个百分点" in text and
          f"[{a*100:+.2f}, {b*100:+.2f}]" in text, "endpoint caption values")
    check(("趋势检验不可计算" in text) == (trend["z"] is None), "undefined trend warning")


def annual_audit(works, doc, capture):
    rows, diff, test = yearly_reference(works)
    tables = doc["tables"]
    check(set(tables) == {"annual", "contrast", "trend"}, "annual tables")
    check(len(rows) == len(tables["annual"]), "year count")
    pct = lambda value: f"{value*100:.2f}%"
    signed = lambda value: f"{value*100:+.2f}"
    labels = dict(heading="跨机构合作论文占比", unit="95% Wilson 区间  ·  纵轴截断  ·  选择年份可继续分析")
    minimum = math.floor(min(r["low95"] for r in rows)*20)
    maximum = math.ceil(max(r["high95"] for r in rows)*20)
    for j, value in enumerate(range(minimum, maximum+1)):
        labels[f"tick-{j}"] = f"{value*5}%"
    ticks = capture["ticks"]
    check([t["pct"] for t in ticks] == [5*i for i in range(minimum, maximum+1)], "axis range")
    y_start, y_end = ticks[0]["y"], ticks[-1]["y"]
    check(y_start > y_end, "axis direction")

    def readback(y):
        return (minimum+(maximum-minimum)*(y-y_start)/(y_end-y_start))/20

    marks = {m["bind"]: m for m in capture["marks"]}
    intervals = {m["id"]: m for m in capture["ranges"]}
    tips = {}
    for i, (real, row) in enumerate(zip(tables["annual"], rows, strict=True)):
        check(real.keys() == row.keys(), "annual fields")
        for column, answer in row.items():
            if column == "paper_ids":
                check(sorted(json.loads(real[column])) == answer, "annual paper IDs")
            else:
                near(real[column], answer, f"annual {i} {column}")
        year, count = row["year"], f"{row['success']} / {row['total']}"
        key = f"annual:{i}"
        check(marks[key]["tag"] == "circle", "annual point")
        near(readback(marks[key]["y"]), row["rate"], "point y", 1e-6)
        near(readback(intervals[key]["high"]), row["high95"], "upper whisker", 1e-6)
        near(readback(intervals[key]["low"]), row["low95"], "lower whisker", 1e-6)
        labels[f"year-{i}"] = str(year)
        labels[f"count-{i}"] = count
        labels[f"pct-{i}"] = pct(row["rate"])
        tips[key] = (f"{year} 年 · {count} = {pct(row['rate'])}\n"
                     f"95% Wilson [{pct(row['low95'])}, {pct(row['high95'])}]\n"
                     f"机构信息不足 {row['uncertain']} 篇")
    for table, expected in (("contrast", diff), ("trend", test)):
        check(len(tables[table]) == 1 and tables[table][0].keys() == expected.keys(), table + " schema")
        for column, value in expected.items():
            if value is None:
                check(tables[table][0][column] is None, "undefined " + column)
            else:
                near(tables[table][0][column], value, column)
    check_review(doc["caption"], diff, test)
    labels["difference"] = (f"首尾差 {signed(diff['difference'])} 个百分点  ·  95% 区间 "
                            f"[{signed(diff['low95'])}, {signed(diff['high95'])}]")
    if test["z"] is None:
        labels["trend"] = "趋势检验不可计算，观测结果无变异"
    else:
        p = test["p_two_sided"]
        probability = "< 0.0001" if p < 0.0001 else f"= {p:.4f}"
        labels["trend"] = f"趋势检验  z = {test['z']:.3f}    双侧 p {probability}"
    counts = read_labels(capture, labels, tips)
    series = capture["sequence"]
    check(len(series) == len(rows) and series[-1] == capture["selection"], "complete browser selection")
    seen = set()
    for event in series:
        current = set(event["annual"])
        check(seen < current and len(current) == len(seen)+1 and len(current) == len(event["annual"]),
              "shift click did not add exactly one row")
        seen = current
    check(seen == set(range(len(rows))), "selection covers all marks")
    for line in doc["lineage"]:
        actual = [item["indexes"] for item in line["rows"]]
        expected = {"annual": [[i] for i in range(len(rows))],
                    "contrast": [[0, len(rows)-1]], "trend": [list(range(len(rows)))]}
        check(actual == expected[line["table"]], "statistical lineage")
    return dict(**counts, annual=[{k:v for k,v in row.items() if k!="paper_ids"} for row in rows],
                difference=diff, trend=test)


def shortest_path_reference(keys, adjacency):
    """Count paths by breadth-first search. Enumerate pairs and candidate intermediaries."""
    distances, paths = {}, {}
    for source in keys:
        dist = {source: 0}
        multiplicity = Counter({source: 1})
        queue = [source]
        for a in queue:
            for b in adjacency[a]:
                if b not in dist:
                    dist[b] = dist[a]+1
                    queue.append(b)
                if dist[b] == dist[a]+1:
                    multiplicity[b] += multiplicity[a]
        distances[source], paths[source] = dist, multiplicity
    components = sorted({min(row) for row in distances.values()})
    component = {key: components.index(min(distances[key]))+1 for key in keys}
    scores = dict.fromkeys(keys, Fraction())
    for a, b in combinations(keys, 2):
        if b not in distances[a]:
            continue
        for c in distances[a].keys() & distances[b].keys() - {a, b}:
            if distances[a][c]+distances[c][b] == distances[a][b]:
                scores[c] += Fraction(paths[a][c]*paths[c][b], paths[a][b])
    divisor = max(1, math.comb(len(keys)-1, 2))
    return component, {key: float(v/divisor) for key, v in scores.items()}


def partition_reference(keys, edges):
    """Reconstruct using the pinned implementation. Independently evaluate modularity."""
    graph = nx.Graph()
    graph.add_nodes_from(keys)
    for (a, b), papers in sorted(edges.items()):
        graph.add_edge(a, b, volume=len(papers))
    communities = nx.community.louvain_communities(graph, weight="volume", resolution=1, seed=42)
    membership = {member: i for i, group in enumerate(sorted(communities, key=min), 1) for member in group}
    mass = sum(len(e) for e in edges.values())
    quality = 0
    for group in communities:
        internal = sum(len(e) for (a,b),e in edges.items() if a in group and b in group)
        total = sum(len(e)*((a in group)+(b in group)) for (a,b),e in edges.items())
        quality += internal/mass - (total/(2*mass))**2
    return membership, quality

def graph_reference(works, years):
    refs, names = defaultdict(set), {}
    for wid, _, year, *_, people, _ in works:
        seen = set()
        for key, name, _ in people:
            if not key or key in seen:
                continue
            seen.add(key)
            names[key] = name or key
            if year in years:
                refs[key].add(wid)
    order = sorted(refs, key=lambda k: (-len(refs[k]), k))
    # The cutoff is fixed in the external protocol. Include every equal count.
    cutoff = len(refs[order[min(40, len(order))-1]])
    order = [k for k in order if len(refs[k]) >= cutoff]
    ranks = {k: 1+sum(len(v) > len(refs[k]) for v in refs.values()) for k in order}
    keys = sorted(order)
    edges = {(a,b): refs[a] & refs[b] for a,b in combinations(keys,2) if refs[a] & refs[b]}
    adjacent = {k: set() for k in keys}
    incident = {k: [] for k in keys}
    for i, (a,b) in enumerate(edges):
        adjacent[a].add(b)
        adjacent[b].add(a)
        incident[a].append(i)
        incident[b].append(i)
    component, scores = shortest_path_reference(keys, adjacent)
    groups, modularity = partition_reference(keys, edges)
    others = {k: len({groups[x] for x in adjacent[k]} - {groups[k]}) for k in keys}
    ranked = sorted((k for k in keys if others[k] and scores[k] > 0), key=lambda k: (-scores[k], k))
    expected = []
    for key in order:
        expected.append(dict(id=key, name=names[key], papers=len(refs[key]), paper_ids=sorted(refs[key]),
                             place=ranks[key], component=component[key], community=groups[key],
                             betweenness=scores[key]))
    return dict(expected=expected, edges=edges, incident=incident, names=names, groups=groups, scores=scores,
                other=others, ranked=ranked, modularity=modularity, cutoff=cutoff)


def graph_audit(reference, doc, capture, grouped):
    nodes, pairs = doc["tables"]["people"], doc["tables"]["ties"]
    expected = reference["expected"]
    edges, groups, incident = (reference[k] for k in ("edges", "groups", "incident"))
    names, scores, other = (reference[k] for k in ("names", "scores", "other"))
    check(set(doc["tables"]) == {"people", "ties"}, "unexpected graph table")
    check(len(nodes) == len(expected) and len(pairs) == len(edges), "node or edge count")
    tips = {}
    text = dict(totals=f"{len(expected)} 位作者  ·  {len(edges)} 对合作  ·  {len(set(groups.values()))} 个社区",
                legend="颜色表示社区，点越大中介中心性越高，线越粗合作越多",
                bridges="跨社区连接者", score="中介中心性")
    marks = {m["bind"]:m for m in capture["marks"]}
    max_score = max(scores.values())
    colors = {}
    for i, (data, oracle) in enumerate(zip(nodes, expected, strict=True)):
        check(data.keys() == oracle.keys(), "cohort schema")
        key = oracle["id"]
        for field, value in oracle.items():
            if field == "betweenness":
                near(data[field], value, "betweenness " + key)
            elif field == "paper_ids":
                check(sorted(json.loads(data[field])) == value, "author papers " + key)
            else:
                check(data[field] == value, f"author {field} {key}")
        mark = marks["people:" + str(i)]
        check(mark["tag"] == "circle", "entity mark")
        near(mark["radius"], 4.3+7.1*math.sqrt(scores[key]/max_score), "node radius", 1e-5)
        check(colors.setdefault(groups[key], mark["fill"]) == mark["fill"], "community color")
        tips[f"people:{i}"] = (f"{names[key]}\n论文 {oracle['papers']} 篇 · 并列排名 {oracle['place']}\n"
                             f"社区 {groups[key]} · 连通分量 {oracle['component']}\n"
                             f"中介中心性 {scores[key]:.4f} · 直接连接其他社区 {other[key]} 个")
    check(len(set(colors.values())) == len(colors), "collapsed community colors")
    external = defaultdict(list)
    for i, ((a,b), data) in enumerate(zip(edges, pairs, strict=True)):
        papers = edges[a,b]
        check(set(data) == {"source","target","weight","paper_ids"}, "edge schema")
        check((data["source"], data["target"]) == (a,b), "endpoints and order")
        check(sorted(json.loads(data["paper_ids"])) == sorted(papers), "edge membership")
        check(data["weight"] == len(papers), "edge weight")
        key = "ties:" + str(i)
        check(marks[key]["tag"] == ("path" if grouped else "line"), "relationship geometry")
        near(marks[key]["width"], 0.65+0.72*math.sqrt(len(papers)), "stroke width", 1e-5)
        tips[key] = (f"{names[a]} ↔ {names[b]}\n共同论文 {len(papers)} 篇 · 社区 {groups[a]} ↔ {groups[b]}")
        if groups[a] != groups[b]:
            left, right = sorted((groups[a], groups[b]))
            external[f"{left} ↔ {right}"].append(i)
    for i, key in enumerate(reference["ranked"][:5]):
        text.update({f"person-{i}": names[key], f"centrality-{i}": f"{scores[key]:.4f}",
                     f"detail-{i}": f"社区 {groups[key]} · 连接其他社区 {other[key]} 个",
                     f"order-{i}": str(i+1), f"node-{i}": str(i+1)})
    lookup = {r["op"]: r for r in doc["measurements"]}
    measurement = lookup["graph.louvain"]
    check(measurement["seed"] == 42 and measurement["networkx"] == nx.__version__, "Louvain version and seed")
    check(measurement["groups"] == len(colors), "community count")
    near(measurement["modularity"], reference["modularity"], "modularity by edge mass")
    components = len({r["component"] for r in expected})
    check(lookup["graph.components"]["count"] == components, "connected components")
    check(len(doc["lineage"]) == 3, "graph operator count")
    for line in doc["lineage"]:
        check(line["op"] in lookup and len(line["rows"]) == len(nodes), "graph lineage")
        for j,item in enumerate(line["rows"]):
            key = expected[j]["id"]
            check(item == {"indexes":[j], "id":key,"incident":incident[key]}, "incident edges")
    cross_count = sum(map(len, external.values()))
    if grouped:
        text["external"] = f"跨社区合作 · {cross_count} 对"
        text["action"] = "点选下方组合，查看对应作者关系"
        top = sorted(external, key=lambda pair: (-len(external[pair]), pair))[:3]
        check(len(capture["pairs"]) == len(top), "number of selectable group pairs")
        for i,pair in enumerate(top):
            indices = external[pair]
            text[f"pair-{i}"] = "社区 "+pair
            text[f"number-{i}"] = f"{len(indices)} 对"
            check(capture["pairs"][i] == dict(label=f"社区 {pair} · {len(indices)} 对",
                                              selection={"ties": indices}), "group pair mark identity")
        tree = doc["hierarchy"]
        leaves = [(leaf["key"], leaf["index"], group["key"])
                  for group in tree["children"] for leaf in group["children"]]
        check(sorted(leaves) == sorted((r["id"],i,r["community"]) for i,r in enumerate(expected)),
              "group assignment and original row numbers")
        check(capture["slider_reversible"] and capture["controls"] == [
            dict(name="捆绑强度", value="0.72", min="0", max="1", step="0.01")
        ], "control settings and reversibility")
    details = read_labels(capture, text, tips)
    return dict(**details, people=len(nodes), pairs=len(pairs), cross_pairs=cross_count,
                pair_works=sum(map(len, edges.values())), components=components,
                communities=len(colors), modularity=reference["modularity"],
                isolates=sum(not values for values in incident.values()), cutoff=reference["cutoff"],
                bridges=[dict(name=names[k],normalized=scores[k],other_groups=other[k])
                         for k in reference["ranked"][:5]])


def audit(folder):
    folder = Path(folder)
    raw = DATA.read_bytes()
    works = json.loads(gzip.decompress(raw))
    checksum = hashlib.sha256(raw).hexdigest()
    manifest = read(folder / "manifest.json")
    check(manifest["snapshot"] == checksum and manifest["mode"] == "scripted mock", "snapshot and mode")
    check(manifest["real_model_calls"] == manifest["provider_cost_usd"] == 0, "unexpected cost")
    docs = [read(folder / f"q{i}.json") for i in (1,2,3)]
    displays = [read(folder / f"q{i}.display.json") for i in (1,2,3)]
    questions = read(Path(__file__).with_name("intent-questions.json"))
    for i,doc in enumerate(docs):
        check(doc["mock"] and not doc["calls"] and not doc["tokens"], "unexpected provider use")
        check(doc["snapshot"] == checksum and doc["question"] == questions[i], "scope or question")
        check(doc["fingerprint"] == fingerprint(doc["tables"]), "ordered table fingerprint")
        check(doc["scripted_calls"] == (4,4,3)[i], "simulation steps")
        check(doc["parent"] == (docs[i-1]["id"] if i else None), "parent chain")
        check(doc["card"]["id"] in {c["id"] for c in doc["candidates"]}, "card was not retrieved")
        views = doc["checks"]["views"]
        check({(v["width"],v["height"]) for v in views} == {(900,560),(390,844),(1440,900)}, "viewports")
        for view in views:
            check(view["select"] and view["keyboard_select"] and view["tooltip"], "hit test")
            for binding in view["bindings"]:
                check(binding["covered"] == binding["total"] == len(doc["tables"][binding["table"]])
                      and binding["coverage"] == 1, "row coverage")
    annual, first, last = docs
    check(first["selection"] == displays[0]["selection"] and not last["selection"], "selected years")
    check(first["tables"] == last["tables"] and first["fingerprint"] == last["fingerprint"],
          "row identity across layouts")
    check(last["queries"] == {} and last["lineage"] == first["lineage"], "reuse without new SQL")
    check(last["hierarchy"]["parent"] == first["id"], "derivation source")
    stats = annual_audit(works, annual, displays[0])
    years = {stats["annual"][i]["year"] for i in first["selection"]["annual"]}
    graph = graph_reference(works, years)
    pairs = graph_audit(graph, first, displays[1], False)
    routed = graph_audit(graph, last, displays[2], True)
    summary = f"{pairs['people']} 位作者，{pairs['pairs']} 对合作，{pairs['communities']} 个社区。"
    check(first["caption"].startswith(summary) and last["caption"].startswith(summary), "network captions")
    layout = []
    for a,b in zip(first["checks"]["views"], last["checks"]["views"], strict=True):
        check((a["width"],a["height"]) == (b["width"],b["height"]), "comparable viewport")
        x,y=a["network"],b["network"]
        check(y["baseline_id"] == first["id"] and x["limits"] == y["limits"], "baseline provenance")
        if not layout:
            check(f"{a['width']} × {a['height']} 视口" in last["caption"] and
                  f"交叉边对从 {x['edge_crossings']} 变为 {y['edge_crossings']}" in last["caption"] and
                  f"节点与边遮挡从 {x['node_edge_occlusion']} 变为 {y['node_edge_occlusion']}" in last["caption"],
                  "layout comparison caption")
        near(y["ink_ratio"],y["ink_pixels"]/x["ink_pixels"],"ink ratio")
        near(y["weighted_ink_ratio"],y["weighted_pixels"]/x["weighted_pixels"],"weighted ratio")
        for r in (x,y):
            near(r["ambiguity"], r["ambiguous_length"]/r["eligible_length"], "ambiguity")
        layout.append({"width": a["width"], "height": a["height"],
                       "measurements": {k: [x[k],y[k]] for k in (
                           "edge_crossings","node_overlap","node_edge_occlusion","ink_pixels",
                           "weighted_pixels","ambiguity","detour","ink_ratio","weighted_ink_ratio")}})
    report = dict(mode=manifest["mode"], real_model_calls=0, provider_cost_usd=0, snapshot=checksum,
                  selected_years=sorted(years), ordered_fingerprint=first["fingerprint"],
                  q1=stats, q2=pairs, q3=routed, layout=layout,
                  display_counts=dict(labels=sum(r["labels"] for r in (stats,pairs,routed)),
                                      tooltips=sum(r["tooltips"] for r in (stats,pairs,routed))))
    (folder / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", "utf8", newline="\n")
    print("Independent raw-data audit passed.", report["display_counts"], "Graph", first["fingerprint"])
    return report
