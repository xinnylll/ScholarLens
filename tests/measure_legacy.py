"""Supply explicit analysis metadata to unchanged historic renderers."""

from pathlib import Path
import json

from engine.agents import fingerprint
from engine.frame import frame


def fixture(name):
    data = json.loads(Path("evidence/gallery", name + ".json").read_text("utf8"))
    assert data["fingerprint"] == fingerprint(data["tables"])
    if name == "years":
        network = None
        marks = [dict(table="collab_share", tag="circle", channels={"y": "share_pct"})]
        axis = dict(discrete=True, compare=True)
    else:
        network = dict(table="top_authors", key="author_id", edges="coauthor_links",
                       source="source_id", target="target_id", weight="weight")
        marks = [
            dict(table="top_authors", tag="circle"),
            dict(table="coauthor_links", tag="line" if name == "network" else "path",
                 channels={"strokeWidth": "weight"}),
        ]
        axis = {}
    return dict(html=frame(data), tables=data["tables"], fingerprint=data["fingerprint"],
                design=dict(marks=marks, axis=axis, primitives=[]), network=network)


if __name__ == "__main__":
    for case in ("years", "network", "bundle"):
        Path(".local", "geometry-" + case + ".json").write_text(
            json.dumps(fixture(case), ensure_ascii=False), encoding="utf8"
        )
