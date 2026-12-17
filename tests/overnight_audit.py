"""Reproduce the supplementary numerical and file checks in the run report.

Run after npm ci and npm run build. No credentials, HTTP requests or model calls.
Use --git in a full clone to check the protected bytes against the recorded base.
"""

import argparse
import base64
import gzip
import hashlib
import json
import math
import os
import re
import subprocess
import tarfile
from fractions import Fraction
from itertools import combinations, permutations, product
from pathlib import Path

from engine.compute import execute
from engine.compute.stats import cochran_armitage, newcombe, wilson
from tests.intent_audit import DATA, fingerprint, graph_audit, graph_reference, read, score_bounds
from tests.test_compute import GRAPH, network


def close(a, b):
    if not math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-12):
        raise AssertionError((a, b))


def shortest_paths(s, t, vertices, weights):
    # Try every possible number of internal vertices, starting with a direct edge.
    remaining = [v for v in vertices if v not in (s, t)]
    for k in range(len(remaining) + 1):
        winners = []
        for mid in permutations(remaining, k):
            path = (s, *mid, t)
            if all(frozenset([a, b]) in weights for a, b in zip(path, path[1:])):
                winners.append(mid)
        if winners:
            return winners
    return []


def graphs():
    vertices = range(5)
    pairs = list(combinations(vertices, 2))
    cases = 1 << len(pairs)
    for mask in range(cases):
        edges = [(a, b, 1 + (a + 2*b) % 4)
                 for i, (a, b) in enumerate(pairs) if (mask >> i) & 1]
        trial = execute(network(len(vertices), edges), GRAPH)
        assert trial.trace[1]["seed"] == 42
        rows = trial.tables["points"]
        reverse = network(len(vertices), [(b, a, w) for a, b, w in reversed(edges)])
        reverse["points"].reverse()
        assert execute(reverse, GRAPH).tables["points"][::-1] == rows
        weights = {frozenset([a, b]): w for a, b, w in edges}
        brute = [Fraction(0)] * len(vertices)
        for s, t in pairs:
            paths = shortest_paths(s, t, vertices, weights)
            assert bool(paths) == (rows[s]["component"] == rows[t]["component"])
            for path in paths:
                for v in path:
                    brute[v] += Fraction(1, len(paths))
        for v in vertices:
            close(float(brute[v] / math.comb(len(vertices) - 1, 2)), rows[v]["betweenness"])

        # Evaluate the observed partition, without assuming optimality or uniqueness.
        mass = 2 * sum(weights.values())
        if not mass:
            assert trial.trace[1]["modularity"] is None
            continue
        degree = [sum(w for link, w in weights.items() if v in link) for v in vertices]
        quality = Fraction(0)
        for v, w in product(vertices, repeat=2):
            if rows[v]["community"] == rows[w]["community"]:
                observed = weights.get(frozenset([v, w]), 0)
                quality += observed - Fraction(degree[v] * degree[w], mass)
        close(float(quality / mass), trial.trace[1]["modularity"])
    print(cases, "graphs and", cases * len(pairs), "endpoint pairs passed")


def proportions():
    bounds = {}
    for n in range(1, 101):
        for x in range(n + 1):
            bounds[x, n] = score_bounds(x, n)
            for a, b in zip(wilson(x, n), bounds[x, n], strict=True):
                close(a, b)
    small = [pair for pair in bounds if pair[1] <= 10]
    for (a, m), (b, n) in product(small, repeat=2):
        la, ha = bounds[a, m]
        lb, hb = bounds[b, n]
        p, q = a/m, b/n
        d, lo, hi = newcombe(a, m, b, n)
        close(d, q - p)
        close(lo, q - p - math.sqrt((q - lb)**2 + (ha - p)**2))
        close(hi, q - p + math.sqrt((hb - q)**2 + (p - la)**2))
    trials, scores = [4, 5, 6, 7], [1, 2, 4, 7]
    total = sum(trials)
    mean = Fraction(sum(i*j for i, j in zip(trials, scores)), total)
    count = 0
    for successes in product(*(range(n+1) for n in trials)):
        count += 1
        obs = cochran_armitage(list(zip(scores, successes, trials)))
        if sum(successes) in (0, total):
            assert obs == (None, None)
            continue
        p = Fraction(sum(successes), total)
        variance = p*(1-p)*sum(k*(s-mean)**2 for k, s in zip(trials, scores))
        z = float(sum(x*(s-mean) for x, s in zip(successes, scores))) / math.sqrt(float(variance))
        close(obs[0], z)
        close(obs[1], 1 - math.erf(abs(z) / math.sqrt(2)))
    print(len(bounds), "Wilson bounds,", len(small)**2, "Newcombe contrasts,", count, "trend cases passed")


def study(edited):
    works = json.loads(gzip.decompress(DATA.read_bytes()))
    ref = graph_reference(works, set(edited["years"]))
    values = edited["audit"]
    assert edited["calls"] == edited["tokens"] == 0
    assert len(ref["expected"]) == values["people"]
    assert len(ref["edges"]) == values["pairs"]
    assert sum(map(len, ref["edges"].values())) == values["pair_works"]
    assert len(set(ref["groups"].values())) == values["communities"]
    assert sum(ref["groups"][a] != ref["groups"][b] for a, b in ref["edges"]) == values["cross_pairs"]
    assert ref["cutoff"] == values["cutoff"]
    assert sum(not edges for edges in ref["incident"].values()) == values["isolates"]
    assert len({r["component"] for r in ref["expected"]}) == values["components"]
    close(ref["modularity"], values["modularity"])
    for key, row in zip(ref["ranked"][:5], values["bridges"], strict=True):
        assert ref["names"][key] == row["name"] and ref["other"][key] == row["other_groups"]
        close(ref["scores"][key], row["normalized"])

    print("Edited author selection matched the original gzip")


def replay(edited):
    """Recapture the just-edited UI study without modifying the parent history."""
    from engine.frame import frame, offline

    folder = Path(".local/replay-check")
    doc = read(folder / "q2.json")
    years = read(folder / "selected.json")
    assert doc["mock"] and doc["linkedFrom"] and doc["calls"] == doc["tokens"] == 0
    assert doc["fingerprint"] == edited["fingerprint"] == fingerprint(doc["tables"])
    assert years == edited["years"]
    (folder / "q2.frame").write_text(frame(doc), "utf8")
    (folder / "q2.html").write_text(offline(doc), "utf8")
    env = {k: v for k, v in os.environ.items() if not re.search(
        r"auth|key|cookie|pass(word)?|token|endpoint|secret|provider|trace|debug", k, re.I)}
    subprocess.run(["node", "tests/intent-capture.mjs", str(folder), "2"],
                   check=True, timeout=60, env=env)
    works = json.loads(gzip.decompress(DATA.read_bytes()))
    reference = graph_reference(works, set(years))
    computed = graph_audit(reference, doc, read(folder / "q2.display.json"), False)
    assert computed == edited["audit"]
    print("Linked replay matched all underlying rows,", computed["labels"], "labels and",
          computed["tooltips"], "tooltips")


def benchmark(repeated, software=False):
    archived = read(Path("docs/results/scale-benchmark.json"))
    assert archived["environment"]["viewport"] == repeated["environment"]["viewport"]
    for first, run in zip(archived["runs"], repeated["runs"], strict=True):
        for field in ("name", "nodes", "edges", "groups", "fingerprint"):
            assert first[field] == run[field]
        if software:
            assert "swiftshader" in run["backend"]["renderer"].lower() and "preflight" not in run
        for sample in (first, run):
            assert sample["firstFrameMs"] > 0 and sample["selectedAfterZoom"]["zoom"] > 1
            intervals = sample["deltasMs"]
            assert len(intervals) == sample["changedFrames"] - 1
            assert abs(sum(intervals) - sample["elapsedMs"]) < 0.01 * len(intervals)
            assert abs(1000 * len(intervals) / sample["elapsedMs"] - sample["fps"]) < 0.01
    print("Validated recorded frame intervals and graph identity for",
          "software WebGL" if software else "default WebGL")


def layouts(receipt):
    expected = read(Path("docs/results/intent-audit.json"))
    assert len(receipt) == 9
    for row in receipt:
        if row["q"] == 1:
            assert row["marks"] == len(expected["q1"]["annual"])
            continue
        data = expected["q" + str(row["q"])]
        assert row["marks"] == data["people"] + data["pairs"]
        view = next(r for r in expected["layout"] if (r["width"], r["height"]) ==
                    (row["width"], row["height"]))
        for key, pair in view["measurements"].items():
            value = pair[row["q"]-2]
            if value is not None:
                close(row[key], value)
    print("New geometry readings matched the original three-question report")


def dependencies(receipt, archives):
    package = read(Path("package.json"))
    manifest = {**package["dependencies"], **package["devDependencies"]}
    lock = read(Path("package-lock.json"))["packages"]
    seen = set()
    for entry in receipt["root_npm_archives"]:
        name = entry["name"]
        path = Path("node_modules") / name
        record = lock[path.as_posix()]
        actual = read(path / "package.json")
        assert actual["name"] == name and name not in seen
        seen.add(name)
        assert actual["version"] == manifest[name] == record["version"] == entry["version"]
        assert record["integrity"] == entry["sri"] and record["resolved"].startswith("https://registry.npmjs.org/")
        assert actual["license"] == record["license"] == entry["license"]
        notice = next(p for p in path.iterdir() if re.fullmatch(r"LICEN[CS]E(\.txt|\.md)?", p.name, re.I))
        assert hashlib.sha256(notice.read_bytes()).hexdigest() == entry["license_sha256"]
        if archives:
            filename = name.removeprefix("@").replace("/", "-") + "-" + record["version"] + ".tgz"
            file = archives / filename
            digest = base64.b64encode(hashlib.sha512(file.read_bytes()).digest()).decode("ascii")
            assert "sha512-" + digest == entry["sri"]
            with tarfile.open(file, "r:gz") as tgz:
                license_file = next(k for k in tgz.getnames() if k.split("/")[1:] == [notice.name])
                assert tgz.extractfile(license_file).read() == notice.read_bytes()
    assert seen == set(manifest)
    print(len(seen), "root packages matched installed versions, license files and lock SRI")
    if archives:
        print(len(seen), "npm archives independently verified")
    for name, expected in receipt["library_sha256"].items():
        file = Path(".local/lib") / name
        if file.exists():
            assert hashlib.sha256(file.read_bytes()).hexdigest() == expected
        else:
            print("Bundle absent, skipped", name)


def protected(data):
    scope = data["protected"]
    tree = subprocess.check_output(["git", "ls-tree", "-rz", data["baseline"], "--", *scope["scope"]])
    checksums = {}
    for row in filter(None, tree.split(b"\0")):
        fields, path = row.split(b"\t", 1)
        name = path.decode("utf8")
        raw = Path(name).read_bytes()
        blob = b"blob " + str(len(raw)).encode() + b"\0" + raw
        assert hashlib.sha1(blob).hexdigest() == fields.split()[2].decode(), name
        checksums[name] = hashlib.sha256(raw).hexdigest()
    assert len(checksums) == scope["files"]
    assert hashlib.sha256(json.dumps(checksums, sort_keys=True).encode()).hexdigest() == scope["digest"]
    print(len(checksums), "protected files identical to the recorded Git baseline")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to keep the audit assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", action="store_true", help="Compare files with the Git baseline")
    parser.add_argument("--linked", action="store_true", help="Recheck outputs of npm run test:review -- --linked")
    parser.add_argument("--archives", type=Path, help="Directory of the 15 original npm pack archives")
    args = parser.parse_args()
    report = read(Path("docs/results/overnight-checks.json"))
    graphs()
    proportions()
    study(report["edited_selection"])
    if args.linked:
        replay(report["edited_selection"])
    benchmark(report["scale_repeat"])
    for sample in report["software_webgl"]:
        benchmark(sample, software=True)
    layouts(report["layout_readback"])
    dependencies(report, args.archives)
    if args.git:
        protected(report)
