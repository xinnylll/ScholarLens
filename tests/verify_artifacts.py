"""Audit hashes and produce stand-alone interactive figures from the recorded runs."""

import json, hashlib
from pathlib import Path
from engine.frame import offline
from engine.agents import fingerprint

frozen = Path("evidence/extra")
manifest = json.loads((frozen / "frozen.json").read_text("utf8"))
for path, expected in manifest.items():
    file = Path(path)
    digest = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
    if digest(file) != expected:
        assert digest(frozen / (file.name + ".before")) == expected
        print("Archived pre-polish source", path)
out = Path(".local/verified-interactive")
out.mkdir(exist_ok=True)
for p in Path("evidence/gallery").glob("*.json"):
    d = json.loads(p.read_text("utf8"))
    assert fingerprint(d["tables"]) == d["fingerprint"], p
    (out / (p.stem + ".html")).write_text(offline(d), encoding="utf8")
    print(
        p.stem, d["model"], d["fingerprint"], d["calls"], d["tokens"], d["history"][-1]["seconds"]
    )
