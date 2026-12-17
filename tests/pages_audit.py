"""Audit actual downloads against the file bytes and a fresh native calculation."""

from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sys

from engine.files.analysis import analyze
from engine.files.store import FileStore
from engine.files.visual import compile_design
from tests.file_audit import CASES, check_numbers
from tests.file_examples import INPUTS

FILES = {
    "penguins": "penguins.csv", "species": "penguins.csv", "climate": "atmosphere.xlsx",
    "club": "club.json", "rates": "渠道统计.xlsx", "durations": "durations.csv", "margins": "margins.json",
    "orders": "orders.tsv", "legacy": "readings.xls", "decline": "decline.csv",
}


def compare(a, b, key="root"):
    if isinstance(a, dict):
        assert set(a) == set(b), key
        for k in a:
            compare(a[k], b[k], key + "." + k)
    elif isinstance(a, list):
        assert len(a) == len(b), key
        for i, pair in enumerate(zip(a, b)):
            compare(*pair, key + f"[{i}]")
    elif isinstance(a, float):
        assert isclose(a, b, rel_tol=1e-12, abs_tol=1e-12), (key, a, b)
    else:
        assert a == b, key


def audit(directory, keys):
    assert set(keys) <= CASES and keys
    output = []
    for key in keys:
        path = INPUTS / FILES[key]
        doc = json.loads((directory / (key + ".json")).read_bytes())
        assert doc["file"]["name"] == path.name
        assert doc["calls"] == doc["tokens"] == doc["costs"] == 0
        assert doc["model"] == "In-browser calculations"
        assert doc["trace"][-1]["facts"] == doc["file"]["facts"]
        assert doc["checks"]["marks"] == sum(map(len, doc["tables"].values()))
        assert [(r["width"], r["height"]) for r in doc["checks"]["views"]] == [(900,560),(390,844),(1440,900)]
        for view in doc["checks"]["views"]:
            assert view["select"] and view["keyboard_select"] and view["tooltip"]
            assert view["bindings"] and all(b["coverage"] == 1 for b in view["bindings"])
        used = check_numbers(key, doc, path)
        # Re-read through the subprocess-backed desktop path, including native
        # planning and validated card compilation. Browser data is never an input.
        store = FileStore()
        data = path.read_bytes()
        index = 1 if key in ("climate", "rates") else None
        brief = store.ingest("test", path.name, data, index)
        entry = store.get("test", brief["id"])
        q = "按 species 比较 body_mass_g 的中位数" if key == "species" else ""
        intent, result, file = analyze(entry, dict(question=q, scope="all"), None, lambda *a, **k: None)
        spec = compile_design(intent, result, q)
        for attr in ("facts", "members", "positions", "config", "indices", "fields", "digest"):
            compare(file[attr], doc["file"][attr], key + "." + attr)
        compare(result.tables, doc["tables"], key)
        assert doc["file"]["digest"] == sha256(data).hexdigest()
        assert doc["design"]["card"] == spec["design"]["card"]
        assert doc["caption"] == result.caption and doc["title"] == result.title
        output.append(dict(case=key, source=path.name, sha256=doc["snapshot"], used=used,
                           method=file["config"]["method"], marks=doc["checks"]["marks"],
                           caption=doc["caption"], views=len(doc["checks"]["views"])))
        print(key, "verified", used, "rows,", doc["checks"]["marks"], "marks")
    (directory / "audit.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), "utf8")


if __name__ == "__main__":
    assert sys.argv[1] in ("live", "local")
    audit(Path(".local/pages-tests") / sys.argv[1], sys.argv[2:] or list(FILES))
