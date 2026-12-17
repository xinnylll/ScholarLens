"""Deterministic estimates before planning and observed dimensions after SQL."""

import json
import re
from pathlib import Path

SIGNALS = json.loads(Path(__file__).with_name("signals.yaml").read_text("utf8"))


def matches(text, rules):
    def matched(term):
        if term.isascii():
            return re.search(r"(?<![a-z])" + re.escape(term), text) is not None
        return term in text

    return [key for key, patterns in rules.items() if any(matched(term) for term in patterns)]


def summary(tables):
    return {k: dict(count=len(rows), sample=rows[0] if rows else {}) for k, rows in tables.items()}


class DataProfiler:
    @staticmethod
    def observe(tables, operators=(), *, network=None):
        """Prefer explicit graph roles. Recognize common structural fields otherwise."""
        report = dict(abstractions=[], rows={k: len(r) for k, r in tables.items()},
                      scale_source="observed", nodes=None, edges=None, density=None)
        kinds = set()
        for rows in tables.values():
            if not rows:
                continue
            first = rows[0]
            fields = {k.lower() for k in first}
            if fields & {"time", "year", "date", "month", "timestamp"}:
                kinds.add("temporal")
            if (fields & {"lat", "latitude"} and fields & {"lon", "lng", "longitude"}) or "geometry" in fields:
                kinds.add("geo")
            if fields & {"parent", "parent_id"}:
                kinds.add("hierarchy")
            if {"x", "y"} <= fields and fields & {"projection", "embedding"}:
                kinds.add("embedding")
            if sum(type(v) in (int, float) for v in first.values()) >= 3:
                kinds.add("multivariate")
        graph = network or next((o for o in operators if "edges" in o and "source" in o), None)
        if not graph:
            graph = DataProfiler._infer_endpoints(tables)
        if graph:
            kinds.add("network")
            edges = tables[graph["edges"]]
            pairs = [(r[graph["source"]], r[graph["target"]]) for r in edges]
            directed = graph.get("directed", False)
            simple = {((a, b) if directed else frozenset((a, b))) for a, b in pairs if a != b}
            n = (len(tables[graph["table"]]) if graph.get("table") else
                 len({x for pair in pairs for x in pair}))
            report.update(nodes=n, edges=len(edges), directed=directed, weighted=bool(graph.get("weight")),
                          multiple=len(simple) < sum(a != b for a, b in pairs),
                          bipartite=graph.get("bipartite"), network=graph,
                          density=(len(simple) * (1 if directed else 2) / (n*(n-1))) if n > 1 else None)
            if any(op.get("op") in ("graph.louvain", "graph.components") for op in operators):
                kinds.add("network+hierarchy")
            if directed and graph.get("weight"):
                kinds.add("flow")
        report["abstractions"] = sorted(kinds | {"table"})
        return report

    @staticmethod
    def _infer_endpoints(tables):
        for name, rows in tables.items():
            if not rows:
                continue
            for a, b in (("source", "target"), ("from_id", "to_id"), ("src", "dst")):
                if {a, b} <= rows[0].keys():
                    ids = {r[k] for r in rows for k in (a, b)}
                    graph = dict(edges=name, source=a, target=b, directed="from_id" == a)
                    if "weight" in rows[0]:
                        graph["weight"] = "weight"
                    for other, nodes in tables.items():
                        if nodes and other != name and "id" in nodes[0] and ids <= {r["id"] for r in nodes}:
                            graph.update(table=other, key="id")
                            break
                    return graph
        return None

    @staticmethod
    def infer(question, catalog, previous=None, selected=None):
        """No result counts are invented. Unknown group and edge counts stay null."""
        text = question.casefold()
        prior = previous or {}
        tasks = matches(text, SIGNALS["tasks"]) or ["explore"]
        kinds = matches(text, SIGNALS["abstractions"])
        scope = matches(text, SIGNALS["scope"])
        size = dict(nodes=None, edges=None, items=None, scale_source="unknown query output")
        reasons = []
        required = None
        if prior.get("tables") and ("reuse" in scope or not kinds):
            observed = DataProfiler.observe(prior["tables"], prior.get("operators", []),
                                            network=prior.get("network"))
            observed_types = observed["abstractions"]
            if "network+hierarchy" in observed_types:
                kinds = ["network+hierarchy", "network", *kinds]
            elif "network" in observed_types:
                kinds = ["network", *kinds]
            else:
                kinds += observed_types
            size.update(nodes=observed["nodes"], edges=observed["edges"],
                        items=observed["nodes"] or max(observed["rows"].values()),
                        scale_source="prior result")
            reasons.append("previous table roles and measured sizes")
        if "network" in kinds and "population" in scope and "focus" not in scope:
            entities = "papers" if "directed" in scope else "authors"
            if entities in catalog:
                count = catalog[entities]["count"]
                required = "network"
                size.update(nodes=count, items=count, scale_source="catalog population estimate")
                reasons.append("total row count of " + entities)
        if "temporal" in kinds and ("uncertainty" in tasks or "table" in kinds):
            kinds = ["temporal", "table", *kinds]
        if "flow" in kinds or "embedding" in kinds:
            kinds = [k for k in ("flow", "embedding") if k in kinds] + kinds
        if not kinds:
            kinds = ["table"]
        if size["items"] is None:
            bound = re.search(r"\btop\s+([1-9]\d{0,5})\b|前\s*([1-9]\d{0,5})", text)
            if bound:
                size.update(items=int(bound.group(1) or bound.group(2)), scale_source="requested cutoff")
        return dict(abstractions=list(dict.fromkeys(kinds)), tasks=tasks, scope=scope, required=required,
                    inputs={name: row["count"] for name, row in catalog.items()},
                    selection={k: len(rows) for k, rows in (selected or {}).items()},
                    reasons=reasons, **size)
