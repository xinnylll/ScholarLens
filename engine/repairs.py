"""Literal, bounded source changes. SQL and JS still run through the original parsers."""

from collections import defaultdict
from dataclasses import dataclass, field
import re

from .serialization import fingerprint


def apply_edits(source, edits, *, sql=False):
    """All ranges refer to a single revision. Fail atomically on ambiguity or overlap."""
    ranges = []
    for edit in edits:
        before, after = edit["find"], edit["replace"]
        start = source.find(before)
        if (not before.strip() or start < 0 or source.find(before, start + 1) != -1 or before == after):
            raise ValueError("Use a changed, unique exact source fragment including adjacent context")
        ranges.append((start, start + len(before), after))
    ranges.sort()
    if any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
        raise ValueError("Overlapping edits. Use disjoint fragments from the active revision")
    removed = sum(end - start for start, end, _ in ranges)
    inserted = sum(len(text) for _, _, text in ranges)
    # A one-statement failed SQL query can itself be the smallest meaningful replacement.
    small_query = sql and len(source) <= 240
    if (not small_query and removed * 2 > len(source)) or removed > 3200 or inserted > 3600:
        raise ValueError("Patch too large. Correct only the faulty fragments")
    changes = []
    for start, end, text in reversed(ranges):
        changes.append(dict(line=source.count("\n", 0, start) + 1,
                            removed=end-start, inserted=len(text)))
        source = source[:start] + text + source[end:]
    return source, list(reversed(changes))


def apply_patch(original, patch, *, sql):
    """Return the new arguments and a code-free audit record. Never accept a replacement program."""
    changed = dict(original)
    ranges = {}
    if sql:
        grouped = defaultdict(list)
        for edit in patch.get("edits", []):
            grouped[edit.get("target", "queries"), edit["table"]].append(edit)
        for (target, name), edits in grouped.items():
            queries = dict(changed.get(target, {}))
            if name not in queries:
                raise ValueError(f"Missing editable query {target}.{name}")
            path = name if target == "queries" else "enrichments." + name
            queries[name], ranges[path] = apply_edits(queries[name], edits, sql=True)
            changed[target] = queries
        if patch.get("enrichments"):
            steps = changed.get("enrichments", {})
            if steps.keys() & patch["enrichments"].keys():
                raise ValueError("Use local edits for an existing enrichment")
            changed["enrichments"] = {**steps, **patch["enrichments"]}
        for key in ("operators", "method"):
            if key in patch:
                changed[key] = patch[key]
    else:
        changed["code"], ranges["code"] = apply_edits(original["code"], patch["edits"])
        if patch.get("expected"):
            changed["expected"] = patch["expected"]
    if changed == original:
        raise ValueError("No change was applied")
    return changed, dict(before=fingerprint(original), after=fingerprint(changed),
                         locations=ranges, fields=[k for k in changed if changed[k] != original.get(k)])


def locations(source, error):
    """Use parser lines when available, then bounded matches for the offending identifiers."""
    lines = source.splitlines()
    numbers = {int(number) for number in re.findall(r"\blines?\s+(\d{1,6})\b", error)}
    numbers = {n for n in numbers if 0 < n <= len(lines)}
    if not numbers:
        terms = {t for t in re.findall(r"[A-Za-z_]\w{2,}", error)
                 if t not in {"render", "the", "visible", "table", "mark", "rows", "from", "for"}}
        numbers.update(i for i, line in enumerate(lines, 1)
                       if terms.intersection(re.findall(r"[A-Za-z_]\w*", line)))
    if not numbers:
        numbers.update(i for i, line in enumerate(lines, 1)
                       if re.search(r"\b(mark|render|register)\s*\(", line))
    return [dict(line=i, source=lines[i-1][:350]) for i in sorted(numbers)[:6]]


@dataclass
class Repairs:
    """One shared allowance across all roles, including invalid arguments."""
    used: int = 0
    previous: dict = field(default_factory=dict)

    def next(self, stage, error, source=""):
        if self.used >= 3:
            raise ValueError("Stopped after three repairs. " + error[:350])
        self.used += 1
        prior = self.previous
        self.previous = dict(status="must_fix", stage=stage, repair=error[:550], round=self.used)
        if stage == prior.get("stage") and (error.startswith("patch_") or "fragment" in error):
            self.previous["original_issue"] = prior.get("original_issue", prior["repair"])
        if source:
            self.previous["locations"] = locations(source, error)
        return self.previous
