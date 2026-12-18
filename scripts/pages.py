"""Build the public, static /docs tree from a small allowlist. No site credentials."""

import argparse
from base64 import b64encode
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tarfile
from urllib.parse import urlparse
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from engine.data import checked_rows
from engine.frame import frame
from engine.serialization import dump
from engine.vis.dependencies import required
from engine.vis.retrieval import catalog

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "pages"
CACHE = ROOT / ".local/pages-cache"
DOCS = ROOT / "docs"
LOCK = json.loads((SOURCE / "lock.json").read_text("utf8"))
RUNTIME = ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip")
MODULES = (
    "__init__.py", "serialization.py", "compute/__init__.py", "compute/graph.py", "compute/stats.py",
    "vis/__init__.py", "vis/retrieval.py", "vis/profile.py", "vis/signals.yaml", "files/__init__.py",
    "files/analysis.py", "files/assisted.py", "files/encoding.py", "files/store.py", "files/planner.py", "files/methods.yaml",
    "files/profile.py", "files/measures.py", "files/reader.py",
)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sri(data, algo="sha256"):
    return algo + "-" + b64encode(hashlib.new(algo, data).digest()).decode()


def fetch_asset(record, host, online):
    url = record["url"]
    path = CACHE / record["file"]
    check(path.parent == CACHE and urlparse(url).scheme == "https" and urlparse(url).netloc == host, "Invalid source")
    if path.is_file() and not path.is_symlink():
        data = path.read_bytes()
    else:
        check(online and not path.is_symlink(), f"Missing {path.name}. Run npm run pages:prepare first.")
        with urlopen(url, timeout=60) as response:
            check(response.geturl() == url, "Unexpected redirect")
            data = response.read(24 * 1024**2)
    ok = (sri(data, "sha512") == record["integrity"]) if "integrity" in record else sha(data) == record["sha256"]
    check(ok, f"Integrity mismatch for {path.name}")
    if not path.exists():
        path.write_bytes(data)
    return data


def runtime(online):
    spec = LOCK["runtime"]
    raw = fetch_asset(spec, "registry.npmjs.org", online)
    declared = json.loads((SOURCE / "package.json").read_text("utf8"))
    with tarfile.open(fileobj=BytesIO(raw), mode="r:gz") as package:
        meta = json.load(package.extractfile("package/package.json"))
        check(meta["name"] == "pyodide" and meta["version"] == declared["dependencies"]["pyodide"] == spec["version"]
              and meta["license"] == spec["license"] == "MPL-2.0", "Unapproved runtime")
        files = {"runtime/" + n: package.extractfile("package/" + n).read() for n in RUNTIME}
    notices = ["ScholarLens · Browser runtime notices", "Pyodide is distributed unmodified under MPL 2.0.",
               "Corresponding source: https://github.com/pyodide/pyodide/tree/" + meta["version"],
               "Additional notices for the UI, D3 and Plot: ../third-party.md"]
    for name, item in LOCK["notices"].items():
        text = fetch_asset(item, "raw.githubusercontent.com", online).decode("utf8")
        check(len(text) > 1000 and "license" in text.lower(), "Unexpected license content")
        notices += [name + " · " + item["url"], text]
    return files, notices


def modules(online, notices):
    pinned = (ROOT / "requirements.txt").read_text("utf8").splitlines()
    contents = {"engine/" + name: (ROOT / "engine" / name).read_bytes() for name in MODULES}
    for name, item in LOCK["wheels"].items():
        check(f"{name}=={item['version']}" in pinned, "Browser and server pins differ")
        wheel = fetch_asset(item, "files.pythonhosted.org", online)
        with ZipFile(BytesIO(wheel)) as package:
            licenses = [p for p in package.namelist() if ".dist-info/" in p and
                        re.fullmatch(r"LICEN[SC]E(?:\.\w+)?", Path(p).name)]
            check(licenses and item["license"] in ("MIT", "PSFL", "BSD", "BSD-3-Clause"), "Missing wheel license")
            notices += [name + " " + item["version"] + " · " + item["license"], item["url"]]
            for path in sorted(licenses):
                notices.append(package.read(path).decode("utf8"))
            for path in package.namelist():
                if (not path.startswith(name.replace("-", "_") + "/") or
                        not path.endswith(".py") or "tests" in path.split("/")):
                    continue
                check(re.fullmatch(r"[\w./-]+", path) and not path.startswith("/") and
                      ".." not in path and path not in contents, "Unexpected wheel member")
                contents[path] = package.read(path)
    libs = required(None)
    cards = [c.model_dump() for c in catalog().values() if all(l.package in libs for l in c.libraries)]
    check(all(c["renderer"] == "svg" for c in cards if c["parameters"].get("local")), "Unsupported local renderer")
    contents["catalog.json"] = dump(dict(cards=cards, libraries={n: r["version"] for n, r in libs.items()})).encode()
    contents["bridge.py"] = (SOURCE / "bridge.py").read_bytes()
    buf = BytesIO()
    with ZipFile(buf, "w") as bundle:
        for path, data in sorted(contents.items()):
            info = ZipInfo(path)
            info.create_system = 0
            bundle.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return buf.getvalue()


def figure():
    # Reuse the validated host. Keep both executable scripts byte-invariant across
    # uploads. Each srcdoc receives one inert JSON data block with '<' escaped.
    body = frame(dict(code=(ROOT / "engine/files/render.js").read_text("utf8"), tables=None))
    nonce = re.search(r"script-src 'nonce-([^']+)'", body)[1]
    body = body.replace(f" nonce='{nonce}'", "")
    start = body.index("const token=")
    end = body.index("const send=", start)
    aliases = dump([s["alias"] for s in required(None).values()])
    body = (body[:start] + "const {token,source,grammar,relation,verify}=JSON.parse("
            "document.getElementById('sl-data').textContent);\n"
            f"const aliases={aliases},tree=null,required=null;\n" + (SOURCE / "checks.js").read_text("utf8")
            + "\n" + body[end:])
    # A just-attached sandbox may start with a 0 x 0 viewport. The host's
    # existing resize handler will draw when it has a real layout box.
    check(body.count("function draw(){") == 1, "Review browser frame initialization")
    body = body.replace("function draw(){", "function draw(){\n if(!innerWidth||!innerHeight)return;")
    marker = "send('ready',required?"
    check(body.count(marker) == 1, "The frame host changed. Review the browser verifier.")
    body = body.replace(marker, "if(verify){send('ready',inspectFrame());return}\n  " + marker)
    body = body.replace("<body>", '<body><script id="sl-data" type="application/json">__SL_FRAME_VALUES__</script>')
    blocks = re.findall("<script>(.*?)</script>", body, re.S)
    check(len(blocks) == 2 and body.count("__SL_FRAME_VALUES__") == 1, "Expected two trusted scripts")
    hashes = " ".join("'" + sri(s.encode()) + "'" for s in blocks)
    return body.replace(f"'nonce-{nonce}'", hashes), hashes


def examples():
    from tests.file_examples import public_examples
    public = public_examples()
    # Exactly three public sources. Never copy a directory of user inputs.
    names = ("penguins.csv", "atmosphere.xlsx", "club.json")
    return {"examples/" + name: public[name] for name in names}


def previews():
    """Small drawings of public example inputs, separate from live calculations."""
    import csv
    import networkx as nx
    root = ROOT / "tests/fixtures/files"
    with (root / "penguins.csv").open(encoding="utf8") as f:
        points = [(float(r["bill_length_mm"]), float(r["bill_depth_mm"]), r["species"])
                  for r in csv.DictReader(f) if r["bill_length_mm"] != "NA" and r["bill_depth_mm"] != "NA"]
    with (root / "co2-annmean-mlo.csv").open(encoding="utf8") as f:
        values = [float(r["Mean"]) for r in csv.DictReader(f)]
    graph = nx.karate_club_graph()
    return dict(points=points, values=values, edges=list(graph.edges()),
                vertices=[(graph.degree(n), graph.nodes[n]["club"]) for n in graph])


def assets(online):
    CACHE.mkdir(exist_ok=True, parents=True)
    files, notices = runtime(online)
    files["engine.zip"] = modules(online, notices)
    files["NOTICE.txt"] = "\n\n".join(notices).strip().encode() + b"\n"
    config = dict(digest=sha(files["engine.zip"]), version=LOCK["runtime"]["version"])
    worker = (SOURCE / "worker.js").read_text("utf8").replace("__ASSETS__", dump(config))
    files["worker.js"] = worker.encode()
    template, hashes = figure()
    files.update(examples())
    return files, template, hashes


def comparison(before, after, turn):
    """Present measurements from matching immutable archives at the same sizes."""
    file = DOCS / "results" / "v4-geometry.json"
    report = json.loads(file.read_bytes())
    check(report["same_cohort_by_id"] and (report["before"], report["after"]) == (before.name, after.name),
          "Wrong comparison source")

    def snapshot(folder):
        meta = folder / "manifest.json"
        group = report["versions"][folder.name]
        check(group["manifest_sha256"] == sha(meta.read_bytes()), "Stale geometry")
        image = folder / f"q{turn}.png"
        digest = json.loads(meta.read_bytes())["files"][image.name]
        check(not image.is_symlink() and sha(image.read_bytes()) == digest, "Mismatched comparison image")
        url = "./" + image.relative_to(DOCS).as_posix() + "?v=" + digest[:16]
        views = {}
        for view in group["views"]:
            if view["q"] != turn:
                continue
            size = view["width"], view["height"]
            check(size not in views and 0 <= view["component_share"] <= 1, "Invalid layout record")
            views[size] = dict(width=size[0], height=size[1], share=view["component_share"],
                               names=len(view["direct_names"]), scroll=view["horizontal_scroll_px"],
                               crossings=view["edge_crossings"], occlusions=view["node_edge_occlusion"],
                               labelEdges=view["label_edge_occlusion"], ambiguity=view["ambiguity"])
        return url, views

    old_image, old = snapshot(before)
    new_image, new = snapshot(after)
    check(old.keys() == new.keys() and len(new) == 3, "Mismatched comparison sizes")
    return dict(turn=turn, before=old_image, after=new_image,
                source="./" + file.relative_to(DOCS).as_posix() + "?v=" + sha(file.read_bytes())[:16],
                views=[dict(before=old[k], after=new[k]) for k in new])


def recording():
    path = "v4-20261218"
    folder = DOCS / "agent-runs" / path
    manifest = json.loads((folder / "manifest.json").read_bytes())
    check(manifest["mode"] == "recorded live", "Unexpected session source")
    turns = manifest["turns"]
    check(turns and turns == list(range(1, len(turns) + 1)), "Unexpected turn order")
    needed = {"attempts.json", "receipts.json"} | {
        f"q{n}.{ext}" for n in turns for ext in ("json", "audit.json", "html", "embed.html")
    }
    check(needed <= manifest["files"].keys(), "Missing replay asset")
    for name, digest in manifest["files"].items():
        f = folder / name
        check(f.parent == folder and not f.is_symlink() and sha(f.read_bytes()) == digest,
              "Unexpected recording asset")
    # Each explanation is bound to a specific program and independently
    # recomputed summary. No translated text is injected into the frame.
    guides = {}
    for language in ("en", "zh"):
        filename = SOURCE / f"recording.{language}.json"
        notes = json.loads(filename.read_bytes())
        check(len(notes) == len(turns), "Missing guide")
        for turn, note in zip(turns, notes, strict=True):
            audit = json.loads((folder / f"q{turn}.audit.json").read_bytes())
            check(audit["passed"] and audit["turn"] == turn
                  and audit["study_sha256"] == manifest["files"][f"q{turn}.json"] == note["study_sha256"],
                  "Recording, audit and translation must agree")
            note["reading"] = note["reading"].format_map(audit["summary"])
        guides[language] = notes
    ref = manifest["inherited"]
    old = folder.parent / ref["release"]
    check(old.parent == folder.parent and not old.is_symlink() and
          sha((old / "manifest.json").read_bytes()) == ref["manifest_sha256"], "Unverified parent")
    archived = json.loads((old / "manifest.json").read_bytes())["files"]
    for name in ("q1.json", "q1.audit.json", "q1.embed.html", "q1.html", "attempts.json", "receipts.json"):
        check(sha((old / name).read_bytes()) == archived[name], "Source archive changed")
        if name.startswith("q1."):
            check(archived[name] == manifest["files"][name], "Inherited figure changed")
    prior = [a for a in json.loads((old / "attempts.json").read_bytes()) if a["turn"] == ref["turn"]]
    attempts = json.loads((folder / "attempts.json").read_bytes())
    check(not any(a["turn"] == ref["turn"] for a in attempts), "Inherited calls counted again")
    pairs = {}
    prior_turns = {}
    for turn in turns:
        doc = json.loads((folder / f"q{turn}.json").read_bytes())
        parent = prior_turns.get(doc.get("parent"))
        if parent is not None:
            previous, base = parent
            if (doc["snapshot"] == base["snapshot"] and doc["fingerprint"] == base["fingerprint"]
                    and doc["tables"] == base["tables"]):
                pairs[str(turn)] = previous
        prior_turns[doc["id"]] = turn, doc
    return dict(manifest, path=path, pairs=pairs, notes=guides["en"], chinese=guides["zh"], attempts=attempts,
                parent_attempts=prior, parent_receipts=archived["receipts.json"],
                proof=comparison(old, folder, 2))


def recorded_selection(parent, child):
    """Offer only selections that the recorded follow-up actually received."""
    selected = child.get("selection") or {}
    if not selected:
        return {}
    check(parent is not None and child.get("parent") == parent["id"], "Unexpected selection parent")
    rows = checked_rows(parent["tables"], selected)
    check(all(name in parent["checks"]["byTable"] and len(data) == len(selected[name])
              for name, data in rows.items()), "Unmarked or duplicate selection")
    return {name: selected[name] for name in rows}


def verified_recording():
    """Only expose successful artifacts whose digests match the audited evidence."""
    edition = "v5-20261219"
    root = DOCS / "verified" / edition
    source = ROOT / "runs" / edition
    published = json.loads((root / "manifest.json").read_bytes())
    proof = json.loads((source / "manifest.json").read_bytes())
    evidence = proof.pop("evidence")
    check(proof == published and proof["edition"] == edition, "Changed session metadata")
    check(proof["mode"] == "recorded live" and proof["turns"], "Missing live records")
    for name, digest in published["files"].items():
        check(re.fullmatch(r"q[1-9][0-9]*\.(?:audit\.json|json|embed\.html|html)", name), "Unexpected asset")
        path = root / name
        check(not path.is_symlink() and sha(path.read_bytes()) == digest, "Mismatched live asset")
        if name.endswith(".json"):
            check(evidence.get(name) == digest == sha((source/name).read_bytes()), "Stale runtime record")
    turns = {}
    for i,entry in enumerate(proof["turns"],1):
        check(i == entry["turn"], "Invalid record order")
        record = json.loads((root / f"q{i}.json").read_bytes())
        audit = json.loads((root / f"q{i}.audit.json").read_bytes())
        check(record["id"] == entry["id"] and record["title"] == entry["title"]
              and record["question"] == entry["question"] and not record.get("mock")
              and record["gate"]["status"] in {"pass","soft_optimize"}
              and not record["gate"]["failures"] and audit["passed"]
              and audit["study_sha256"] == published["files"][f"q{i}.json"], "Unverified study")
        if entry["pair"]:
            base = turns[entry["pair"]]
            check(record["parent"] == base["id"] and record["snapshot"] == base["snapshot"]
                  and record["fingerprint"] == base["fingerprint"] and record["tables"] == base["tables"],
                  "Changed comparison data")
        turns[i] = record
    # This creates display metadata only. The signed-off manifests stay byte-identical.
    index = [{**entry, "model": turns[i]["model"],
              "usedSelection": recorded_selection(turns.get(i-1), turns[i])}
             for i, entry in enumerate(published["turns"], 1)]
    return {**published, "turns": index}


def build(online=False, check_only=False):
    files, template, hashes = assets(online)
    session = recording()
    allowed = {session["files"][f"q{n}.embed.html"]: "wrapped" for n in session["turns"]}
    session["current"] = verified_recording()
    allowed.update({digest: "frame" for name,digest in session["current"]["files"].items() if name.endswith(".embed.html")})
    bridge = (SOURCE / "linked.html").read_text("utf8")
    check(bridge.count("__PUBLISHED_EMBEDS__") == 1, "Invalid replay bridge")
    files["linked.html"] = bridge.replace("__PUBLISHED_EMBEDS__", dump(allowed)).encode()
    session["bridge"] = sha(files["linked.html"])[:16]
    options = dict(recording=session, previews=previews(), frame=template, worker=sha(files["worker.js"])[:16], hashes=hashes)
    command = ["node", "scripts/pages.mjs"]
    compiled = subprocess.run(command, cwd=ROOT, input=dump(options).encode(), stdout=subprocess.PIPE, check=True)
    from base64 import b64decode
    web = {k: b64decode(v) for k, v in json.loads(compiled.stdout).items()}
    index = web.pop("index.html")
    files.update(web)
    files["manifest.json"] = (json.dumps({n: {"bytes": len(b), "sha256": sha(b)}
                                          for n, b in sorted(files.items())}, indent=2) + "\n").encode()
    out = {"browser/" + name: data for name, data in files.items()}
    out.update({"index.html": index, ".nojekyll": b""})
    for name, data in out.items():
        dest = DOCS / name
        check(dest.resolve().is_relative_to(DOCS.resolve()) and not dest.is_symlink(), "Invalid output path")
        if dest.is_file() and dest.read_bytes() == data:
            continue
        check(not check_only, f"Stale Pages output: {name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    actual = {p.relative_to(DOCS).as_posix() for p in (DOCS / "browser").rglob("*") if p.is_file()}
    check(actual == {"browser/" + n for n in files}, "Unexpected files in docs/browser")
    print(f"Verified {len(out)} Pages files, {sum(map(len, out.values())):,} bytes. Engine {sha(files['engine.zip'])[:16]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--online", action="store_true", help="Fetch missing, pinned sources only")
    parser.add_argument("--check", action="store_true", help="Require byte-identical published assets")
    args = parser.parse_args()
    build(args.online, args.check)
