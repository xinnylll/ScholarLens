"""Resolve a file question, including its exact scope and source membership."""

from .measures import calculate
from .planner import plan
from .reader import FileError, require
from .store import describe_plan, source_indices


def analyze(entry, data, parent, event):
    question = data.get("question", "")
    config = data.get("config") or {}
    require(isinstance(config, dict), "Invalid analysis settings.")
    selection = data.get("selection", {})
    scope = data.get("scope", "selected" if selection else "current")
    require(scope in ("all", "current", "selected"), "Choose an analysis scope.")
    indices = source_indices(entry, parent, selection, scope)
    source = entry.source
    event("DataProfiler", "Read local fields", f"{len(source['names'])} fields · {len(indices):,} rows in scope")
    intent = plan(source, question, config, indices)
    event("Planner", intent.spec["label"], intent.basis)
    try:
        result = calculate(intent)
    except FileError as exc:
        if config.get("method", "auto") != "auto" or question or intent.config["method"] == "counts":
            raise
        # Fall back only to an explicitly identified calculation on this same
        # source. Do not imply an unsupported inference passed validation.
        detail = f"{intent.spec['label']} unavailable. {exc} Showing record counts."
        event("Repair", "Narrow the analysis", detail, stage="analysis")
        intent = plan(source, "", {"method": "counts", "types": config.get("types")}, indices)
        intent.warnings.append(detail)
        result = calculate(intent)
    warnings = source["warnings"] + intent.warnings + result.notes
    file = dict(describe_plan(entry, intent), facts=result.facts, warnings=warnings,
                indices=indices, positions=source["positions"], members=result.members,
                method=intent.spec["label"], scope=scope)
    return intent, result, file
