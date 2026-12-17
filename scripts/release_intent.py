"""Export an explicit allowlist from an audited, metered study. No API calls."""

import argparse
from html import escape
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from engine.frame import frame, offline
from tests.live_audit import DATA, audit_turn, check, public_audit, read, save, sha


def normalize_nonce(text):
    # The only fresh bytes in each export are three copies of one CSP token.
    matches = re.findall(r"nonce-([A-Za-z0-9_-]{22})\b", text)
    check(len(matches) == 1 and text.count(matches[0]) == 3, "unexpected CSP nonce")
    return text.replace(matches[0], "<nonce>")


def embedded(raw):
    """Keep generated code in an opaque inner sandbox. Forward only row indexes."""
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>Recorded figure</title>
<style>body{margin:0}iframe{display:block;width:100vw;height:100dvh;border:0}</style>
<iframe title="Interactive figure" sandbox="allow-scripts" referrerpolicy="no-referrer" srcdoc=\"""" + escape(raw) + """"></iframe>
<script>
const inner=document.querySelector('iframe')
addEventListener('message',event=>{
  if(event.source!==inner.contentWindow||event.origin!=='null'||event.data?.token!=='')return
  const {kind,payload}=event.data
  if(kind==='ready'||kind==='error')parent.postMessage({type:'recorded-view',kind},'*')
  if(kind!=='selection'||!payload||typeof payload!=='object')return
  const rows=Object.entries(payload)
  if(rows.length>5||!rows.every(([k,v])=>/^[a-zA-Z_]\\w*$/.test(k)&&Array.isArray(v)&&v.length<=3000&&
    v.every(i=>Number.isSafeInteger(i)&&i>=0)))return
  parent.postMessage({type:'recorded-view',kind,rows},'*')
})
</script></html>
"""


def clean(text):
    # Reject a release with credential-like tokens, machine paths or hidden output.
    check(not re.search(r"(?i)\bsk-[a-z0-9_-]{12,}|\bbearer\s+\S+|authorization\s*:|"
                        r"api[_-]?key[\"']?\s*[:=]|[A-Z]:\\+Users\\+|reasoning_content|\.cred\b|"
                        r"https?://[^/ ]+:[^/ ]+@", text), "private data in candidate release")


def ledger(home, dest):
    receipts = [read(p) for p in sorted((home / "receipts").glob("*.json"), key=lambda p:int(p.stem))]
    attempts = []
    for path in sorted(home.glob("q*-attempt-*/attempt.json")):
        attempt = read(path)
        items = read(path.with_name("trace.json"))
        attempt["repairs"] = [{"stage": t["stage"], "error": t["error"]}
                              for t in items if t["node"] == "Repair"]
        attempts.append(attempt)
    check(receipts and all(r["status"] != "reserved" for r in receipts), "unfinished request")
    save(dest / "attempts.json", attempts)
    save(dest / "receipts.json", receipts)
    return receipts


def export_turn(dest, folder, result, audit_file, turn):
    stem = f"q{turn}"
    doc = read(result)
    raw = (folder / "frame.html").read_bytes().decode()
    exported = (folder / "interactive.html").read_bytes().decode()
    check(normalize_nonce(exported) == normalize_nonce(offline(doc)), "changed offline export")
    check(normalize_nonce(raw) == normalize_nonce(frame(doc)), "changed renderer")
    for path, suffix in ((result, ".json"), (audit_file, ".audit.json"), (folder / "display.json", ".display.json"),
                         (folder / "interactive.html", ".html"), (folder / "figure.png", ".png")):
        (dest / (stem + suffix)).write_bytes(path.read_bytes())
    if turn == 1:
        (dest / "selection.png").write_bytes((folder / "selection.png").read_bytes())
    (dest / (stem + ".embed.html")).write_text(embedded(raw), "utf8", newline="\n")


def package(home, dest):
    receipts = ledger(home, dest)
    turns = []
    for turn in range(1, 4):
        stem = f"q{turn}"
        result = home / f"{stem}.json"
        if not result.exists():
            break
        audit_file = home / f"{stem}.audit.json"
        report = read(audit_file)
        number = report["attempt"]
        folder = home / f"{stem}-attempt-{number}"
        check(report == audit_turn(home, turn, number), "stale audit")
        check(sha(result) == report["study_sha256"], "edited result")
        export_turn(dest, folder, result, audit_file, turn)
        turns.append(turn)
    manifest(dest, turns, receipts)
    public_audit(dest)


def manifest(dest, turns, receipts, **context):
    for path in dest.iterdir():
        if path.suffix in (".json", ".html"):
            clean(path.read_text("utf8"))
    save(dest / "manifest.json", dict(
        mode="recorded live", snapshot=sha(DATA), turns=turns, **context,
        requests=len(receipts), responses=sum(r.get("http")==200 for r in receipts),
        reported_tokens=sum(r.get("usage",{}).get("total_tokens",0) for r in receipts),
        unknown_usage=sum("total_tokens" not in r.get("usage",{}) for r in receipts), cost_usd=None,
        files={f.name:sha(f) for f in sorted(dest.iterdir())}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--release", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"live-[a-z0-9-]{4,40}", args.study) or not re.fullmatch(r"v[0-9]+-[0-9]{8}", args.release):
        parser.error("Invalid study or release label")
    source = Path(".local/intent") / args.study
    output = Path("docs/agent-runs") / args.release
    check(source.is_dir() and not output.exists(), "source unavailable or version already exists")
    # Use a new directory. Older versions remain immutable.
    with TemporaryDirectory(dir=source) as temp:
        dest = Path(temp) / args.release
        dest.mkdir()
        package(source, dest)
        output.parent.mkdir(parents=True, exist_ok=True)
        dest.rename(output)
