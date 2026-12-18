"""Freeze reviewed v5 records without regenerating model outputs or accessing a provider."""

from hashlib import sha256
import argparse
import json
from pathlib import Path
import re
from statistics import median

from tests.contract_audit import audit
from tests.intent_audit import read, check

ROOT = Path(__file__).resolve().parents[1]
EDITION = "v5-20261219"
PRIVATE = ROOT / ".local" / "intent" / "live-contracts-20261219"
RECORDS = ROOT / "runs" / EDITION
SITE = ROOT / "docs" / "verified" / EDITION
REDACT = re.compile(rb"(?i)\bbearer\s+\S{10,}|\bsk-[a-z0-9_-]{16,}|authorization\s*:|gh[pousr]_[a-zA-Z0-9]{20,}")


def digest(value):
    return sha256(value).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def timings(records):
    """Medians over measured stages of accepted turns. A reused step is absent."""
    rows = [read(records / f"q{i}.json")["elapsed_ms"] for i in range(1,4)]
    result = {}
    for key in sorted(set().union(*(r.keys() for r in rows))):
        times = [row[key] for row in rows if key in row]
        result[key] = {"n":len(times), "median_ms":round(median(times), 3)}
    return result


def verify(records=RECORDS, web=SITE):
    """Verify a fresh clone without .local, browser access or provider credentials."""
    release = read(records/"manifest.json")
    evidence = release.pop("evidence")
    check(release == read(web/"manifest.json") and release["edition"] == EDITION, "matching manifests")
    for directory, files in ((records,evidence),(web,release["files"])):
        for name, expected in files.items():
            path = directory/name
            check(not path.is_symlink() and path.resolve().is_relative_to(directory.resolve()), "archive path")
            check(digest(path.read_bytes()) == expected, "digest of "+name)
        existing = {f.relative_to(directory).as_posix() for f in directory.rglob("*") if f.is_file()}
        check(set(files) == existing - {"manifest.json","README.md"}, "unlisted or missing evidence")
    receipts = [read(f) for f in sorted((records/"receipts").glob("*.json"), key=lambda p:int(p.stem))]
    check([e["ordinal"] for e in receipts] == list(range(1,release["requests"]+1)), "request ordinals")
    check(sum(r.get("usage",{}).get("total_tokens",0) for r in receipts) == release["reported_tokens"], "usage total")
    check(sum("total_tokens" not in r.get("usage",{}) for r in receipts) == release["unknown_usage"], "unreported usage")
    attempts = [read(f) for f in sorted(records.glob("q*-attempt-*/attempt.json"))]
    check(len(attempts) == release["attempts"] == len({t["run_id"] for t in attempts}), "attempt count")
    check(sum(t["calls"] for t in attempts) == len(receipts), "all failed calls counted")
    for t in attempts:
        folder = records / f"q{t['turn']}-attempt-{t['attempt']}"
        calls = [r for r in receipts if r["run_id"] == t["run_id"]]
        check(t["calls"] == len(calls) and t["tokens"] == sum(r.get("usage",{}).get("total_tokens",0)
                                                              for r in calls), "attempt metering")
        outputs = read(folder / "functions.json")
        valid = [r for r in calls if r.get("function") and r.get("content_sha256")]
        check(len(outputs) == len(valid), "retained function argument count")
        for fn, inv in zip(outputs,valid,strict=True):
            check(fn["function"] == inv["function"] and fn["ordinal"] == inv["ordinal"]
                  and fn["role"] == inv["role"] and digest(fn["arguments"].strip().encode()) == inv["content_sha256"],
                  "function argument integrity")
        if t["status"] == "failed":
            check(t["reason"] and read(folder/"events.json"), "failure retained")
            check(sum(event["node"]=="Repair" for event in read(folder/"trace.json")) == t["repairs"] <= 3,
                  "failure repair trail")
    check([s["turn"] for s in release["turns"]] == [1,2,3], "complete sequence")
    for item in release["turns"]:
        n = item["turn"]
        doc = read(records/f"q{n}.json")
        for ext in ("json","audit.json"):
            check(evidence[f"q{n}.{ext}"] == release["files"][f"q{n}.{ext}"], "same result on Pages")
        check(item["id"] == doc["id"] and item["question"] == doc["question"] and item["title"] == doc["title"],
              "actual question and title")
        check(audit(records, n, item["attempt"]) == read(records/f"q{n}.audit.json"), "recomputed report")
    check(release["turns"][-1]["pair"] == 2, "comparison lineage")
    check(release["timing"] == timings(records), "timings")
    check(read(records/"probe/q1-attempt-1/summary.json")["tokens"]
          == read(records/"probe/receipts/01.json")["usage"]["total_tokens"], "separate capability check")
    return release


def publish(local, probe, records, web, *, check_only):
    archive, assets = {}, {}
    items = []
    for path in sorted(local.glob("q*-attempt-*/attempt.json")):
        info = read(path)
        folder = path.parent
        prefix = folder.name + "/"
        items.append(info)
        for file in ("attempt.json", "functions.json"):
            archive[prefix+file] = (folder / file).read_bytes()
        if info["status"] != "rendered" or info["attempt"] != read(local / f"q{info['turn']}.audit.json")["attempt"]:
            for file in ("trace.json", "events.json"):
                archive[prefix+file] = (folder / file).read_bytes()
    invoices = [read(f) for f in sorted((local / "receipts").glob("*.json"), key=lambda p:int(p.stem))]
    check(sum(i["calls"] for i in items) == len(invoices), "meter/attempt mismatch")
    for item in invoices:
        archive["receipts/%02d.json" % item["ordinal"]] = encode(item)
    for rel in ("receipts/01.json", "q1-attempt-1/summary.json"):
        archive["probe/" + rel] = (probe / rel).read_bytes()
    sessions, previous = [], {}
    for turn in (1,2,3):
        key = f"q{turn}"
        report = read(local / (key+".audit.json"))
        n = report["attempt"]
        folder = local / f"{key}-attempt-{n}"
        check(audit(local, turn, n) == report, "accepted audit changed")
        check((folder / "result.json").read_bytes() == (local / (key+".json")).read_bytes(), "accepted data")
        data = read(folder / "result.json")
        for ext in ("json","audit.json"):
            archive[f"{key}.{ext}"] = (local / f"{key}.{ext}").read_bytes()
        archive[folder.name + "/display.json"] = (folder / "display.json").read_bytes()
        assets[key+".json"] = archive[key+".json"]
        assets[key+".audit.json"] = archive[key+".audit.json"]
        assets[key+".embed.html"] = (folder / "frame.html").read_bytes()
        assets[key+".html"] = (folder / "interactive.html").read_bytes()
        archive[f"figures/{key}.png"] = (folder / "figure.png").read_bytes()
        if (folder / "selection.png").exists():
            archive[f"figures/{key}-selection.png"] = (folder / "selection.png").read_bytes()
        pair = previous.get(data.get("parent"))
        same = pair and pair[1]["tables"] == data["tables"] and pair[1]["fingerprint"] == data["fingerprint"]
        sessions.append(dict(turn=turn, id=data["id"], attempt=n, question=data["question"],
                             title=data["title"], pair=pair[0] if same else None))
        previous[data["id"]] = (turn,data)
    manifest = dict(edition=EDITION, mode="recorded live", turns=sessions,
                    requests=len(invoices), reported_tokens=sum(r.get("usage",{}).get("total_tokens",0) for r in invoices),
                    unknown_usage=sum("total_tokens" not in r.get("usage",{}) for r in invoices),
                    attempts=len(items), timing=timings(local), cost_usd=None, files={name:digest(data) for name,data in assets.items()})
    assets["manifest.json"] = encode(manifest)
    archive["manifest.json"] = encode({**manifest,"evidence":{n:digest(b) for n,b in sorted(archive.items())}})
    for destination, content in [(records,archive),(web,assets)]:
        for name, raw in content.items():
            target = destination / name
            check(target.resolve().is_relative_to(destination.resolve()) and not target.is_symlink(), "destination")
            check(name.endswith(".png") or not REDACT.search(raw), "sensitive release data")
            if not check_only and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as out:
                    out.write(raw)
            check(target.read_bytes()==raw, "release file changed: "+name)
    print(f"{len(archive)} evidence files, {len(assets)} web files")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    opt = cli.parse_args()
    if opt.write:
        publish(PRIVATE, ROOT/".local/contract-study/probe", RECORDS, SITE, check_only=False)
    print(verify()["timing"])
