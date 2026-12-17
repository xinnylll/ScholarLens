"""Reference computations over the original gzip, with no SQLite or model."""

import argparse

import gzip, json, re, hashlib
from pathlib import Path
from collections import defaultdict, Counter
from itertools import combinations
from statistics import mean


def record(name):
    return json.loads(Path("evidence/" + name + ".json").read_text("utf8"))


def legacy():
    raw = Path("data/works.json.gz").read_bytes()
    works = json.loads(gzip.decompress(raw))
    year = record("gallery/years")
    force = record("gallery/network")
    radial = record("gallery/bundle")
    assert (
        hashlib.sha256(raw).hexdigest() == force["snapshot"] == year["snapshot"] == radial["snapshot"]
    )
    assert len(set(r[0] for r in works)) == len(works)
    counts = Counter()
    known = Counter()
    authors = defaultdict(set)
    inst = defaultdict(lambda: defaultdict(set))
    names = {}
    topics = defaultdict(list)
    papers = {}
    for wid, title, y, doi, cites, topic, people, refs in works:
        counts[y] += 1
        papers[wid] = (title, y)
        if y == 2024 and len(people) >= 5 and topic:
            topics[topic].append(cites)
        places = set()
        for aid, label, aff in people:
            if aid:
                authors[aid].add(wid)
            for iid, iname, country in aff:
                places.add(iid)
                inst[aid][iid].add(wid)
                names[iid] = iname
        known[y] += int(len(places) > 1)
    for row in year["tables"]["collab_share"]:
        y = row["year"]
        assert counts[y] == row["total_papers"] and known[y] == row["multi_inst_count"]
        assert abs(row["share_pct"] - known[y] * 100 / counts[y]) < 1e-8
        print(y, known[y], counts[y], round(row["share_pct"], 2))
    assert force["tables"] == radial["tables"] and force["fingerprint"] == radial["fingerprint"]
    nodes = force["tables"]["top_authors"]
    links = force["tables"]["coauthor_links"]
    top = sorted(authors, key=lambda a: (-len(authors[a]), a))[:42]
    assert [n["author_id"] for n in nodes] == top
    home = {}
    for n in nodes:
        a = n["author_id"]
        home[a] = names.get(min(inst[a], key=lambda i: (-len(inst[a][i]), i), default=None), "Unknown")
        assert home[a] == n["primary_institution"] and n["paper_count"] == len(authors[a])
    edges = {
        (a, b): authors[a] & authors[b]
        for a, b in combinations(sorted(top), 2)
        if authors[a] & authors[b]
    }
    assert len(links) == len(edges) == len({(l["source_id"], l["target_id"]) for l in links})
    for e in links:
        ids = edges[e["source_id"], e["target_id"]]
        assert e["weight"] == len(ids) and set(json.loads(e["paper_ids"])) == ids
    cross = [(a, b) for a, b in edges if home[a] != home[b]]
    print(
        "Network",
        len(nodes),
        "authors",
        len(set(home.values())),
        "homes",
        len(edges),
        "pairs",
        len(cross),
        "cross-home",
        sum(len(v) for v in edges.values()),
        "pair-paper incidences",
    )
    print("Isolates", len(set(top) - {a for pair in edges for a in pair}))
    for i in [0, 2, 3]:
        a, b = links[i]["source_id"], links[i]["target_id"]
        print(
            "Link",
            i,
            home[a],
            home[b],
            len(edges[a, b]),
            sorted(Counter(papers[p][1] for p in edges[a, b]).items()),
        )
    assert record("extra/matrix")["tables"] == force["tables"]
    scope = record("extra/scope")["tables"]["topic_stats"]
    assert sorted(map(len, topics.values()), reverse=True)[:5] == [r["paper_count"] for r in scope]
    for r in scope:
        v = topics[r["topic"]]
        assert len(v) == r["paper_count"] and abs(mean(v) - r["mean_citations"]) < 1e-8
    print("Additional query", scope)

    for case, i in [("detail", 2), ("linked", 3)]:
        doc = record("extra/" + case)
        e = links[i]
        expected = edges[e["source_id"], e["target_id"]]
        rows = doc["tables"]["shared_papers"]
        assert doc["selection"] == {"coauthor_links": [i]} and {r["paper_id"] for r in rows} == expected
        assert all(papers[r["paper_id"]] == (r["title"], r["year"]) for r in rows)
        assert Counter(papers[p][1] for p in expected) == {
            r["year"]: r["paper_count"] for r in doc["tables"]["year_counts"]
        }
        print(case, len(expected), "papers match the snapshot")
    assert record("extra/linked")["calls"] == 0
    assert record("extra/linked")["linkedFrom"] == record("extra/detail")["id"]
    assert record("extra/linked")["queries"] == record("extra/detail")["queries"]
    assert record("extra/linked")["code"] == record("extra/detail")["code"]
    print("All independently checked results match.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-archive", type=Path, help="Independently audit a public recorded study offline")
    parser.add_argument("--intent", nargs="?", const="latest", help="Audit a mock study folder")
    parser.add_argument("--geometry", action="store_true",
                        help="Reopen the archived frames and independently recompute visible layout metrics")
    options = parser.parse_args()
    if options.geometry and options.intent is None and options.live_archive is None:
        parser.error("--geometry requires an archive or mock study")
    if options.live_archive is not None:
        if options.intent is not None:
            parser.error("Choose a single study to audit")
        manifest = json.loads((options.live_archive / "manifest.json").read_bytes())
        if manifest.get("protocol") == "followup-1":
            from tests.revision_audit import public_audit
        else:
            from tests.live_audit import public_audit
        public_audit(options.live_archive)
        if options.geometry:
            from tests.live_audit import rendered_geometry
            rendered_geometry(options.live_archive)
    elif options.intent is None:
        legacy()
    else:
        from tests.intent_audit import audit

        if options.intent == "latest":
            home = Path(".local/intent")
            name = json.loads((home / "latest-mock.json").read_text("utf8"))["directory"]
            if not re.fullmatch(r"mock-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}", name):
                raise ValueError("Invalid study directory")
            folder = home / name
        else:
            folder = Path(options.intent)
        audit(folder)
        if options.geometry:
            from tests.layout_reference import audit_layout

            audit_layout(folder)
