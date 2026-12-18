"""Typed file-agent boundary. All HTTP and all model secrets live elsewhere."""

from copy import deepcopy
from dataclasses import dataclass
import math

from ..vis.retrieval import rank
from .analysis import analyze
from .encoding import encoding
from .planner import METHODS, plan
from .profile import clean
from .reader import require
from .store import source_indices

BINDINGS = ("x", "y", "z", "stat", "period", "focus")
ROLES = ("planner", "analyst", "visualization", "reviewer")
MODEL = "gpt-6.2-sol"
ACCENTS = {"teal": "#097d76", "blue": "#285f9f", "plum": "#804577"}


def types_for(job):
    return (job.get("config") or {}).get("types") or {}


def disclosure(entry, job, parent):
    """Make an allowlisted schema, with counts recomputed within the selected scope."""
    scope = job["scope"]
    indices = source_indices(entry, parent, job.get("selection", {}), scope)
    overview = plan(entry.source, config={"types": types_for(job)}, indices=indices)
    fields = []
    for f in overview.fields:
        values = [f.values[i] for i in indices if f.values[i] is not None]
        # Empty and invalid cells are distinct. Do not expose a minimum, a sample
        # value, a filename, a workbook name, a hash or a row number.
        missing = sum(clean(entry.source["rows"][i][f.index]) is None for i in indices)
        name = f"F{f.index + 1}" if job.get("aliases") else f.name
        fields.append(dict(index=f.index, name=name, kind=f.kind, unit=f.unit, valid=len(values),
                           missing=missing, invalid=len(indices)-len(values)-missing, distinct=len(set(values))))
    previous = None
    if parent:
        previous = {k: parent["file"]["config"].get(k) for k in ("method", *BINDINGS)}
    return dict(size=len(indices), scope=scope, fields=fields,
                available=sorted(c["method"] for c in overview.choices), previous=previous)


def bound_job(job, context):
    method, params = context["planner"]["method"], context["analyst"]
    require(method in METHODS and method in context["profile"]["available"] and
            set(params) == {*BINDINGS, "reason"}, "The proposed method or bindings are not supported.")
    spec = METHODS[method]
    for key, choices in (("focus", "focus"), ("period", "periods"), ("stat", "stats")):
        require(params[key] in (spec.get(choices) or [None]),
                "The proposed calculation is incompatible with the measurement.")
    if spec.get("periods"):
        require((params["stat"] == "count") == (params["y"] is None),
                "Use a measurement or count records at each time.")
    # No auto mode, defaults from a question matcher or omitted role bindings.
    config = {k: params[k] for k in BINDINGS if k in ("x", "y", "z", "stat") or params[k] is not None}
    return dict(job, question="", config=dict(config, method=method, types=types_for(job)))


def available_views(result, profile, question, catalog):
    cards = rank(question, profile, catalog["libraries"], catalog["cards"], k=128)
    variants = {}
    for card in cards:
        p = card["parameters"]
        if p.get("local", {}).get("accepts") != result.semantics:
            continue
        possible = [dict(id=card["id"], name=card["name"], algorithm=card["algorithm"], local=p["local"])]
        for view in possible + p.get("variants", []):
            require(view["id"] not in variants and view["local"]["accepts"] == result.semantics,
                    "Inconsistent visual catalog.")
            variants[view["id"]] = dict(view, card=card["id"], fields=p["selections"],
                                        labels=p.get("directLabels"))
    require(variants, "No eligible design for these measured results.")
    return variants


def selection(view, result, action, allowed):
    if not allowed:
        require(action is None, "There is no numeric selection for these marks.")
        return None
    require(isinstance(action, dict) and set(action) == {"field", "count", "order"}
            and action["field"] in allowed and type(action["count"]) is int and 1 <= action["count"] <= 5
            and action["order"] in ("high", "low"), "Invalid selection interaction.")
    table = view["local"]["marks"][0]["table"]
    field, order = action["field"], action["order"]
    values = [row[field] for row in result.tables[table]]
    threshold = sorted(values, reverse=order == "high")[min(len(values), action["count"])-1]
    ids = [i for i, v in enumerate(values) if (v >= threshold if order == "high" else v <= threshold)]
    return dict(**action, label=view["fields"][field], table=table, indices=ids)


@dataclass
class Measurement:
    entry: object
    job: dict
    context: dict
    intent: object
    result: object
    file: dict
    views: dict
    report: dict

    @classmethod
    def run(cls, entry, job, parent, context, catalog):
        require(context["question"] == job["question"] and context["profile"] == disclosure(entry, job, parent),
                "The approved scope has changed. Review it again.")
        intent, result, file = analyze(entry, bound_job(job, context), parent, lambda *_a, **_k: None)
        require(not intent.summary_only, "Could not bind the proposed analysis.")
        require(result.semantics in intent.spec["outputs"], "Unexpected result schema for this method.")
        q = job["question"]
        profile, _, _ = encoding(intent, result, q, catalog["cards"], catalog["libraries"])
        views = available_views(result, profile, q, catalog)
        candidate = next(iter(views.values()))
        rows = result.tables[candidate["local"]["marks"][0]["table"]]
        fields = [key for key in candidate["fields"] if
                  all(type(r.get(key)) in (int, float) and math.isfinite(r[key]) for r in rows)]
        report = dict(used=result.facts["used"], excluded=result.facts["excluded"],
                      tables={k: len(rows) for k, rows in result.tables.items()}, views=list(views),
                      selectable=fields)
        return cls(entry, deepcopy(job), deepcopy(context), intent, result, file, views, report)

    def design(self, context, catalog):
        require(set(context) == {*self.context, "measurements", "visualization"} and
                all(context[key] == value for key, value in self.context.items()) and
                self.report == context["measurements"], "That analysis has changed. Review it again.")
        vis = context["visualization"]
        require(set(vis) == {"view", "accent", "spotlight", "reason"} and
                vis["view"] in self.views and vis["accent"] in ACCENTS,
                "The proposed visual encoding is unavailable.")
        view = self.views[vis["view"]]
        profile, _, design = encoding(self.intent, self.result, self.job["question"],
                                      catalog["cards"], catalog["libraries"], preferred=view)
        design["variant"] = view["id"]
        design["rationale"] = vis["reason"]
        design["grammar"]["accent"] = ACCENTS[vis["accent"]]
        design["options"] = [dict(name=v["name"], basis=v["algorithm"]) for v in self.views.values()]
        action = selection(view, self.result, vis["spotlight"], self.report["selectable"])
        if action and view["labels"]:
            design["grammar"]["directLabels"] = dict(view["labels"], by=action["field"], order=action["order"])
        return profile, design, view["algorithm"], action


def validate_review(study, data, views):
    current = study["agents"]
    ctx, receipts = data.get("context", {}), data.get("receipts", [])
    report = [dict(width=v["width"], height=v["height"], marks=v["marks"],
                   covered=sum(b["covered"] for b in v["bindings"]), tooltip=v["tooltip"],
                   keyboard=v["keyboard_select"], click=v["select"]) for v in views]
    require(set(ctx) == {*current, "checks", "reviewer"} and
            all(ctx.get(k) == v for k, v in current.items()) and
            ctx["checks"] == report and ctx["reviewer"].get("approved") is True,
            "Reviewer approval does not match this figure.")
    require(len(receipts) == len(ROLES) and all(
        r.get("role") == role and r.get("model") == MODEL and r.get("prompt") == f"file-{role}.v1" and
        (r["tokens"] is None or type(r["tokens"]) is int and r["tokens"] >= 0) and
        type(r["elapsed_ms"]) is int and r["elapsed_ms"] >= 0
        for role, r in zip(ROLES, receipts)), "Incomplete model activity record.")
    tokens = [r["tokens"] for r in receipts]
    study.update(agents=ctx, receipts=receipts, model=MODEL, calls=len(receipts),
                 tokens=sum(tokens) if None not in tokens else None, costs=None)
