"""Publish an authenticated parent and three freshly metered results offline."""

import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from scripts.fork_intent import anchor
from scripts.release_intent import export_turn, ledger, manifest
from tests.live_audit import check, read, sha
from tests.recorded_sources import verify_sources
from tests.revision_audit import audit_turn, public_audit


def package(home, source, dest):
    ref = read(home / "inherited.json")
    check(ref == anchor(source), "parent changed")
    for name in ("q1.json", "q1.audit.json"):
        check(sha(home / name) == sha(source / name), "changed parent or selection")
    for name in read(source / "manifest.json")["files"]:
        if name.startswith("q1.") or name == "selection.png":
            (dest / name).write_bytes((source / name).read_bytes())
    receipts = ledger(home, dest)
    verify_sources(read(dest / "attempts.json"), receipts)
    for turn in (2, 3, 4):
        report_file = home / f"q{turn}.audit.json"
        report = read(report_file)
        result = home / f"q{turn}.json"
        number = report["attempt"]
        check(report == audit_turn(home, turn, number) and report["study_sha256"] == sha(result),
              "edited result or stale audit")
        export_turn(dest, home / f"q{turn}-attempt-{number}", result, report_file, turn)
    manifest(dest, [1, 2, 3, 4], receipts, protocol="followup-1", inherited=ref,
             new_turns=[2, 3, 4], standalone=[4])


def release(home, output):
    check(home.is_dir() and not output.exists(), "missing study or version already present")
    label = read(home / "inherited.json")["release"]
    check(re.fullmatch(r"v[0-9]+-[0-9]{8}", label), "invalid source label")
    source = output.parent / label
    with TemporaryDirectory(dir=home) as temp:
        dest = Path(temp) / output.name
        dest.mkdir()
        package(home, source, dest)
        # Keep all pre-publication checks in scratch, including the relative reference.
        from shutil import copytree
        copytree(source, Path(temp) / label)
        public_audit(dest)
        dest.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--release", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"live-[a-z0-9-]{4,40}", args.study) or not re.fullmatch(r"v[0-9]+-[0-9]{8}", args.release):
        parser.error("Invalid study or release label")
    release(Path(".local/intent") / args.study, Path("docs/agent-runs") / args.release)
