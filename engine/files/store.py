"""Session-scoped in-memory tables. The article history store has no file records."""

from dataclasses import dataclass, field
from threading import RLock
import time
from uuid import uuid4

from ..serialization import dump
from .planner import plan
from .profile import describe
from .reader import MAX_BYTES, parse, require

MAX_FILES, MAX_VERSIONS = 8, 32
CAPACITY = 128 * 1024**2


@dataclass
class Entry:
    id: str
    owner: str
    source: dict
    cost: int
    created: int = field(default_factory=lambda: int(time.time()))
    versions: dict = field(default_factory=dict)

    def brief(self):
        return dict(id=self.id, name=self.source["name"], sheet=self.source.get("sheet"),
                    count=len(self.source["rows"]), size=self.source["size"], created=self.created,
                    versions=len(self.versions))


def file_id(key):
    return isinstance(key, str) and key.startswith("file-")


def source_indices(entry, parent, selection, scope):
    """Resolve only result-row indexes. A client cannot submit arbitrary file indexes."""
    require(isinstance(selection, dict) and scope in ("all", "current", "selected", "excluded", "used"),
            "Choose all, current or selected records.")
    if parent:
        require(parent.get("file", {}).get("id") == entry.id, "This study belongs to a different file.")
    if selection or scope == "selected":
        require(scope == "selected" and parent and selection, "Select at least one mark from the current file.")
        refs = parent["file"]["members"]
        picked = set()
        for table, ids in selection.items():
            require(table in refs and isinstance(ids, list) and len(ids) <= 3000,
                    "Selection does not match this study.")
            for i in ids:
                require(type(i) is int and 0 <= i < len(refs[table]), "Invalid selected row.")
                picked.update(refs[table][i])
        require(picked, "Select at least one mark.")
        return sorted(picked)
    if scope == "all" or not parent:
        return list(range(len(entry.source["rows"])))
    current = parent["file"]["indices"]
    if scope == "current":
        return current
    used = {i for lists in parent["file"]["members"].values() for ref in lists for i in ref}
    return [i for i in current if (i in used) == (scope == "used")]


def describe_plan(entry, intent):
    return dict(describe(entry.source, intent.fields), id=entry.id, config=intent.config,
                choices=intent.choices, reason=intent.basis, matches=intent.matches)


class FileStore:
    def __init__(self):
        self.lock = RLock()
        self.entries = {}

    def _space(self, cost):
        require(sum(e.cost for e in self.entries.values()) + cost <= CAPACITY,
                "The temporary workspace is full. Remove a file and retry.")

    def get(self, owner, key):
        with self.lock:
            entry = self.entries.get(key) if isinstance(key, str) else None
            require(owner and entry and entry.owner == owner,
                    "File expired or unavailable in this browser. Upload it again.")
            return entry

    def ingest(self, owner, name, body, sheet=None):
        require(owner, "Refresh before uploading.")
        return self.register(owner, parse(name, body, sheet))

    def register(self, owner, data):
        """Accept a reader result from the native child or the isolated web worker."""
        require(owner, "Refresh before uploading.")
        if "rows" not in data:
            return dict(name=data["name"], sheets=data["sheets"], chooseSheet=True)
        entry = Entry(uuid4().hex, owner, data,
                      len(dump(data).encode("utf8")) + 80 * len(data["names"]) * len(data["rows"]))
        info = describe_plan(entry, plan(data))
        with self.lock:
            self._space(entry.cost)
            require(len(self.entries) < MAX_FILES, "Remove a temporary file before uploading another.")
            self.entries[entry.id] = entry
        return info

    def version(self, owner, key):
        with self.lock:
            for e in self.entries.values():
                if owner and e.owner == owner and key in e.versions:
                    return e.versions[key]
        require(False, "This file study expired. Upload the file again.")

    def publish(self, owner, entry, study):
        require(file_id(study["id"]) and study["file"]["id"] == entry.id, "Mismatched source.")
        cost = len(dump(study).encode("utf8")) + 8 * len(study["file"]["indices"])
        with self.lock:
            require(self.get(owner, entry.id) is entry, "This file was removed.")
            require(len(entry.versions) < MAX_VERSIONS, "This file has 32 studies. Start a new upload.")
            self._space(cost)
            entry.versions[study["id"]] = study
            entry.cost += cost

    def start(self, owner):
        with self.lock:
            items = [e for e in self.entries.values() if owner and e.owner == owner]
            summaries = [dict(id=s["id"], title=s["title"], parent=s["parent"], created=s["created"],
                              example=False, fingerprint=s["fingerprint"], fileId=e.id, fileName=e.source["name"])
                         for e in items for s in e.versions.values()]
            return dict(maxBytes=MAX_BYTES, active=[e.brief() for e in reversed(items)]), summaries[::-1]

    def remove(self, owner, key):
        with self.lock:
            entry = self.get(owner, key)
            del self.entries[entry.id]
            return dict(removed=True, studies=len(entry.versions))

    def inspect(self, owner, request):
        entry = self.get(owner, request.get("uploadId"))
        data = entry.source
        study = self.version(owner, request["study"]) if request.get("study") else None
        indices = source_indices(entry, study, request.get("selection", {}), request.get("scope", "current"))
        start = request.get("offset", 0)
        require(type(start) is int and 0 <= start <= len(indices), "Invalid page offset.")
        batch = indices[start:start + 20]
        return dict(total=len(indices), offset=start, columns=data["names"], locator=data["locator"],
                    rows=[dict(index=i, position=data["positions"][i], values=data["rows"][i]) for i in batch])
