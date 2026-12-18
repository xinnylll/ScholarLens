"""Capability names expose existing tools. The schema contains no visualization choices."""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .gates import Arguments, Expected, Name, Render
from .invocation import ArgumentError, Function
from .vis.ir import Option, Renderer


class Extensible(BaseModel):
    model_config = ConfigDict(strict=True, extra="allow")


class Mark(Extensible):
    table: Name
    tag: Name
    scales: dict[Name, dict] | None = Field(default=None,
        description="Per-channel scales. Selective color requires type=highlight, values=[exact field values], color=#RRGGBB.")
    channels: dict[Name, Name] = Field(default_factory=dict,
        description="Only non-null columns available from the query, registered operators or later SQL enrichment")


class DesignMetadata(Arguments):
    task: dict | None = None
    interactions: list[str] | None = Field(default=None, description="Array of interaction descriptions, one string per action")
    objectives: list[str] | None = None


class Design(DesignMetadata):
    model_config = ConfigDict(extra="allow")
    options: list[Option] = Field(min_length=2, max_length=3)
    selected: Name
    rationale: str
    card: Name | None = None
    proposal: str | None = None
    renderer: Renderer | None = None
    libraries: list[Name] | None = None
    primitives: list[Name] = Field(max_length=8)
    marks: list[Mark] = Field(min_length=1, max_length=5)


class Plan(Extensible):
    # validate_plan enforces the conditional requirements for a non-clarification.
    mode: Literal["query", "reuse", "clarify"]
    edit_previous: bool = Field(default=False,
        description="Choose true for a local edit to prior_figure when can_edit is true and mode is reuse.")
    scope: str
    title: str | None = None
    goal: str | None = None
    needs: list[Name] | None = None
    design: Design | None = None


class DependencyDecision(Arguments):
    approve: bool
    reason: str = Field(min_length=1, max_length=500)


class Preparation(Arguments):
    queries: dict[Name, str] = Field(default_factory=dict)
    method: str = Field(min_length=1)
    operators: list[dict] = Field(default_factory=list)
    projection: str | None = None
    enrichments: dict[Name, str] = Field(default_factory=dict,
        description="Optional SQL after operators. Existing target name maps to SELECT t.*, expression AS new_field "
                    "FROM prev_target t ... ORDER BY t.rowid. Use prev_ names for all computed inputs.")


class Delivery(Arguments):
    decision: Literal["pass", "suggest", "sql", "visual"]
    note: str = Field(min_length=1)
    caption: str
    location: str | None = None


class Edit(Arguments):
    find: str = Field(min_length=1, description="A short exact, unique fragment from the active source")
    replace: str = Field(description="Only the corrected fragment, without Markdown")


class SqlEdit(Edit):
    table: Name
    target: Literal["queries", "enrichments"] = "queries"


class DataPatch(Arguments):
    edits: list[SqlEdit] = Field(default_factory=list, max_length=5)
    enrichments: dict[Name, str] = Field(default_factory=dict,
        description="Add a missing step after operators. Use edits for any existing statement.")
    operators: list[dict] | None = None
    method: str | None = None


class RenderPatch(Arguments):
    edits: list[Edit] = Field(max_length=6)
    expected: list[Expected] | None = Field(default=None, min_length=1, max_length=5)


PLAN = Function("declare_plan", "Check scope, data requirements and design choices.", Plan)
FIX_METADATA = Function("patch_metadata", "Supply only the named invalid metadata field. Keep all other fields "
                        "unchanged. Do not return a new plan.", DesignMetadata)
CONFIRM_DEPENDENCY = Function("confirm_dependency", "Decide whether the single verified local package supplied "
                              "in candidate supports the chosen method. Approve only to supply that missing "
                              "dependency to the same program. Decline if its use conflicts with the request "
                              "or method. Leave scope, code, data and encodings unchanged.", DependencyDecision)
REVISE_DESIGN = Function("revise_design", "Correct only the visual design at the measured scale. Keep the same "
                         "primary tables, exclusions and hierarchy. No queries or changes to scope.", Design)
PREPARE = Function("execute_readonly", "Run ordered read-only SQL and requested registered operators.", Preparation)
DRAW = Function("verify_render", "Render and measure new JavaScript against the supplied rows.", Render)
FIX_DATA = Function("patch_analysis", "Edit the active query or operator arguments and execute again.", DataPatch)
FIX_DRAW = Function("patch_render", "Apply local edits and verify the same figure again.", RenderPatch)
DELIVER = Function("review_result", "Deliver a caption or report a located factual mismatch.", Delivery)


def editable_metadata(error):
    """A draft is reusable only when dropping one optional field restores a typed plan."""
    if not isinstance(error, ArgumentError) or error.location[:1] != ("design",) or len(error.location) < 2:
        return None
    field = error.location[1]
    if field not in DesignMetadata.model_fields:
        return None
    try:
        draft = json.loads(error.draft)
        invalid = draft["design"].pop(field)
        valid = Plan.model_validate(draft).model_dump(exclude_none=True, exclude_unset=True)
    except (KeyError, ValueError, TypeError, AttributeError, RecursionError):
        return None
    if valid.get("mode") != "clarify":
        return valid, field, invalid
    return None
