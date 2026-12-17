"""Start a new, separately authorized follow-up ledger from an audited selection.

This offline protocol command never starts a run or searches for answers.
Only the first turn and its selection can cross the study boundary.
"""

import argparse
from pathlib import Path
import re

from engine.data import ROOT, STATE
from scripts.intent_live import read, write
from tests.live_audit import check, public_audit, sha


def anchor(source):
    source = Path(source)
    base = public_audit(source)
    check(1 in base["turns"], "missing source turn")
    report = read(source / "q1.audit.json")
    check(report["passed"] and report["selection"] and
          report["study_sha256"] == base["files"]["q1.json"], "unverified selection")
    return dict(release=source.name, turn=1, manifest_sha256=sha(source / "manifest.json"),
                study_sha256=report["study_sha256"], audit_sha256=sha(source / "q1.audit.json"),
                selection=report["selection"])


def start(source, home):
    reference = anchor(source)
    home.mkdir(parents=True, exist_ok=False)
    for name in ("q1.json", "q1.audit.json"):
        with (home / name).open("xb") as f:
            f.write((source / name).read_bytes())
    write(home / "inherited.json", reference)
    print("New ledger ready. Reused only the verified first turn and selection. No requests sent.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-release", required=True)
    parser.add_argument("--study", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"live-[a-z0-9-]{4,40}", args.study) or not re.fullmatch(r"v[0-9]+-[0-9]{8}", args.from_release):
        parser.error("Invalid study or release label")
    start(ROOT / "docs/agent-runs" / args.from_release, STATE / "intent" / args.study)
