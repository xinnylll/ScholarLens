"""Content-addressed result tables for long inputs. Do not put filesystem paths in prompts."""

from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .data import STATE, summarize
from .serialization import dump

DIRECTORY = STATE / "artifacts"
INLINE_BYTES = 4096


def persist(tables):
    descriptions = {}
    for name, rows in tables.items():
        raw = dump(rows).encode()
        digest = sha256(raw).hexdigest()
        large = len(raw) > INLINE_BYTES or len(rows) > 50
        if large:
            DIRECTORY.mkdir(exist_ok=True, parents=True)
            file = DIRECTORY / (digest + ".json")
            if not file.exists() or sha256(file.read_bytes()).hexdigest() != digest:
                with NamedTemporaryFile(dir=DIRECTORY, delete=False) as temp:
                    temp.write(raw)
                try:
                    os.replace(temp.name, file)
                finally:
                    Path(temp.name).unlink(missing_ok=True)
        descriptions[name] = dict(id="sha256:" + digest, rows=len(rows),
                                  columns=list(rows[0]) if rows else [], storage="disk" if large else "inline")
    return descriptions


def context(tables, limit, descriptions=None):
    items = summarize(tables, limit)
    for name, meta in (descriptions or {}).items():
        if name in items:
            items[name]["id"] = meta["id"]
    return items


def restore(ref):
    if not ref.startswith("sha256:") or len(ref) != 71 or any(x not in "0123456789abcdef" for x in ref[7:]):
        raise ValueError("Invalid artifact identifier")
    raw = (DIRECTORY / (ref[7:] + ".json")).read_bytes()
    if sha256(raw).hexdigest() != ref[7:]:
        raise ValueError("Changed table artifact")
    return json.loads(raw)
