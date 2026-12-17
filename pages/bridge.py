"""Browser-only commands. No HTTP, article corpus, user code or model adapters."""

from hashlib import sha256
import json
from pathlib import Path
import time
from uuid import uuid4

from engine.files.analysis import analyze
from engine.files.encoding import encoding
from engine.files.planner import plan
from engine.files.reader import FileError, check_file, read, require
from engine.files.store import FileStore, describe_plan
from engine.serialization import dump, fingerprint

VIEWPORTS = [(900, 560), (390, 844), (1440, 900)]


def decode(name, raw, sheet):
    ext = check_file(name, raw, sheet)
    try:
        data = read(ext, raw, sheet)
    except FileError:
        raise
    except json.JSONDecodeError as exc:
        raise FileError(f"Invalid JSON near line {exc.lineno}, column {exc.colno}.") from None
    except Exception:
        raise FileError("Malformed, encrypted or unsupported file. Try a plain UTF-8 CSV.") from None
    return dict(data, name=name, digest=sha256(raw).hexdigest(), size=len(raw), format=ext[1:])


class Session:
    def __init__(self, catalog):
        self.catalog = catalog
        self.store = FileStore()
        self.owner = uuid4().hex
        self.pending = None

    def state(self):
        files, runs = self.store.start(self.owner)
        for item in files["active"]:
            item["digest"] = self.store.get(self.owner, item["id"]).source["digest"]
        for item in runs:
            item["question"] = self.store.version(self.owner, item["id"])["question"]
        return dict(files=files, runs=runs)

    def prepare(self, entry, data):
        self.pending = None
        parent = self.store.version(self.owner, data["parent"]) if data.get("parent") else None
        question = data.get("question", "")
        started = time.monotonic()
        history = []

        def event(role, action, detail, **extra):
            history.append(dict(role=role, action=action, detail=detail,
                                seconds=round(time.monotonic() - started, 3), **extra))

        intent, result, file = analyze(entry, data, parent, event)
        profile, choices, design = encoding(intent, result, question, self.catalog["cards"], self.catalog["libraries"])
        event("Planner", design["selected"], design["rationale"])
        event("Analyst", intent.spec["label"], result.explanation)
        for item in result.trace:
            event("Analyst", item["op"], item["method"], measurement=item)
        event("Visualization", "Bind marks to results", choices[0]["algorithm"])
        uid = "file-" + uuid4().hex
        study = dict(id=uid, file=file, fileId=entry.id, fileName=file["name"],
                     parent=parent["id"] if parent else None, created=int(time.time()), example=False,
                     title=result.title, caption=result.caption, question=question.strip() or intent.spec["label"],
                     snapshot=file["digest"], fingerprint=fingerprint(result.tables), profile=profile,
                     tables=result.tables, design=design, algorithm=choices[0]["algorithm"], method=result.explanation,
                     goal=intent.spec["label"], scope=f"{result.facts['used']:,} of {len(intent.indices):,} rows in scope",
                     network=result.network, operators=result.operators, lineage=result.lineage,
                     measurements=result.trace, selection=data.get("selection", {}), queries={}, history=history,
                     libraries=self.catalog["libraries"], model="In-browser calculations", tokens=0, calls=0, costs=0)
        self.pending = (entry, study, started)
        return dict(id=uid, tables=result.tables, grammar=design["grammar"], network=result.network, sizes=VIEWPORTS)

    def publish(self, data):
        require(self.pending is not None, "Start the analysis again.")
        entry, study, started = self.pending
        self.pending = None
        views = data.get("views", [])
        expected = {m["table"]: len(study["tables"][m["table"]]) for m in study["design"]["marks"]}
        require(data.get("id") == study["id"] and [(v["width"], v["height"]) for v in views] == VIEWPORTS and
                all({b["table"]: b["covered"] for b in v["bindings"]} == expected and
                    v["marks"] > 0 and v["keyboard_select"] and v["select"] and v["tooltip"] for v in views),
                "The figure did not pass the browser checks. Try a different analysis.")
        study["checks"] = dict(views=views, marks=views[0]["marks"], byTable=expected,
                               protocol="browser-bindings-and-sample-interactions-v1")
        elapsed = time.monotonic() - started
        study["history"].append(dict(role="Verifier", action="Checked bindings and sample interactions",
                                     detail=f"{views[0]['marks']:,} marks · {len(views)} viewports",
                                     seconds=round(elapsed, 3)))
        study["history"].append(dict(role="Reviewer", action="Computed from source rows",
                                     detail=study["caption"], seconds=round(elapsed, 3)))
        study["trace"] = [dict(run_id=study["id"], node=r["role"], **r) for r in study["history"]]
        study["trace"].append(dict(run_id=study["id"], node="Browser", model=None, calls=0, tokens=0, cost=0,
                                   engine="file-browser-v1", elapsed_ms=round(elapsed * 1000, 2),
                                   digest=study["snapshot"], config=study["file"]["config"],
                                   sheet=study["file"].get("sheet"), facts=study["file"]["facts"]))
        self.store.publish(self.owner, entry, study)
        return dict(study=study, **self.state())

    def handle(self, op, data, raw=None):
        if op == "state":
            return self.state()
        if op == "open":
            result = self.store.register(self.owner, decode(data["name"], raw, data.get("sheet")))
            return dict(result=result, **self.state())
        if op == "publish":
            return self.publish(data)
        if op == "cancel":
            self.pending = None
            return self.state()
        if op == "study":
            return self.store.version(self.owner, data["id"])
        if op == "rows":
            return self.store.inspect(self.owner, data)
        if op == "remove":
            self.pending = None
            self.store.remove(self.owner, data["uploadId"])
            return self.state()
        if op == "profile":
            entry = self.store.get(self.owner, data["uploadId"])
            return describe_plan(entry, plan(entry.source, config={"types": data.get("types", {})}))
        if op == "prepare":
            return self.prepare(self.store.get(self.owner, data["uploadId"]), data)
        raise FileError("Unknown operation.")


def create_dispatch():
    session = Session(json.loads(Path(__file__).with_name("catalog.json").read_text("utf8")))

    def dispatch(op, payload, buffer):
        try:
            raw = bytes(buffer.to_py()) if op == "open" else None
            return dump(dict(value=session.handle(op, json.loads(payload), raw)))
        except FileError as exc:
            return dump(dict(error=str(exc)))
        except Exception:
            # Never expose a traceback, a filename or cell values via developer logs.
            return dump(dict(error="Could not process this table. Try fewer rows or a simpler analysis."))

    return dispatch
