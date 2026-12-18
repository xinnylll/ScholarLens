"""Check historical engine and prompt bytes, without executing any past code.

Run this optional check in a clone with the study's commits available.
"""

import ast
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import re
import subprocess

from tests.live_audit import check, read

ROLES = {"Planner", "Analyst", "Visualization", "Reviewer"}


def system_suffix(source):
    """Recover the literal suffix appended to each system message by Run.ask."""
    module = ast.parse(source)
    method, = [n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name == "ask"]
    suffix, = [n.right.value for n in ast.walk(method)
               if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add)
               and isinstance(n.left, ast.Name) and n.left.id == "prompt"
               and isinstance(n.right, ast.Constant) and isinstance(n.right.value, str)]
    return suffix


def verify_sources(attempts, receipts):
    @lru_cache(maxsize=100)
    def source(commit, name):
        return subprocess.check_output(["git", "cat-file", "blob", f"{commit}:{name}"])

    hashes = {}
    for attempt in attempts:
        revision = attempt["revision"]
        check(re.fullmatch("[a-f0-9]{40}", revision), "invalid commit")
        engine = source(revision, "engine/agents.py")
        check(sha256(engine).hexdigest() == attempt["engine_sha256"], "agent source changed")
        suffix = system_suffix(engine)
        prompts = attempt["prompts"]
        version = attempt.get("prompt_version", "v4")
        check(version in ("v4", "v5"), "untracked prompt release")
        check(set(prompts) == {role.lower()+"."+version+".md" for role in ROLES}, "prompt inventory")
        for role in ROLES:
            name = role.lower()+"."+version+".md"
            template = source(revision, "engine/prompts/"+name)
            check(sha256(template).hexdigest() == prompts[name], "prompt source changed")
            message = template.decode("utf8").replace("\r\n", "\n").replace("\r", "\n") + suffix
            hashes[attempt["run_id"],role] = sha256(message.encode()).hexdigest()
    for receipt in receipts:
        key = receipt["run_id"], receipt["role"]
        check(key in hashes and hashes[key] == receipt["prompt_sha256"], "system message digest")
    return len({a["revision"] for a in attempts})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    folder = parser.parse_args().archive
    if (folder/"receipts").is_dir():
        attempts = [read(p) for p in sorted(folder.glob("q*-attempt-*/attempt.json"))]
        receipts = [read(p) for p in sorted((folder/"receipts").glob("*.json"))]
        check(attempts and receipts, "incomplete run archive")
    else:
        attempts = read(folder / "attempts.json")
        receipts = read(folder / "receipts.json")
    revisions = verify_sources(attempts,receipts)
    print(revisions, "revisions,", len(attempts), "attempts,", len(receipts), "system messages matched.")
