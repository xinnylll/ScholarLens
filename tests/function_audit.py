"""Offline evidence checks for mandatory function calls and localized edits.

This module never runs model code. Renderer reconstruction only splices UTF-8 text.
"""

from hashlib import sha256
import json

from .intent_audit import check, fingerprint


def targets(rows):
    return [dict(table=r["table"], fields=r["fields"], count=r["count"]) for r in rows]


def verify_functions(doc, calls, outputs):
    trace = doc["trace"]
    model = [e for e in trace if "prompt_version" in e]
    check(len(model) == len(calls) == len(outputs), "one set of arguments per response")
    for evidence, call, record in zip(model, calls, outputs, strict=True):
        check(evidence["interface"] == "functions" and evidence["function"] == record["function"]
              == call["function"], "declared function name")
        check(record["ordinal"] == call["ordinal"] and record["role"] == call["role"], "argument identity")
        raw = record["arguments"]
        check(sha256(raw.strip().encode()).hexdigest() == call["content_sha256"], "argument checksum")
        if evidence["accepted"]:
            check(fingerprint(raw) == evidence["output_hash"], "argument trace hash")
    check(doc["repairs"] == len([e for e in trace if e["node"] == "Repair"]) <= 3, "repair budget")
    args = iter(outputs)
    active, patch, delivery = None, None, None
    for event in trace:
        if "prompt_version" in event:
            record = next(args)
            if not event["accepted"]:
                continue
            tool = event["function"]
            parsed = json.loads(record["arguments"])
            if tool == "verify_render":
                check(active is None, "only one full renderer")
                active = dict(expected=targets(parsed["expected"]), code=parsed["code"])
            elif tool == "patch_render":
                patch = parsed
            elif tool == "review_result":
                delivery = parsed
        elif event["node"] == "Patch" and event["stage"] == "visual":
            check(active and patch and "code" not in patch and event["before"] == fingerprint(active),
                  "renderer revision before local changes")
            program = active["code"]
            pieces = []
            for item in patch["edits"]:
                needle = item["find"]
                check(needle and program.count(needle) == 1, "unique source region")
                pos = program.index(needle)
                pieces.append((pos, pos+len(needle), item["replace"]))
            check(sum(end-start for start,end,_ in pieces)*2 <= len(program), "bounded edits")
            cursor = 0
            lines = []
            for start,end,value in sorted(pieces):
                check(start >= cursor, "disjoint changes")
                lines.extend([program[cursor:start], value])
                cursor = end
            active["code"] = "".join(lines) + program[cursor:]
            if patch.get("expected"):
                active["expected"] = targets(patch["expected"])
            check(event["after"] == fingerprint(active), "renderer revision after edits")
            patch = None
    check(active and doc["code"] == active["code"], "reconstructed renderer equality")
    expected = {row["table"]: row["count"] for row in active["expected"]}
    check(expected == {row["table"]: row["count"] for row in doc["contract"]["targets"]},
          "preflight target inventory")
    check(delivery and delivery["decision"] in ("pass","suggest") and doc["caption"] == delivery["caption"],
          "unchanged delivery")
    check(doc["gate"]["status"] in ("pass","soft_optimize") and not doc["gate"]["failures"],
          "no unresolved failure")
