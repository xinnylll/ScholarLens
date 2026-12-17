"""Local, deterministic retrieval. Card content never supplies executable code."""

import json
import re
from math import sqrt
from pathlib import Path

DIRECTORY = Path(__file__).parent / "techniques"


def catalog(directory=None):
    from .ir import Card
    cards = {}
    for file in sorted((directory or DIRECTORY).glob("*.yaml")):
        # JSON syntax is an intentionally small, unambiguous subset of YAML 1.2.
        card = Card.model_validate(json.loads(file.read_text("utf8")))
        if card.id in cards or file.stem != card.id:
            raise ValueError(f"Duplicate or mismatched card ID in {file.name}")
        cards[card.id] = card
    return cards


def terms(text):
    latin = re.findall(r"[a-z0-9]+", text.casefold())
    han = re.findall(r"[\u3400-\u9fff]{2,}", text)
    return set(latin + [token[i:i+2] for token in han for i in range(len(token)-1)])


def retrieve(question, profile, available, k=5, directory=None):
    return rank(question, profile, available, (c.model_dump() for c in catalog(directory).values()), k)


def fits(size, n, edges):
    return ((n is None or size["min"] <= n <= size["max"])
            and (not size["max_edges"] or edges is None or edges <= size["max_edges"]))


def rank(question, profile, available, cards, k=5):
    """Hard filters, then a sparse term-vector cosine and declared task matches."""
    kinds = profile["abstractions"]
    question_terms = terms(question)
    ranked = []
    for card in cards:
        if profile.get("required") and profile["required"] not in card["abstractions"]:
            continue
        matches = [kind for kind in kinds if kind in card["abstractions"]]
        if not matches or not fits(card["size"], profile["items"], profile["edges"]):
            continue
        if any(lib["package"] not in available for lib in card["libraries"]):
            continue
        matched_tasks = sorted(set(card["tasks"]) & set(profile["tasks"]))
        keywords = terms(" ".join([card["name"], *card["signals"]]))
        common = sorted(question_terms & keywords)
        cosine = len(common) / sqrt(max(1, len(question_terms) * len(keywords)))
        # Feasible sizes are necessary. Prefer lower-cost graphics when small.
        scale_fit = 1 if profile["items"] is not None else 0
        penalty = int(card["renderer"] == "webgl" and (profile["items"] or 0) < 500)
        score = 5 - min(4, kinds.index(matches[0])) + (len(matches)-1) + 2*len(matched_tasks) + 8*cosine + scale_fit - penalty
        ranked.append(dict(**card, score=round(score, 6), matched=dict(
            abstractions=matches, tasks=matched_tasks, terms=common, size_source=profile["scale_source"],
            cosine=round(cosine, 6))))
    return sorted(ranked, key=lambda c: (-c["score"], c["id"]))[:k]


def shortlist(cards):
    fields = ("id", "name", "renderer", "abstractions", "tasks", "size", "derivations",
              "libraries", "objectives", "pitfalls", "matched", "score")
    return [{k: row[k] for k in fields} for row in cards]
