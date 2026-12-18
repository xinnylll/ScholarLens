"""Resolve curated package names. No installer or network access at render time."""

import hashlib
import json
import re
from pathlib import Path

from ..data import STATE

REGISTRY = json.loads((Path(__file__).parent / "libraries" / "registry.yaml").read_text("utf8"))
LEGACY = [pkg for pkg, row in REGISTRY.items() if row["core"]]


def resolve(packages):
    if not isinstance(packages, list) or len(packages) > len(REGISTRY):
        raise ValueError("Expected a bounded list of registered library names")
    ordered = {}
    active = set()

    def add(name):
        if not isinstance(name, str) or name not in REGISTRY:
            raise ValueError("Unapproved library. Request a registry review before use.")
        if name in active:
            raise ValueError("Cyclic library dependency")
        if name in ordered:
            return
        active.add(name)
        spec = REGISTRY[name]
        for dep in spec["requires"]:
            add(dep)
        active.remove(name)
        ordered[name] = spec

    for pkg in packages:
        add(pkg)
    return ordered


def required(design):
    return resolve((design or {}).get("libraries", LEGACY))


def missing_candidate(checks, libraries):
    """Only suggest a registered package observed at the failing JavaScript line."""
    error = checks.get("error", "")
    if not re.match(r"^(?:Uncaught )?TypeError: .*(?:undefined|not a function|not a constructor)", error):
        return None
    site = re.search(r" on line (\d{1,6})(?:\.|$)", error)
    if not site:
        return None
    line = int(site[1])
    aliases = [key for key, lines in checks.get("missing_host_aliases", {}).items() if line in lines]
    if len(aliases) != 1:
        return None
    for name, spec in libraries.items():
        if name in REGISTRY and spec["alias"] == REGISTRY[name]["alias"] == aliases[0]:
            return dict(package=name, alias=aliases[0], line=line, version=spec["version"])
    return None


def read_bundle(name):
    spec = resolve([name])[name]
    path = STATE / "lib" / spec["file"]
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Missing verified library {name}. Use the offline library setup first.")
    raw = path.read_bytes()
    if (len(raw) != spec["bytes"] or len(raw) > spec["maxBytes"]
            or hashlib.sha256(raw).hexdigest() != spec["sha256"]):
        raise ValueError(f"Local library {name} failed its integrity check")
    return re.sub(r"</script", lambda m: "<\\/" + m.group()[2:], raw.decode("utf8"), flags=re.I)


def available():
    result = {}
    for name, spec in REGISTRY.items():
        try:
            read_bundle(name)
        except (OSError, ValueError):
            continue
        if all(dep in result for dep in spec["requires"]):
            result[name] = {k: spec[k] for k in ("version", "alias", "license", "bytes")}
    return result
