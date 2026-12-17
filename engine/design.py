"""Machine-checkable plan contracts; technique names remain open vocabulary."""

import re

from .compute import catalog, require_outputs
from .data import identifier
from .vis.dependencies import required

TAGS = {"circle", "rect", "line", "path", "ellipse", "text", "polygon", "polyline", "g", "div", "button"}
CHANNELS = {"fill", "stroke", "strokeWidth", "opacity", "r", "x", "y", "width", "height"}


def _text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 1000


def validate_plan(plan):
    if not isinstance(plan, dict) or plan.get("mode") not in ("query", "reuse", "clarify"):
        raise ValueError("Planner must choose query, reuse or clarify")
    if not _text(plan.get("scope")):
        raise ValueError("Planner must explain the scope")
    if plan["mode"] == "clarify":
        return
    if not all(_text(plan.get(k)) for k in ("title", "goal")):
        raise ValueError("Missing title or objective")
    needs = plan.get("needs")
    allowed = {x["need"] for x in catalog().values()}
    if not isinstance(needs, list) or not all(_text(k) and k in allowed for k in needs):
        raise ValueError("Planner must declare analysis needs from the operator catalog")
    design = plan.get("design")
    if not isinstance(design, dict) or not _text(design.get("rationale")):
        raise ValueError("Planner must justify the selected design")
    options = design.get("options")
    selected = design.get("selected")
    if not isinstance(options, list) or not 2 <= len(options) <= 3:
        raise ValueError("Expected two or three design options")
    names = set()
    for option in options:
        if not isinstance(option, dict) or not all(_text(option.get(k)) for k in ("name", "basis")):
            raise ValueError("Each design needs a name and basis")
        name = option["name"]
        if name == selected:
            if option.get("rejection"):
                raise ValueError("Selected design cannot be rejected")
        elif not _text(option.get("rejection")):
            raise ValueError("Missing reason for rejecting an alternative")
        names.add(name)
    if not _text(selected) or selected not in names or len(names) != len(options):
        raise ValueError("Select exactly one distinct named option")
    calls = design.get("primitives")
    names = {s["alias"] for s in required(design).values()}
    if not isinstance(calls, list) or len(calls) > 8 or not all(
        _text(c) and c.split(".")[0] in names and re.fullmatch(r"[A-Za-z]\w*(?:\.[a-zA-Z]\w*)?", c)
        for c in calls
    ):
        raise ValueError("Declare available library calls or constructors, or [] for native geometry")
    marks = design.get("marks")
    if not isinstance(marks, list) or not 1 <= len(marks) <= 5:
        raise ValueError("Specify the primary mark contracts")
    keys = set()
    for mark in marks:
        if not isinstance(mark, dict) or not _text(mark.get("table")):
            raise ValueError("Declare a table for each mark")
        table = mark["table"]
        identifier(table)
        if table in keys or not _text(mark.get("tag")) or mark["tag"] not in TAGS:
            raise ValueError("Choose a valid primary element per distinct table")
        keys.add(table)
        channels = mark.get("channels", {})
        if not isinstance(channels, dict) or any(
            k not in CHANNELS or not _text(field) for k, field in channels.items()
        ):
            raise ValueError("Invalid mark channel or field")
    tree = design.get("hierarchy")
    if tree is not None and (
        not isinstance(tree, dict) or plan["mode"] != "reuse"
        or set(tree) != {"table", "field"} or not _text(tree["table"])
        or tree["table"] not in keys or not _text(tree["field"])
    ):
        raise ValueError("A hierarchy needs a marked, reused table and a computed grouping field")


def validate_inputs(plan, tables, lineage):
    """Resolve required measurements to executed operators and actual columns."""
    require_outputs(plan["needs"], lineage)
    design = plan["design"]
    observed = set()
    for mark in design["marks"]:
        table = mark["table"]
        if not tables.get(table):
            raise ValueError(f"Missing planned table {table}")
        for column in mark.get("channels", {}).values():
            if column not in tables[table][0]:
                raise ValueError(f"Missing planned field {table}.{column}")
            observed.add((table, column))
    tree = design.get("hierarchy")
    if tree:
        observed.add((tree["table"], tree["field"]))
    measures = catalog()
    checked = []
    for need in ("groups", "bridges"):
        if need not in plan["needs"]:
            continue
        bound = {x["table"] for x in lineage if measures[x["op"]]["need"] == need
                 and any((x["table"], f) in observed for f in x["fields"])}
        if not bound:
            raise ValueError(f"Design must use the computed {need} measurement")
        checked.append(bound)
    if len(checked) == 2 and not checked[0] & checked[1]:
        raise ValueError("Groups and bridges must use the same marked entities")
