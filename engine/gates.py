"""Compare a model's commitments with executed rows and independent browser readings."""

from collections.abc import Mapping
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Name = Annotated[str, Field(min_length=1, max_length=128)]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Expected(Arguments):
    """One expectation for each primary table, declared before any browser measurement."""

    table: Name
    fields: list[Name] = Field(min_length=1, max_length=48)
    count: int = Field(gt=0, le=1_000_000, description="Expected visible primary marks, including repeated rows")


class Render(Arguments):
    expected: list[Expected] = Field(min_length=1, max_length=5)
    code: str = Field(min_length=1, max_length=40_000, description="Ordinary JavaScript function render, with line breaks")


def contract(design, expected):
    """Join the Planner's channels with the renderer's cardinalities. Never infer intent from output."""
    planned = {mark["table"]: mark for mark in design["marks"]}
    declared = {e["table"]: e for e in expected}
    if len(declared) != len(expected) or declared.keys() != planned.keys():
        raise ValueError("expected: supply exactly one entry per planned table " + ", ".join(planned))
    targets = []
    for name, mark in planned.items():
        keys = mark.get("key") or []
        if isinstance(keys, str):
            keys = [keys]
        channels = mark.get("channels", {})
        fields = [*declared[name]["fields"], *keys, *channels.values()]
        if mark.get("labelField"):
            fields.append(mark["labelField"])
        targets.append(dict(table=name, fields=list(dict.fromkeys(fields)), channels=channels,
                            count=declared[name]["count"]))
    return {"version": 1, "targets": targets}


# These observations identify unexecutable output or a mismatch with a factual promise.
# Readability scores, speculative warnings and interaction probes stay in the report.
HARD = frozenset({"invalid_geometry", "unregistered_mark", "coverage", "encoding", "contract"})


def evaluate(intent: Mapping, tables: Mapping, checks: Mapping) -> dict:
    """No model, chart-type or question routing. Every failure has an address."""
    failures, optional, observations = [], [], []

    def issue(target, path, message, blocking=True):
        record = {"kind": target, "at": path, "detail": message[:350]}
        dest = failures if blocking else optional
        if record not in dest:
            dest.append(record)

    views = checks.get("views", [])
    if checks.get("error") or not views:
        issue("execution", "render", checks.get("error") or "No browser measurements")
    if checks.get("invalid") or not checks.get("visible"):
        issue("invalid_geometry", "render", "Expected a visible result with valid bindings")
    for spec in intent["targets"]:
        name = spec["table"]
        rows = tables.get(name, [])
        stats = {}
        observations.append(dict(table=name, rows=len(rows), fields=stats))
        if not rows:
            issue("data", name, "Missing or empty result")
            continue
        for field in spec["fields"]:
            missing = sum(field not in r for r in rows)
            nulls = sum(r.get(field) is None for r in rows)
            stats[field] = dict(missing=missing, nulls=nulls, null_rate=nulls / len(rows))
            if missing:
                issue("data", f"{name}.{field}", f"Field absent in {missing} rows")
            elif nulls:
                issue("nulls", f"{name}.{field}", f"{nulls} / {len(rows)} null", False)
    for view in views:
        at = f"render[{view['width']}x{view['height']}]"
        if not view.get("visible") or view.get("invalid"):
            issue("invalid_geometry", at, "Check visible geometry and row indices")
        for kind in view.get("issues", []):
            detail = view.get("reason", kind) if kind == "contract" else kind
            issue(kind, at, detail, kind in HARD)
        if view.get("layout", {}).get("clipped"):
            issue("clipped", at, f"{view['layout']['clipped']} clipped labels", False)
        by_table = {item["table"]: item for item in view.get("bindings", [])}
        encodings = {(v["table"], v["channel"]): v for v in view.get("encodings", [])}
        for spec in intent["targets"]:
            name = spec["table"]
            location = at + "." + name
            binding = by_table.get(name, {})
            size = len(tables.get(name, ()))
            count = binding.get("visible")
            covered = binding.get("covered", 0)
            if count != spec["count"]:
                issue("marks", location, f"Expected {spec['count']} visible marks, measured {count}")
            if (binding.get("total") != size or not covered or binding.get("accounted") != 1
                    or covered + binding.get("excluded", 0) != size):
                issue("coverage", location, f"Covered {covered}/{size} rows, check mark(table,index)")
            for channel, field in spec["channels"].items():
                read = encodings.get((name, channel), {})
                if read.get("field") != field or read.get("ok") is not True:
                    issue("encoding", location + "." + channel, f"Cannot verify {field} → {channel}")
    return dict(status="must_fix" if failures else "soft_optimize" if optional else "pass",
                failures=failures, suggestions=optional, tables=observations)
