"""Compile method-independent mark contracts from compatible data cards."""

from pathlib import Path

from ..compute import catalog as operators
from ..design import validate_inputs, validate_plan
from ..vis.dependencies import available
from ..vis.ir import choose, compile_ir
from ..vis.retrieval import catalog, shortlist
from .encoding import encoding

PROGRAM = Path(__file__).with_name("render.js")


def compile_design(intent, result, question="", parent=None, *, directory=None):
    cards = (c.model_dump() for c in catalog(directory).values())
    profile, choices, design = encoding(intent, result, question, cards, available())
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
