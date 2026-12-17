"""Compile method-independent mark contracts from compatible data cards."""

from copy import deepcopy
from pathlib import Path

from ..compute import catalog as operators
from ..design import validate_inputs, validate_plan
from ..vis.dependencies import available
from ..vis.ir import choose, compile_ir
from ..vis.profile import DataProfiler
from ..vis.retrieval import retrieve, shortlist
from .reader import require

PROGRAM = Path(__file__).with_name("render.js")


def compile_design(intent, result, question="", parent=None, *, directory=None):
    observed = DataProfiler.observe(result.tables, result.operators, network=result.network)
    n = observed["nodes"] or max(observed["rows"].values())
    kinds = list(dict.fromkeys(intent.spec["abstract"] + observed["abstractions"]))
    profile = dict(observed, tasks=intent.spec["tasks"], abstractions=kinds,
                   items=n, reasons=[intent.basis], scale_source="measured local result")
    # All eligible cards are ranked. A local binding must explicitly accept
    # these measured roles. No code path depends on the id or filename.
    ranked = retrieve(question, profile, available(), k=128, directory=directory)
    selected = next((r for r in ranked if r["parameters"].get("local", {}).get("accepts") == result.semantics), None)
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
    grammar = deepcopy(selected["parameters"]["local"])
    grammar["titles"] = result.axes
    marks = grammar["marks"]
    for channel, field in grammar.get("optional", {}).items():
        rows = result.tables[marks[0]["table"]]
        if all(field in r for r in rows) and len({r[field] for r in rows}) > 1:
            marks[0]["channels"][channel] = field
    design = dict(card=selected["id"], selected=selected["name"], options=options,
                  rationale=f"{intent.basis} {n:,} measured items. {selected['algorithm']}.",
                  primitives=grammar["primitives"], renderer=selected["renderer"], marks=marks,
                  grammar=grammar, interactions=["hover", "keyboard", "selection", "source records"])
    if "axis" in grammar:
        design["axis"] = grammar["axis"]
    needs = [operators()[spec["op"]]["need"] for spec in result.operators]
    plan = dict(mode="query", title=result.title, scope=f"{len(intent.indices):,} local source rows",
                goal=intent.spec["label"], design=design, needs=needs)
    card = choose(design, choices)
    validate_plan(plan)
    validate_inputs(plan, result.tables, result.lineage)
    candidates = shortlist(choices)
    ir = compile_ir(plan, candidates, card, result.tables, result.operators, parent, result.network)
    return dict(design=design, profile=profile, candidates=candidates, card=card, vis_ir=ir, needs=needs,
                code=PROGRAM.read_text("utf8"), algorithm=card["algorithm"])
