"""Exercise only the locally assembled review archive, from a fresh extraction."""

import argparse
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
from zipfile import ZipFile

from scripts.package_review import START, ROOT, NODE_SHA, PYTHON, digest, ensure


def extract(archive, location):
    """Check manifest, paths and source of the launchers before starting any code."""
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        ensure(len({name.casefold() for name in names}) == len(names), "Duplicate paths")
        for name in names:
            path = PurePosixPath(name)
            ensure(name.startswith("ScholarLens/") and ".." not in path.parts and ":" not in name and "\\" not in name,
                   "Unsafe path in zip")
            if ".local" in name:
                ensure(name in {"ScholarLens/app/.local/lib/d3.js", "ScholarLens/app/.local/lib/plot.js"},
                       "Unexpected local state")
        proof = bundle.read("ScholarLens/SHA256SUMS.txt").decode("utf8").splitlines()
        expected = {line[66:]: line[:64] for line in proof}
        ensure({"ScholarLens/" + key for key in expected} | {"ScholarLens/SHA256SUMS.txt"} == set(names),
               "Incomplete archive manifest")
        for path, checksum in expected.items():
            ensure(sha256(bundle.read("ScholarLens/" + path)).hexdigest() == checksum, "Broken file in archive")
        for name, checksum in {**PYTHON, "node.exe": NODE_SHA}.items():
            ensure(expected["runtime/" + name] == checksum, "Unrecognized runtime")
        launcher = (ROOT / "scripts/windows" / START).read_text("ascii").replace("\n", "\r\n").encode("ascii")
        ensure(bundle.read("ScholarLens/" + START) == launcher, "Wrong Windows launcher")
        ensure(expected["app/scripts/reviewer.py"] == digest(ROOT / "scripts/reviewer.py"), "Wrong reviewer source")
        bundle.extractall(location)
    print(f"{len(names)} files and complete SHA-256 manifest checked.", flush=True)
    return location / "ScholarLens"


def isolated():
    variables = {"WINDIR", "SYSTEMROOT", "COMSPEC", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE",
                 "LOCALAPPDATA", "APPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432",
                 "PROGRAMDATA", "ALLUSERSPROFILE", "HOMEDRIVE", "HOMEPATH", "USERNAME", "USERDOMAIN",
                 "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS", "OS"}
    env = {key: value for key, value in os.environ.items() if key.upper() in variables}
    env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32") + os.pathsep + env["SYSTEMROOT"]
    return env


def check(archive, browsers):
    with tempfile.TemporaryDirectory(prefix="老师 review ", dir=ROOT / ".local") as tmp:
        home = extract(archive, Path(tmp))
        env = isolated()
        subprocess.run([env["COMSPEC"], "/d", "/c", "call", START, "--check"], env=env, cwd=home,
                       timeout=45, check=True)
        if (home / "Examples/index.html").exists():
            subprocess.run(["node", "tests/file_gallery.mjs", str(home / "Examples"), "--with-pair"],
                           cwd=ROOT, check=True, timeout=120)
        # This controller can use development Playwright. Its test servers, parsers,
        # render checks and child processes get the restricted environment instead.
        for channel in browsers:
            subprocess.run(["node", "tests/portable.mjs", str(home), channel], cwd=ROOT, check=True, timeout=240)
    print("Packaged launcher and extraction checks passed.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--browsers", nargs="*", choices=("chrome", "msedge"), default=["chrome", "msedge"])
    args = parser.parse_args()
    check(args.archive, args.browsers)
