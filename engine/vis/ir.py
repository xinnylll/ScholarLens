"""Typed contracts for curated knowledge and serializable design decisions."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .dependencies import REGISTRY, required
from .profile import DataProfiler

Renderer = Literal["svg", "html", "canvas", "webgl"]
Kind = Literal["table", "temporal", "network", "network+hierarchy", "hierarchy",
               "multivariate", "flow", "geo", "embedding"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Size(Contract):
    min: int = Field(ge=1)
    max: int = Field(ge=1)
    max_edges: int = Field(ge=0)

    def fits(self, n, edges):
        return ((n is None or self.min <= n <= self.max)
                and (not self.max_edges or edges is None or edges <= self.max_edges))


class Library(Contract):
    package: str
    version: str
    license: str
    bytes: int

    @model_validator(mode="after")
    def registered(self):
        expected = REGISTRY.get(self.package, {})
        if any(getattr(self, k) != expected.get(k) for k in ("version", "bytes", "license")):
            raise ValueError("Card metadata disagrees with the approved registry")
        return self


class Card(Contract):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{3,64}$")
    name: str = Field(min_length=1)
    abstractions: list[Kind] = Field(min_length=1)
    tasks: list[str] = Field(min_length=1)
    size: Size
    renderer: Renderer
    derivations: list[str]
    algorithm: str = Field(min_length=1)
    parameters: dict
    libraries: list[Library]
    objectives: list[str] = Field(min_length=1)
    pitfalls: list[str] = Field(min_length=1)
    api: list[str] = Field(min_length=1, max_length=15)
    references: list[str] = Field(min_length=1)
    signals: list[str]

    @model_validator(mode="after")
    def validate_bounds(self):
        if self.size.min > self.size.max or any("\n" in line for line in self.api):
            raise ValueError("Invalid scale or API hints")
        return self


class Option(Contract):
    name: str
    basis: str
    rejection: str = ""
    card: str | None = None
    score: float | None = None


class Technique(Contract):
    status: Literal["curated", "proposed"]
    id: str | None
    name: str
    rationale: str
    options: list[Option] = Field(min_length=2, max_length=3)
    proposal: str | None


class VisIR(Contract):
    version: int = 1
    task: dict
    data_abstraction: dict
    derived_structures: list[str]
    technique: Technique
    renderer: Renderer
    libraries: list[str]
    encodings: dict[str, dict[str, str]]
    interactions: list[str]
    quality_objectives: list[str]
    provenance: list[dict]
    parent: str | None


def choose(design, candidates):
    """Reject invented identifiers and unavailable packages before SQL or rendering."""
    cards = {item["id"]: item for item in candidates}
    choice = design.get("card")
    if choice is None:
        if not isinstance(design.get("proposal"), str) or not design["proposal"].strip():
            raise ValueError("Choose a retrieved card or justify a proposed design")
    elif not isinstance(choice, str) or choice not in cards:
        raise ValueError("The selected technique must occur in the retrieved candidates")
    elif design.get("proposal"):
        raise ValueError("A proposal cannot also claim a curated choice")
    selected = cards.get(choice)
    if selected:
        if "libraries" not in design:
            design["libraries"] = [lib["package"] for lib in selected["libraries"]]
        if not {lib["package"] for lib in selected["libraries"]} <= required(design).keys():
            raise ValueError("Chosen dependencies are incomplete")
        if design.get("renderer", selected["renderer"]) != selected["renderer"]:
            raise ValueError("Renderer differs from the selected card")
    for option in design["options"]:
        cid = option.get("card")
        if cid and cid not in cards:
            raise ValueError("Alternative refers to an unretrieved technique")
        if option["name"] == design["selected"] and cid and cid != choice:
            raise ValueError("Conflicting technique identifiers")
    return selected


def compile_ir(plan, retrieved, card, tables, operators, parent=None, network=None):
    design = plan["design"]
    observed = DataProfiler.observe(tables, operators, network=network)
    items = observed["nodes"] or max(len(tables[m["table"]]) for m in design["marks"])
    if card and not Size(**card["size"]).fits(items, observed["edges"]):
        raise ValueError("Measured result exceeds the planned scale. Preserve scope and choose a compatible design.")
    scores = {r["id"]: r["score"] for r in retrieved}
    options = []
    for opt in design["options"]:
        cid = design.get("card") if opt["name"] == design["selected"] else opt.get("card")
        options.append(Option(name=opt["name"], basis=opt["basis"], rejection=opt.get("rejection", ""),
                              card=cid, score=scores.get(cid)))
    technique = Technique(status="curated" if card else "proposed", id=design.get("card"),
                          name=design["selected"], rationale=design["rationale"],
                          options=options, proposal=design.get("proposal"))
    return VisIR(
        task=design.get("task", {"goal": plan["goal"], "needs": plan["needs"]}),
        data_abstraction=observed,
        derived_structures=[o["op"] for o in operators] + (["group hierarchy"] if design.get("hierarchy") else []),
        technique=technique, renderer=card["renderer"] if card else design.get("renderer", "svg"),
        libraries=list(required(design)),
        encodings={m["table"]: m.get("channels", {}) for m in design["marks"]},
        interactions=design.get("interactions", ["hover", "selection"]),
        quality_objectives=card["objectives"] if card else design.get("objectives", []),
        provenance=[dict(table=m["table"], key=m.get("key"), index="source row",
                         tag=m["tag"]) for m in design["marks"]], parent=parent,
    ).model_dump()


if __name__ == "__main__":
    import json
    Path(__file__).with_name("schema.json").write_text(
        json.dumps(VisIR.model_json_schema(), ensure_ascii=False, indent=2) + "\n", "utf8", newline="\n"
    )
