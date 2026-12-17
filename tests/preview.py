"""Serve the latest audited mock and read-only copies of the original examples."""

import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from engine import server
from engine.data import META, STATE
from tests.intent_audit import read


def studies():
    home = STATE / "intent"
    index = home / "latest-mock.json"
    if not index.exists():
        raise SystemExit("No local rehearsal. Run npm run study:intent before the preview.")
    directory = read(index)["directory"]
    if not re.fullmatch(r"mock-\d{8}T\d{6}Z-[a-f0-9]{8}", directory):
        raise SystemExit("Unrecognized rehearsal directory.")
    folder = home / directory
    log = read(folder / "manifest.json")
    if (log.get("status") != "audited" or log.get("mode") != "scripted mock"
            or log.get("snapshot") != META["sha256"] or len(log["turns"]) != 3):
        raise SystemExit("The preview requires a completed rehearsal on the current snapshot.")
    for i, turn in enumerate(log["turns"], 1):
        doc = read(folder / f"q{i}.json")
        if (not doc.get("mock") or doc["calls"] or doc["id"] != turn["id"]
                or doc["snapshot"] != log["snapshot"] or doc["fingerprint"] != turn["fingerprint"]):
            raise SystemExit("Study mismatch.")
        yield doc


def main():
    # This process can replay linked SQL. Fresh model requests are disabled.
    for key in ("DASHSCOPE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "SL_ENDPOINT"):
        os.environ.pop(key, None)
    docs = list(studies())
    with TemporaryDirectory(prefix="preview-", dir=STATE) as tmp:
        server.STORE = Path(tmp) / "history.sqlite"
        server.init()
        for doc in docs:
            server.save(doc)
        try:
            server.main()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
