"""Declarative analysis over bounded query results. Never dispatch on a figure type."""

from dataclasses import dataclass
from time import monotonic
from typing import Callable

from . import graph, stats


@dataclass(frozen=True)
class Operator:
    need: str
    args: tuple[str, ...]
    fields: tuple[str, ...]
    method: str
    run: Callable
    summary: bool = False
    grouping: bool = False


def _rates(rows, spec):
    output = []
    for row in rows:
        x, n = row[spec["success"]], row[spec["total"]]
        low, high = stats.wilson(x, n)
        output.append({"rate": x / n, "low95": low, "high95": high})
    return output, [[i] for i in range(len(rows))], {}


def _contrast(rows, spec):
    order = stats.ordered_rows(rows, spec)
    endpoints = [order[0], order[-1]]
    a, b = (rows[i] for i in endpoints)
    x, n, t = spec["success"], spec["total"], spec["order"]
    delta, low, high = stats.newcombe(a[x], a[n], b[x], b[n])
    result = {"first": a[t], "last": b[t], "difference": delta, "low95": low, "high95": high}
    return [result], [endpoints], {}


def _trend(rows, spec):
    order = stats.ordered_rows(rows, spec)
    counts = [
        (rows[i][spec["order"]], rows[i][spec["success"]], rows[i][spec["total"]])
        for i in order
    ]
    z, p = stats.cochran_armitage(counts)
    warning = "No outcome variation; statistic undefined." if z is None else None
    return [{"z": z, "p_two_sided": p}], [order], {"warning": warning}


COUNTS = ("table", "success", "total")
ORDERED = (*COUNTS, "order", "output")
GRAPH = ("table", "key", "edges", "source", "target")
REGISTRY = {
    "proportion": {
        "wilson": Operator("intervals", COUNTS, ("rate", "low95", "high95"),
                           "95% Wilson intervals, fractions of the denominator.", _rates),
        "newcombe": Operator("contrast", ORDERED, ("first", "last", "difference", "low95", "high95"),
                             "Last minus first fraction, independent groups, 95% Newcombe interval.",
                             _contrast, summary=True),
        "cochran_armitage": Operator("trend", ORDERED, ("z", "p_two_sided"),
                                     "Cochran–Armitage trend using numeric scores and independent "
                                     "binomial groups, two-sided normal approximation.",
                                     _trend, summary=True),
    },
    "graph": {
        "components": Operator("connectivity", GRAPH, ("component",),
                               "Connected components of the undirected graph, including isolates.",
                               graph.components, grouping=True),
        "louvain": Operator("groups", GRAPH, ("community",),
                            "Louvain modularity groups. Edge weights represent strength.",
                            graph.louvain, grouping=True),
        "betweenness": Operator("bridges", GRAPH, ("betweenness",),
                               "Normalized betweenness on minimum-hop paths. Equal paths share credit.",
                               graph.betweenness),
    },
}


def catalog():
    """One source for execution and the Analyst's discovery metadata."""
    return {
        domain + "." + name: {
            "need": op.need, "required": list(op.args),
            "optional": ["weight"] if domain == "graph" else [],
            "produces": list(op.fields), "method": op.method,
            "destination": "new output table" if op.summary else "append to table",
            "grouping": op.grouping,
        }
        for domain, entries in REGISTRY.items() for name, op in entries.items()
    }


def _resolve(name):
    if not isinstance(name, str):
        raise ValueError("Expected an operator ID")
    domain, _, key = name.partition(".")
    op = REGISTRY.get(domain, {}).get(key)
    if not op:
        raise ValueError(f"Unregistered operator {name[:80]}")
    return domain, op


@dataclass
class Result:
    tables: dict
    lineage: list
    trace: list


def _graph_step(tables, spec, op, check):
    nodes, edges = tables[spec["table"]], tables[spec["edges"]]
    if spec["edges"] == spec["table"] or spec["source"] == spec["target"]:
        raise ValueError("Use distinct vertex and edge tables and endpoint columns")
    g = graph.Graph.build(nodes, edges, spec)
    values, details = op.run(g, check)
    pos = {key: i for i, key in enumerate(g.keys)}
    additions, refs = [], []
    for i, node in enumerate(nodes):
        key = node[spec["key"]]
        j = pos[key]
        additions.append({op.fields[0]: values[j]})
        refs.append({"indexes": [i], "id": key, "incident": g.incident[j]})
    return additions, refs, details


def execute(tables, operators, *, check=lambda: None, seconds=10, projection=None):
    """Append columns without sorting or mutating SQL rows. Store references separately.

    rows[j] identifies inputs for output j. Graph measurements also depend on
    the whole induced graph; incident edge indices alone are not the dependency set.
    """
    if not isinstance(operators, list) or len(operators) > 12:
        raise ValueError("Expected at most 12 operator declarations")
    limit = 3000
    if projection is not None:
        from ..data import RELATIONS  # Article database only.
        graph_role = RELATIONS[projection]["graph"]
        if operators and graph_role["directed"]:
            raise ValueError("Undirected analysis operators require an undirected population")
        for step in operators:
            if (not isinstance(step, dict) or step.get("op") not in ("graph.components", "graph.louvain")
                    or any(step.get(k) != v for k, v in graph_role.items() if k != "directed")):
                raise ValueError("Only components or Louvain on the declared full graph are supported")
        limit = 50000
    deadline = monotonic() + seconds

    def guard():
        check()
        if monotonic() >= deadline:
            raise ValueError("Analysis operator time limit reached")

    result = Result(dict(tables), [], [])
    used_graphs = {}
    for spec in operators:
        guard()
        start = monotonic()
        if not isinstance(spec, dict):
            raise ValueError("Each operator requires an object")
        name = spec.get("op")
        domain, op = _resolve(name)
        required = {"op", *op.args}
        allowed = required | ({"weight"} if domain == "graph" else set())
        if not required <= spec.keys() <= allowed or not all(
            isinstance(v, str) and 0 < len(v) <= 100 for v in spec.values()
        ):
            raise ValueError(f"{name} requires {', '.join(op.args)} and only declared parameters")
        source = spec["table"]
        target = spec.get("output", source)
        if op.summary:
            from ..data import identifier
            identifier(target)
            if target.lower() in {k.lower() for k in result.tables}:
                raise ValueError(f"Cannot overwrite table {target}")
        if source not in tables or not 0 < len(tables[source]) <= limit:
            raise ValueError(f"Missing or invalid SQL input table {source}")
        rows = tables[source]
        if not op.summary:
            existing = {k.lower() for k in result.tables[source][0]}
            if existing.intersection(op.fields):
                raise ValueError(f"{name} would overwrite an existing result column")
        lineage = {"op": name, "source": source, "table": target, "fields": list(op.fields)}
        try:
            if domain == "graph":
                identity = tuple(spec[k] for k in GRAPH)
                if used_graphs.setdefault(source, identity) != identity:
                    raise ValueError("Measurements on one node table must use the same graph")
                if len(tables[spec["edges"]]) > limit:
                    raise ValueError("Too many edges")
                additions, refs, info = _graph_step(tables, spec, op, guard)
                lineage.update(edges=spec["edges"], key=spec["key"], context="whole graph")
            else:
                additions, indexes, info = op.run(rows, spec)
                refs = [{"indexes": indices} for indices in indexes]
        except KeyError as e:
            raise ValueError(f"{name} needs an existing SQL table or column: {e}") from e
        guard()
        result.tables[target] = additions if op.summary else [
            row | values for row, values in zip(result.tables[source], additions, strict=True)
        ]
        result.lineage.append(dict(lineage, rows=refs))
        result.trace.append({
            "op": name, "method": op.method, "input": source, "output": target,
            "rows": len(additions), "elapsed_ms": round((monotonic() - start) * 1000, 3), **info,
        })
    return result


def require_outputs(needs, lineage):
    provided = {_resolve(item["op"])[1].need for item in lineage}
    missing = set(needs) - provided
    if missing:
        raise ValueError("Missing deterministic measurements: " + ", ".join(sorted(missing)))
    # Entities and bridge scores must refer to the same population.
    if {"groups", "bridges"} <= set(needs):
        def targets(need):
            return {(x["table"], x["edges"]) for x in lineage if _resolve(x["op"])[1].need == need}
        if not targets("groups") & targets("bridges"):
            raise ValueError("Group membership and bridge scores need the same graph")


def hierarchy(parent, binding):
    """Expose a verified partition as a sidecar tree, without adding or sorting rows."""
    if not binding:
        return None
    table, field = binding["table"], binding["field"]
    source = next((x for x in parent.get("lineage", []) if x["table"] == table
                   and field in x["fields"] and _resolve(x["op"])[1].grouping), None)
    if not source or not any(x["op"] == source["op"] and x["table"] == table
                             for x in parent.get("operators", [])):
        raise ValueError("Hierarchy requires a computed grouping in the previous study")
    rows = parent["tables"][table]
    groups = {}
    for i, (row, ref) in enumerate(zip(rows, source["rows"], strict=True)):
        if ref["indexes"] != [i] or ref["id"] != row[source["key"]]:
            raise ValueError("Grouping provenance changed")
        group = row[field]
        if type(group) is not int or group <= 0:
            raise ValueError("Invalid computed partition")
        groups.setdefault(group, []).append({"key": ref["id"], "index": i})
    return {
        "table": table, "field": field, "operator": source["op"], "parent": parent["id"],
        "children": [{"key": key, "children": groups[key]} for key in sorted(groups)],
    }
