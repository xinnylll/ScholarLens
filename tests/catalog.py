"""Optional display-only revision for the recorded gallery. Raw generations stay intact."""

from pathlib import Path
import json
from engine.agents import dump

folder = Path("evidence")
read = lambda name: json.loads((folder / name).read_text("utf8"))
d = read("runs/network.json")
rev = read("revision.json")
assert rev["tables"] == d["tables"] and rev["parent"] == d["id"]
dst = folder / "gallery"
dst.mkdir(exist_ok=True)
for k in ("years", "bundle"):
    (dst / (k + ".json")).write_text(dump(read("runs/" + k + ".json")), encoding="utf8")
d["displayRevision"] = {
    k: rev[k] for k in ["id", "question", "created", "model", "parent", "fingerprint"]
}
offset = d["history"][-1]["seconds"]
d["history"].append(
    dict(role="User", action="Recorded display revision", detail=rev["question"], seconds=offset)
)
d["history"].extend(dict(e, seconds=round(offset + e["seconds"], 1)) for e in rev["history"])
for key in ["code", "checks", "caption", "algorithm"]:
    d[key] = rev[key]
for k in ["calls", "tokens"]:
    d[k] += rev[k]
(dst / "network.json").write_text(dump(d), encoding="utf8")
# The browser export can drop a decimal in a float such as 39.0. Replay SQL
# and require exact numeric equality plus the original digest before packaging.
from engine.agents import fingerprint
from engine.data import prepare, query

prepare()
for key in ["detail", "linked", "matrix", "scope"]:
    item = read("extra/" + key + ".json")
    if fingerprint(item["tables"]) != item["fingerprint"]:
        tables = query(item["queries"])
        assert tables == item["tables"] and fingerprint(tables) == item["fingerprint"]
        item["tables"] = tables
    (dst / (key + ".json")).write_text(dump(dict(item, archived=True)), encoding="utf8")
