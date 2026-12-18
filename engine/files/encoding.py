"""Choose a binding for measured file results using validated technique data."""

from copy import deepcopy

from ..vis.profile import DataProfiler
from ..vis.retrieval import rank
from .reader import require


def encoding(intent, result, question, cards, libraries, *, preferred=None):
    observed = DataProfiler.observe(result.tables, result.operators, network=result.network)
    n = observed["nodes"] or max(observed["rows"].values())
    kinds = list(dict.fromkeys(intent.spec["abstract"] + observed["abstractions"]))
    profile = dict(observed, tasks=intent.spec["tasks"], abstractions=kinds,
                   items=n, reasons=[intent.basis], scale_source="measured local result")
    # All eligible cards are ranked. A local binding must explicitly accept
    # these measured roles. No code path depends on the id or filename.
    ranked = rank(question, profile, libraries, cards, k=128)
    selected = next((r for r in ranked if r["parameters"].get("local", {}).get("accepts") == result.semantics
                     and (preferred is None or r["id"] == preferred["card"])), None)
    require(selected, "No local encoding fits these fields and scale. Choose another analysis or smaller table.")
    alternatives = [r for r in ranked if r["id"] != selected["id"]]
    choices = [selected, *alternatives[:4]]
    options = [dict(name=selected["name"], card=selected["id"], basis=selected["algorithm"])]
    for opt in alternatives[:2]:
        rejected = ("Lower task and field match score." if opt["parameters"].get("local", {}).get("accepts")
                    == result.semantics else "No verified local binding for these result fields.")
        options.append(dict(name=opt["name"], card=opt["id"], basis=opt["algorithm"], rejection=rejected))
    if len(options) == 1:
        options.append(dict(name="Unaggregated records", basis="Keep original cells visible.",
                            rejection="Does not directly encode the requested aggregate."))
    grammar = deepcopy(preferred["local"] if preferred else selected["parameters"]["local"])
    grammar["titles"] = result.axes
    marks = grammar["marks"]
    for channel, field in grammar.get("optional", {}).items():
        rows = result.tables[marks[0]["table"]]
        if all(field in r for r in rows) and len({r[field] for r in rows}) > 1:
            marks[0]["channels"][channel] = field
    design = dict(card=selected["id"], selected=(preferred or selected)["name"], options=options,
                  rationale=f"{intent.basis} {n:,} measured items. {selected['algorithm']}.",
                  primitives=grammar["primitives"], renderer=selected["renderer"], marks=marks,
                  grammar=grammar, interactions=["hover", "keyboard", "selection", "source records"])
    if "axis" in grammar:
        design["axis"] = grammar["axis"]
    return profile, choices, design
