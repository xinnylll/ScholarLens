"""Deterministic local branch of the analysis harness. Never construct a model client."""

import time
from uuid import uuid4

from ..agents import Stopped, VerificationError, fingerprint, preflight
from ..vis.dependencies import required
from .analysis import analyze
from .reader import FileError
from .visual import compile_design


def study(entry, data, parent, stop, notify):
    started = time.monotonic()
    uid = "file-" + uuid4().hex
    question = data.get("question", "")
    selection = data.get("selection", {})
    source = entry.source
    history, trace = [], []

    def check():
        if stop.is_set():
            raise Stopped("Run cancelled")

    def event(role, action, detail, **extra):
        check()
        record = dict(role=role, action=action, detail=detail, seconds=round(time.monotonic() - started, 3), **extra)
        history.append(record)
        trace.append(dict(run_id=uid, node=role, **record))
        notify(record)

    intent, result, file = analyze(entry, data, parent, event)
    check()
    parent_id = parent["id"] if parent else None
    spec = compile_design(intent, result, question, parent_id)
    design = spec["design"]
    event("Planner", "Select an encoding", design["rationale"], design=design)
    event("Analyst", intent.spec["label"], result.explanation,
          measurement=dict(rows=result.facts["used"], count=sum(map(len, result.tables.values()))))
    for item in result.trace:
        event("Analyst", item["op"], item["method"], measurement=item)
    event("Visualization", "Bind marks to results", spec["algorithm"])
    event("Verifier", "Check three browser sizes", "Measure bindings, channels, layout, hover and selection.")
    try:
        checks = preflight(result.tables, spec["code"], design=design, network=result.network,
                           reference=parent, local_program=True)
    except VerificationError as exc:
        event("Verifier", "Rendering did not pass", "Inspect the settings and choose another analysis.", checks=exc.checks)
        raise FileError("The figure did not pass the browser checks. Change the measure or analysis and try again.") from None
    event("Verifier", "Browser checks complete",
          f"{checks['marks']:,} marks · {len(checks['views'])} viewports", checks=checks)
    event("Reviewer", "Computed from source rows", result.caption)
    trace.append(dict(run_id=uid, node="Local execution", model=None, tokens=0, calls=0, cost=0,
                      engine="file-v1", config=intent.config, facts=result.facts, digest=source["digest"],
                      sheet=source.get("sheet"), elapsed_ms=round((time.monotonic()-started)*1000, 2)))
    return dict(id=uid, **spec, created=int(time.time()), title=result.title, caption=result.caption,
                file=file, fileId=entry.id, fileName=source["name"], parent=parent_id, example=False,
                model="Local calculations", tokens=0, calls=0, costs=0, snapshot=source["digest"],
                question=question.strip() or ("Analyze this file" if not parent else intent.spec["label"]),
                network=result.network, operators=result.operators, lineage=result.lineage, measurements=result.trace,
                scope=f"{result.facts['used']:,} of {len(intent.indices):,} source rows in scope · " + source["name"],
                selection=selection, method=result.explanation, goal=intent.spec["label"], tables=result.tables,
                queries={}, trace=trace, history=history, checks=checks,
                libraries={s["alias"]: s["version"] for s in required(design).values()},
                fingerprint=fingerprint(result.tables))
