"""Machine-checkable plan contracts; technique names remain open vocabulary."""

import math
import re

from .compute import catalog, require_outputs
from .data import identifier
from .vis.dependencies import required

TAGS = {"circle", "rect", "line", "path", "ellipse", "text", "polygon", "polyline", "g", "div", "button", "canvas"}
CHANNELS = {"fill", "stroke", "strokeWidth", "opacity", "r", "x", "y", "width", "height"}


def mark_policy():
    """Describe only the channels and direct primitive calls that can be checked."""
    return dict(tags=sorted(TAGS), channel_keys=sorted(CHANNELS),
                observable_primitives=["Alias()", "new Alias()", "Alias.method()"],
                tracked_as_calls=dict(nested_methods=False, passing_a_reference=False))


def _text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 1000


def validate_plan(plan):
    if not isinstance(plan, dict) or plan.get("mode") not in ("query", "reuse", "clarify"):
        raise ValueError("Planner must choose query, reuse or clarify")
    if plan.get("edit_previous") and plan["mode"] != "reuse":
        raise ValueError("An edit of the previous renderer requires reuse")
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
        if "labelField" in mark and not _text(mark["labelField"]):
            raise ValueError("A direct label needs a field name")
        _check_scales(mark)
    axis = design.get("axis")
    if axis is not None:
        if (not isinstance(axis, dict) or any(type(axis[k]) is not bool for k in
                ("discrete", "magnitude", "compare") if k in axis)
                or "domain" in axis and not _pair(axis["domain"])):
            raise ValueError("Invalid axis contract")
        if axis.get("compare") and (not isinstance(axis.get("interval"), list)
                                   or len(axis["interval"]) != 2 or not all(map(_text, axis["interval"]))):
            raise ValueError("Comparison requires named interval endpoints")
    tree = design.get("hierarchy")
    if tree is not None and (
        not isinstance(tree, dict) or plan["mode"] != "reuse"
        or set(tree) != {"table", "field"} or not _text(tree["table"])
        or tree["table"] not in keys or not _text(tree["field"])
    ):
        raise ValueError("A hierarchy needs a marked, reused table and a computed grouping field")


def _pair(values):
    return (isinstance(values, list) and len(values) == 2 and values[0] != values[1]
            and all(type(v) in (float, int) and math.isfinite(v) for v in values))


def _check_highlight(scale):
    values, color = scale.get("values"), scale.get("color")
    if (set(scale) != {"type", "values", "color"} or not isinstance(values, list)
            or not 1 <= len(values) <= 128
            or not all(_text(v) or type(v) in (int, float) and math.isfinite(v) for v in values)
            or len(set(values)) != len(values)):
        raise ValueError("A highlight needs distinct, non-null field values and one color")
    rgb = re.fullmatch(r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", str(color), re.I)
    if not (re.fullmatch(r"#[0-9a-fA-F]{6}", str(color)) or rgb and max(map(int, rgb.groups())) <= 255):
        raise ValueError("Use an opaque highlight color in #RRGGBB or rgb(r, g, b)")


def _check_scales(mark):
    excluded = mark.get("excluded", [])
    if not isinstance(excluded, list) or not all(
        isinstance(e, dict) and e.get("kind") in ("aggregate", "filter")
        and type(e.get("index")) is int and e["index"] >= 0 and _text(e.get("reason"))
        for e in excluded
    ):
        raise ValueError("Excluded rows require explicit index, kind and reason")
    scales = mark.get("scales", {})
    if not isinstance(scales, dict) or not scales.keys() <= mark.get("channels", {}).keys():
        raise ValueError("Each readback scale must reference a declared channel")
    for channel, scale in scales.items():
        if not isinstance(scale, dict):
            raise ValueError("Invalid scale")
        if channel in ("fill", "stroke"):
            if scale.get("type") == "highlight":
                _check_highlight(scale)
            elif not isinstance(scale.get("palette"), dict):
                raise ValueError("Expected category palette")
            continue
        if (scale.get("type") not in ("linear", "sqrt") or not _pair(scale.get("domain"))
                or not _pair(scale.get("range")) or scale["type"] == "sqrt" and min(scale["domain"]) < 0
                or type(scale.get("tolerance", 0)) not in (float, int)
                or not 0 <= scale.get("tolerance", 0) <= abs(scale["domain"][1]-scale["domain"][0])*0.01):
            raise ValueError("Invalid scale domain, range or readback tolerance")


def validate_inputs(plan, tables, lineage):
    """Resolve required measurements to executed operators and actual columns."""
    require_outputs(plan["needs"], lineage)
    design = plan["design"]
    observed = set()
    for mark in design["marks"]:
        table = mark["table"]
        if not tables.get(table):
            raise ValueError(f"Missing planned table {table}")
        if any(e["index"] >= len(tables[table]) for e in mark.get("excluded", [])):
            raise ValueError("Excluded row outside result")
        for channel, scale in mark.get("scales", {}).items():
            if scale.get("type") == "highlight":
                field = mark["channels"][channel]
                domain = {row.get(field) for row in tables[table]}
                if None in domain or not set(scale["values"]) < domain:
                    raise ValueError(f"{table}.{field} highlight needs existing targets and non-targets")
        label = mark.get("labelField")
        if label and label not in tables[table][0]:
            raise ValueError(f"Missing label field {table}.{label}")
        for column in mark.get("channels", {}).values():
            if column not in tables[table][0]:
                raise ValueError(f"Missing planned field {table}.{column}")
            if all(row.get(column) is None for row in tables[table]):
                raise ValueError(f"{table}.{column} has only nulls. Compute it or use a post-operator enrichment")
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
