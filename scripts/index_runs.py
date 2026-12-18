"""Build a content-addressed index of immutable, previously published live runs."""

from hashlib import sha256
import json
from pathlib import Path

from tests.revision_audit import public_audit

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "docs/agent-runs"
LATEST = ARCHIVES / "v4-20261218"
OUTPUT = ROOT / "runs/baseline.json"


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def index():
    # The existing independent audit recursively checks the inherited source.
    latest = public_audit(LATEST)
    releases, attempts = [], []
    for home in (ARCHIVES / latest["inherited"]["release"], LATEST):
        rows = load(home / "receipts.json")
        releases.append(dict(release=home.name, path=home.relative_to(ROOT).as_posix(),
                             manifest_sha256=digest(home / "manifest.json"),
                             receipts_sha256=digest(home / "receipts.json"),
                             attempts_sha256=digest(home / "attempts.json")))
        for attempt in load(home / "attempts.json"):
            key = attempt["run_id"]
            calls = [r for r in rows if r["run_id"] == key]
            attempts.append(dict(release=home.name, run_id=key, turn=attempt["turn"],
                                 attempt=attempt["attempt"], status=attempt["status"],
                                 failure=attempt.get("failure"), reason=attempt.get("reason"),
                                 repairs=attempt["repairs"], elapsed_s=attempt["elapsed_s"],
                                 requests=[dict(ordinal=r["ordinal"], role=r["role"],
                                                http=r.get("http"), ms=r.get("duration_ms"),
                                                tokens=r.get("usage", {}).get("total_tokens"),
                                                response_sha256=r.get("content_sha256")) for r in calls]))
    results = []
    for turn in latest["turns"]:
        stem = f"q{turn}"
        result = load(LATEST / (stem + ".json"))
        original, = [a for a in attempts if a["run_id"] == result["id"]]
        results.append(dict(turn=turn, question=result["question"], design=result["design"]["selected"],
                            model=result["model"], run_id=result["id"], parent=result.get("parent"),
                            recorded_in=original["release"], fingerprint=result["fingerprint"],
                            marks=result["checks"]["marks"], selection=result.get("selection"),
                            files={k: latest["files"][k] for k in (stem+".json", stem+".audit.json", stem+".html")}))
    calls = [r for a in attempts for r in a["requests"]]
    return dict(mode="historical-live", snapshot=latest["snapshot"], releases=releases, turns=results,
                requests=len(calls), reported_tokens=sum(r["tokens"] or 0 for r in calls),
                unknown_usage=sum(r["tokens"] is None for r in calls), cost_usd=None, attempts=attempts)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate only the index")
    args = parser.parse_args()
    data = index()
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    if args.write:
        OUTPUT.write_bytes(raw)
    if OUTPUT.read_bytes() != raw:
        raise SystemExit("Historical run index differs from the checked releases")
    print(len(data["attempts"]), "attempts,", data["requests"], "reservations,", data["reported_tokens"],
          "reported tokens,", data["unknown_usage"], "unknown")
