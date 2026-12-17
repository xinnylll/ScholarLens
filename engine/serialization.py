"""Canonical table serialization shared by the host and the browser worker."""

import hashlib
import json


def dump(v):
    return json.dumps(v, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def fingerprint(t):
    return hashlib.sha256(dump(t).encode()).hexdigest()[:16]
