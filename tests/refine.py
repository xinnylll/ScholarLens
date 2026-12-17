"""Request a real layout revision based on visual inspection. Keep the original."""

from engine.agents import Run, dump
from pathlib import Path
import json

folder = Path("evidence/runs")
old = json.loads((folder / "network.json").read_text("utf8"))
prompt = "Improve this force-directed coauthor network on exactly the same tables. Disconnected authors currently drift too far. Add gentle forceX and forceY toward the center, stop and tick synchronously 300 times, then scale the final positions to fill the available width and height with padding. No ongoing animation. Preserve weighted selectable edges, selectable author circles, institution colors, label the eight leaders at 13 px, highlight neighbors on hover and allow zoom."
d = Run(prompt, old, None, lambda e: print(e["action"], e["detail"][:125], flush=True)).run()
assert d["fingerprint"] == old["fingerprint"]
Path(".local/revision.json").write_text(dump(d), encoding="utf8")

