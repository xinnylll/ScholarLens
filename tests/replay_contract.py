"""Re-execute the released model arguments against the current harness, entirely offline.

This test supplies recorded function replies at the transport boundary. SQL,
statistics, table reuse, the JavaScript policy, Chrome and the gate all run anew.
It never returns a saved result to a user, and never modifies the archive.
"""
import os
from unittest.mock import Mock, patch

from engine.agents import Run
from engine.artifacts import restore
from engine.data import prepare
from scripts.release_contract import RECORDS, read, verify
from tests.intent_audit import check


def replay(item, parent):
    turn = item["turn"]
    saved = read(RECORDS / f"q{turn}.json")
    folder = RECORDS / f"q{turn}-attempt-{item['attempt']}"
    records = iter(read(folder / "functions.json"))

    def supply(role, body):
        row = next(records, None)
        check(row is not None, "Unexpected extra call to " + role)
        name = body["tool_choice"]["function"]["name"]
        check(row["role"] == role and row["function"] == name, "Requested tool order")
        ordinal = row["ordinal"]
        receipt = read(RECORDS / "receipts" / f"{ordinal:02}.json")
        call = dict(id=f"fixture_{ordinal}", type="function",
                    function=dict(name=name, arguments=row["arguments"]))
        return Mock(status_code=200, json=lambda: dict(
            choices=[dict(finish_reason="tool_calls", message=dict(tool_calls=[call]))],
            usage=receipt["usage"]))

    # Access the preceding freshly executed turn, never its recorded tables.
    with patch("engine.agents.configuration", return_value=(
        dict(provider="fixture", model="offline-replay", live=True), "test-fixture-only", "https://invalid.example"
    )), patch.object(Run, "send", side_effect=supply), patch.dict(os.environ, {"SL_TOOL_MODE": "functions"}):
        actual = Run(saved["question"], parent, saved["selection"]).run()
    check(next(records, None) is None, "Unused recorded reply")
    for field in ("selection", "scope", "needs", "design", "queries", "operators", "enrichments", "lineage",
                  "hierarchy", "tables", "fingerprint", "artifacts", "contract", "caption", "code",
                  "calls", "tokens", "repairs", "libraries", "snapshot"):
        # Turn 1 predates the optional, empty post-operator query map.
        expected = saved.get(field, {}) if field == "enrichments" else saved[field]
        if field == "hierarchy" and expected is not None:
            # A new run has new identifiers. Preserve the complete hierarchy and
            # require the original and reproduced references to their own parents.
            check(expected["parent"] == saved["parent"] and parent is not None, "Recorded parent")
            expected = {**expected, "parent": parent["id"]}
        check(actual[field] == expected, f"Turn {turn}, changed {field}")
    for name, ref in actual["artifacts"].items():
        if ref["storage"] == "disk":
            check(restore(ref["id"]) == actual["tables"][name], "Disk table roundtrip")
    check(actual["gate"]["status"] in {"pass", "soft_optimize"}, "No factual or execution errors")
    for view, original in zip(actual["checks"]["views"], saved["checks"]["views"], strict=True):
        for field in ("width", "height", "marks", "visible", "bindings", "encodings"):
            check(view[field] == original[field], f"Turn {turn}, changed browser {field}")
        check(view["select"] and view["tooltip"] and view["keyboard_select"], "Interactive controls")
    if item.get("pair"):
        proof = next(event["execution"] for event in actual["trace"] if event["node"] == "Reuse")
        check(proof["parent"] == parent["id"] and proof["identical_rows_and_order"], "Actual parent identity")
        check(proof["new_queries"] == proof["new_operators"] == 0, "No recomputation")
    print("Re-executed", turn, actual["calls"], "fixture calls,", actual["checks"]["visible"],
          "visible marks,", actual["gate"]["status"])
    return actual


def main():
    release = verify()
    prepare()
    prior = None
    with patch("requests.sessions.Session.request", side_effect=AssertionError("HTTP disabled in replay")):
        for item in release["turns"]:
            prior = replay(item, prior)


if __name__ == "__main__":
    main()
