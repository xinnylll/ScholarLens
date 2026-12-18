"""Capability names expose existing tools. The schema contains no visualization choices."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .gates import Arguments, Expected, Name, Render
from .invocation import Function
from .vis.ir import Option, Renderer


class Extensible(BaseModel):
    model_config = ConfigDict(strict=True, extra="allow")


class Mark(Extensible):
    table: Name
    tag: Name
    channels: dict[Name, Name] = Field(default_factory=dict,
        description="Only non-null columns available from the query, registered operators or later SQL enrichment")


class Design(Extensible):
    options: list[Option] = Field(min_length=2, max_length=3)
    selected: Name
    rationale: str
    card: Name | None = None
    proposal: str | None = None
    # Match the optional fields consumed later by VisIR, before any data is read.
    task: dict | None = None
    interactions: list[str] | None = None
    objectives: list[str] | None = None
    renderer: Renderer | None = None
    libraries: list[Name] | None = None
    primitives: list[Name] = Field(max_length=8)
    marks: list[Mark] = Field(min_length=1, max_length=5)


class Plan(Extensible):
    # validate_plan enforces the conditional requirements for a non-clarification.
    mode: Literal["query", "reuse", "clarify"]
    scope: str
    title: str | None = None
    goal: str | None = None
    needs: list[Name] | None = None
    design: Design | None = None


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
REVISE_DESIGN = Function("revise_design", "Correct only the visual design at the measured scale. Keep the same "
                         "primary tables, exclusions and hierarchy. No queries or changes to scope.", Design)
PREPARE = Function("execute_readonly", "Run ordered read-only SQL and requested registered operators.", Preparation)
DRAW = Function("verify_render", "Render and measure new JavaScript against the supplied rows.", Render)
FIX_DATA = Function("patch_analysis", "Edit the active query or operator arguments and execute again.", DataPatch)
FIX_DRAW = Function("patch_render", "Apply local edits and verify the same figure again.", RenderPatch)
DELIVER = Function("review_result", "Deliver a caption or report a located factual mismatch.", Delivery)
