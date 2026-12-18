"""Offline paired evaluation. Compute references without ScholarLens queries or model requests."""

import argparse
from collections import Counter, defaultdict
import gzip
import json
from statistics import median

from engine.data import META, ROOT
from scripts.intent_live import digest, read
from scripts.paired import DIRECT, EDITION, HOME, MODEL, REPEAT, TASKS, protocol
from scripts.release_contract import REDACT, encode
from tests.function_audit import verify_functions
from tests.intent_audit import DATA, check

PUBLIC = ROOT/"runs"/EDITION
VIEWS = {(900,560),(390,844),(1440,900)}


def references():
    raw = DATA.read_bytes()
    check(digest(raw)==META["sha256"], "input snapshot")
    works = json.loads(gzip.decompress(raw))
    years = {item[0]:item[2] for item in works}
    topics, solo, incoming, volumes = Counter(), Counter(), Counter(), Counter()
    active, places = defaultdict(set), defaultdict(set)
    for pid, _, year, _, _, topic, people, refs in works:
        if len(people)==1:
            solo[year] += 1
        if year in (2020,2023) and topic and topic.strip():
            topics[topic] += 1
        if year==2024:
            incoming.update(years[k] for k in set(refs) if k in years)
        volumes[min(4,len(set(refs))//25)*25] += 1
        for person, _, memberships in people:
            if not person:
                continue
            active[person].add(year)
            if year >= 2021:
                for org,_,country in memberships:
                    if org and country and country.strip():
                        places[country].add(pid)

    def leaders(counts):
        return dict(sorted(counts.items(), key=lambda p:(-p[1], p[0]))[:8])

    results = dict(solo=solo, topics=leaders(topics),
                   countries=leaders({k:len(v) for k,v in places.items()}),
                   internal=incoming, bibliography=volumes, careers=Counter(map(len,active.values())))
    return {k:{str(name):value for name,value in counts.items()} for k,counts in results.items()}


def matches(rows, expected):
    if not isinstance(rows,list) or len(rows)!=len(expected):
        return False
    keys = set()
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"bucket","value"}:
            return False
        key, value = row["bucket"], row["value"]
        if isinstance(key,float) and key.is_integer():
            key = int(key)
        key = str(key)
        if key not in expected or key in keys or type(value) not in (float,int) or value!=expected[key]:
            return False
        keys.add(key)
    return True


def signal(doc, expected):
    """The same predicates apply to both conditions. Empty results always fail."""
    n = len(expected)
    returned = bool(doc)
    values = matches(doc.get("tables",{}).get("answer"),expected)
    gate = doc.get("gate",{})
    delivered = gate.get("status") in {"pass","soft_optimize"} and gate.get("failures")==[]
    targets = doc.get("contract",{}).get("targets",[])
    marks = len(targets)==1 and targets[0]["table"]=="answer" and targets[0]["count"]==n
    views = doc.get("checks",{}).get("views",[])
    coverage = len(views)==3 and {(v["width"], v["height"]) for v in views}==VIEWS
    behavior = coverage and all(all(view.get(k) is True for k in ("tooltip","select","keyboard_select"))
                                for view in views)
    encoding = coverage and marks
    for view in views:
        bindings = [b for b in view.get("bindings",[]) if b["table"]=="answer"]
        coverage &= (len(bindings)==1 and view.get("visible")==n
                     and all(bindings[0].get(k)==n for k in ("covered","visible","total")))
        encoding &= any(test["table"]=="answer" and test["field"]=="value" and test.get("ok") is True
                        and targets and targets[0].get("channels",{}).get(test["channel"])=="value"
                        for test in view.get("encodings",[]))
    flags = dict(returned=returned, exact=values, gate=delivered, coverage=coverage,
                 encoding=encoding, interaction=behavior)
    return {**flags,"pass":all(flags.values())}


def receipts(folder, meta, doc):
    direct = meta["mode"]=="direct"
    entries = [read(p) for p in sorted((folder/"receipts").glob("*.json"))]
    responses = read(folder/"responses.json")
    check(meta["calls"]==len(entries) and 0 < len(entries) <= (1 if direct else 9), "trial request ceiling")
    for ordinal, item in enumerate(entries,1):
        check(item["ordinal"]==ordinal and item["run_id"]==meta["run_id"] and item["attempt"]==1
              and item["turn"]==meta["number"] and item["requested_model"]==MODEL
              and item["transport"]=="stream" and item["temperature"]==0.15, "metered request")
        if item.get("http")==200:
            check(item.get("returned_model")==MODEL, "provider model label")
    by_index = {e["ordinal"]:e for e in entries if e.get("content_sha256")}
    check(len(by_index)==len(responses), "returned contents")
    for item in responses:
        receipt = by_index[item["ordinal"]]
        content = item["content"] if direct else item["arguments"]
        check(receipt["role"]==item["role"] and digest(content.strip())==receipt["content_sha256"], "response bytes")
    if doc:
        check(doc["id"]==meta["run_id"] and doc["question"]==meta["question"]
              and doc["snapshot"]==META["sha256"] and doc["calls"]==len(entries), "trial identity")
        if direct:
            # The application removes an optional outer Markdown fence before JSON decoding.
            source = responses[0]["content"].strip()
            if source.startswith(("```", "~~~")):
                source = source.split("\n",1)[1].rstrip()[:-3].strip()
            payload = json.loads(source)
            check(payload["sql"]==doc["queries"]["answer"] and payload["code"]==doc["code"]
                  and payload["channels"]==doc["design"]["marks"][0]["channels"], "direct source")
        else:
            check(not doc["parent"] and not doc["selection"] and not doc.get("mock"), "new question")
            verify_functions(doc,entries,responses)
    return entries


def report(home):
    answers = references()
    rows = []
    for number, case, question, mode in protocol():
        folder = home/case["id"]/mode
        meta = read(folder/"attempt.json")
        check(meta["number"]==number and meta["case"]==case["id"] and meta["mode"]==mode
              and meta["question"]==question and meta["model"]==MODEL and meta["snapshot"]==META["sha256"]
              and meta["tasks_sha256"]==digest(TASKS.read_bytes()) and meta["direct_sha256"]==digest(DIRECT.read_bytes()),
              "predeclared question and direct prompt")
        doc = read(folder/"result.json") if (folder/"result.json").exists() else {}
        check(meta["status"]==("returned" if doc else "failed"), "terminal status")
        entries = receipts(folder,meta,doc)
        score = signal(doc,answers[case["id"]])
        rows.append(dict(case=case["id"],mode=mode,score=score,wall_s=meta["wall_s"],calls=len(entries),
                         repairs=sum(e["node"]=="Repair" for e in read(folder/"trace.json")),
                         tokens=sum(e.get("usage",{}).get("total_tokens",0) for e in entries),
                         unknown=sum("total_tokens" not in e.get("usage",{}) for e in entries),
                         failure=meta.get("reason"), revision=meta["revision"]))
    check(len({r["revision"] for r in rows})==1, "code changed during paired trial")
    summary = {}
    for mode in ("direct","harness"):
        group = [r for r in rows if r["mode"]==mode]
        totals = {k:sum(r["score"][k] for r in group) for k in group[0]["score"]}
        totals.update({k:sum(r[k] for r in group) for k in ("calls","tokens","unknown","repairs")})
        summary[mode] = dict(n=len(group), **totals, wall_median_s=round(median(r["wall_s"] for r in group),4))
    return dict(edition=home.name, model=MODEL, summary=summary, trials=rows, reference=answers, cost_usd=None)

def publish(source, dest):
    """Copy only bounded, credential-scanned receipts and public results."""
    stats = report(source)
    files = {}
    for trial in stats["trials"]:
        root = source/trial["case"]/trial["mode"]
        names = ["attempt.json","trace.json","responses.json"]
        names += [f"receipts/{i:02}.json" for i in range(1,trial["calls"]+1)]
        if trial["score"]["returned"]:
            names.append("result.json")
        for name in names:
            raw = (root/name).read_bytes()
            check(not REDACT.search(raw) and b":\\\\Users" not in raw and len(raw)<2_000_000,
                  "unsafe release artifact")
            path = (root/name).relative_to(source)
            files[path.as_posix()] = raw
    files["report.json"] = encode(stats)
    files["manifest.json"] = encode({name:digest(raw) for name,raw in sorted(files.items())})
    for name, raw in files.items():
        target = dest/name
        check(not target.is_symlink() and target.resolve().is_relative_to(dest.resolve()), "safe trial path")
        if not target.exists():
            target.parent.mkdir(exist_ok=True,parents=True)
            with target.open("xb") as f:
                f.write(raw)
        check(target.read_bytes()==raw, "reviewed bytes cannot be replaced")


def verify(home):
    inventory = read(home/"manifest.json")
    existing = {p.relative_to(home).as_posix() for p in home.rglob("*") if p.is_file()}
    check(set(inventory)==existing-{"manifest.json","README.md"}, "trial file inventory")
    for name, expected in inventory.items():
        check(digest((home/name).read_bytes())==expected, "trial file hash")
    stats = report(home)
    check(stats==read(home/"report.json"), "independent summary")
    return stats


def replay(home):
    """Optional browser measurement on already verified evidence. No API credentials required."""
    from engine.agents import preflight
    from engine.data import prepare, query
    from engine.frame import validate
    from engine.gates import evaluate
    from engine.sandbox import execute
    from engine.enrichment import enrich
    stats = verify(home)
    prepare()
    for row in stats["trials"]:
        if not row["score"]["returned"]:
            continue
        doc = read(home/row["case"]/row["mode"]/"result.json")
        validate(doc["code"])
        projection = doc.get("projection")
        raw = query({} if projection else doc["queries"], projection=projection)
        measured = execute(raw, doc.get("operators", []), projection=projection)
        tables, _ = enrich(measured.tables, doc.get("enrichments", {}))
        check(tables == doc["tables"], "repeat SQL and computations")
        obs = preflight(tables, doc["code"], design=doc["design"], tree=doc.get("hierarchy"),
                        network=doc.get("network"), observe=True)
        gate = evaluate(doc["contract"],doc["tables"],obs)
        check(signal(dict(doc,checks=obs,gate=gate),stats["reference"][row["case"]])==row["score"],
              "browser recheck " + row["case"] + "/" + row["mode"])
        print("Rechecked", row["case"], row["mode"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--publish", action="store_true", help="Freeze a completed local study")
    cli.add_argument("--browser", action="store_true", help="Re-run the public SQL and isolated renderers")
    cli.add_argument("--repeat", action="store_true", help="Check the independent repeat")
    args = cli.parse_args()
    source = REPEAT if args.repeat else HOME
    target = PUBLIC.with_name(source.name)
    if args.publish:
        publish(source,target)
    print(json.dumps(verify(target)["summary"],ensure_ascii=False))
    if args.browser:
        replay(target)
