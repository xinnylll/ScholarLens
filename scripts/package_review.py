"""Build a new Windows x64 distribution using only verified, local artifacts.

Run from the locked virtual environment after the build and upload checks.
The archive is assembled by inclusion. No desktop profile or working tree copy.
"""

import argparse
from base64 import b64decode, urlsafe_b64encode
from hashlib import sha256, sha512
from importlib.metadata import distribution
from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

from .file_gallery import ROOT, SOURCE, build as build_gallery, digest, load, packages, vetted

PYTHON = {
    "python.exe": "7d96a4ed35d6e596cd9dd8933feafc66349cc21f75be3b15c89fd336e50140c1",
    "python313.dll": "bf68cf819a1e865170430c10e91c18b427aef88db1da1742020443864aa2b749",
    "LICENSE.txt": "62bec384df47b0328307db41455ff6ea2559e5546b394ac69148561b21703120",
}
NODE_SHA = "d14ba95cdce1ef7dc9ad3ac74949ca5db38b27378ee30f30a23cf26f9e875a11"
NODE_LICENSE = "537308465103a306d0e3eecf42632b4ff1b48aaaec044e9fc10a78c81fd00b34"
NODE_PACKAGES = {"playwright", "playwright-core", "typescript"}
NOTICE = re.compile(r"^(?:licen[sc]e|notice|thirdpartynotice|copyright|ofl)", re.I)
UNSUITABLE = re.compile(rb"sk-[a-zA-Z0-9_-]{24,}|gh[pousr]_[a-zA-Z0-9]{15,}|github_pat_[a-zA-Z0-9]{15,}"
                        rb"|Bearer [a-zA-Z0-9_.-]{20,}|[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]", re.I)
START = "Start ScholarLens.cmd"


def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_checked(path, checksum=None):
    ensure(path.is_file() and not path.is_symlink(), f"Missing regular file {path.name}")
    blob = path.read_bytes()
    ensure(not checksum or sha256(blob).hexdigest() == checksum, f"Hash mismatch for {path.name}")
    return blob


class Bundle:
    def __init__(self, out):
        self.out = out
        self.hashes = {}

    def put(self, name, data):
        path = PurePosixPath(name)
        key = path.as_posix()
        ensure(not path.is_absolute() and ".." not in path.parts and not re.search(r"[:\\\x00-\x1f]", key),
               "Unexpected file name")
        ensure(key not in self.hashes, f"Duplicate output {key}")
        ensure(not path.name.startswith((".env", ".npmrc")) and path.suffix not in
               {".log", ".sqlite", ".db", ".cred", ".mp4", ".pyc"}, f"Refused file {key}")
        if key.startswith(("app/", "samples/", "Examples/")) and "node_modules/" not in key and path.suffix in {
            ".json", ".md", ".js", ".mjs", ".py", ".yaml", ".txt", ".html", ".css", ".csv", ".tsv"
        }:
            ensure(not UNSUITABLE.search(data), f"Private material in {key}")
        self.hashes[key] = sha256(data).hexdigest()
        info = ZipInfo("ScholarLens/" + key, (2026, 12, 17, 0, 0, 0))
        info.compress_type = ZIP_DEFLATED
        self.out.writestr(info, data, compresslevel=5)

    def copy(self, name, path, checksum=None):
        self.put(name, read_checked(path, checksum))

    def finish(self):
        lines = [f"{v}  {k}\n" for k, v in sorted(self.hashes.items())]
        self.put("SHA256SUMS.txt", "".join(lines).encode("utf8"))


def interpreter(bundle):
    base = Path(sys.base_prefix)
    ensure(sys.version_info[:3] == (3, 13, 2) and sys.platform == "win32" and sys.maxsize > 2**32,
           "Use the pinned x64 Windows CPython 3.13.2 environment.")
    for name in (*PYTHON, "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        bundle.copy("runtime/" + name, base / name, PYTHON.get(name))
    skip = {"site-packages", "test", "tests", "idlelib", "ensurepip", "venv", "turtledemo", "tkinter"}
    for directory, subdirs, names in (base / "Lib").walk():
        subdirs[:] = sorted(set(subdirs) - skip - {"__pycache__"})
        for name in sorted(names):
            if name.endswith(".py"):
                path = directory / name
                bundle.copy(Path("runtime") / path.relative_to(base), path)
    for path in sorted((base / "DLLs").iterdir()):
        if path.suffix in {".pyd", ".dll"} and not path.name.startswith(("_test", "_ctypes_test", "_tk", "tk", "tcl")):
            bundle.copy("runtime/DLLs/" + path.name, path)
    # No import site, no PYTHONPATH, no working directory or per-user startup hooks.
    bundle.put("runtime/python313._pth", b"Lib\nDLLs\npackages\n..\\app\n")
    root = Path(sys.prefix) / "Lib/site-packages"
    for pin in (ROOT / "requirements.txt").read_text("utf8").splitlines():
        name, version = pin.split("==")
        dist = distribution(name)
        ensure(dist.version == version and Path(dist.locate_file("")).resolve() == root.resolve(),
               f"Use the locked virtual environment for {name}")
        license_found = False
        for file in sorted(dist.files):
            if (file.suffix == ".pyc" or file.name in {"RECORD", "direct_url.json", "INSTALLER", "REQUESTED"}
                    or {"..", "test", "tests", "__pycache__"}.intersection(file.parts)):
                continue
            path = Path(file.locate())
            ensure(path.resolve().is_relative_to(root.resolve()) and file.hash and file.hash.mode == "sha256",
                   f"Unverified file from {name}")
            data = read_checked(path)
            ensure(urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=") == file.hash.value,
                   f"Installed file changed for {name}")
            license_found |= bool(NOTICE.search(file.name))
            bundle.put("runtime/packages/" + file.as_posix(), data)
        ensure(license_found, f"Missing Python license for {name}")


def runtime_npm(bundle, cache):
    node = shutil.which("node")
    ensure(node, "Missing Node.js runtime")
    bundle.copy("runtime/node.exe", Path(node), NODE_SHA)
    bundle.copy("runtime/NODE-LICENSE.txt", ROOT / ".local/distribution/NODE-LICENSE.txt", NODE_LICENSE)
    registry = load(ROOT / "engine/vis/libraries/registry.yaml")
    frontend = load(ROOT / "package.json")["dependencies"]
    locked = packages([*frontend, *NODE_PACKAGES, "@observablehq/plot"])
    for name, spec in locked.items():
        ensure(spec["resolved"].startswith(f"https://registry.npmjs.org/{name}/-/"), "Unexpected package source")
        checksum = b64decode(spec["integrity"].removeprefix("sha512-"), validate=True).hex()
        blob = read_checked(cache / checksum[:2] / checksum[2:4] / checksum[4:])
        ensure(sha512(blob).hexdigest() == checksum, f"Archive integrity mismatch for {name}")
        license_found = False
        with tarfile.open(fileobj=BytesIO(blob), mode="r:gz") as tar:
            for item in tar:
                if not item.isfile():
                    continue
                rel = PurePosixPath(item.name).relative_to("package")
                ensure(".." not in rel.parts and "\\" not in str(rel), "Unexpected archive path")
                notice = len(rel.parts) == 1 and NOTICE.search(rel.name)
                license_found |= bool(notice)
                if name in NODE_PACKAGES:
                    if rel.parts[0] == "bin" or rel.name.endswith((".d.ts", ".map", ".ps1", ".cmd", ".sh")):
                        continue
                    target = "app/node_modules/"
                elif notice:
                    target = "notices/"
                else:
                    continue
                bundle.put(target + name + "/" + rel.as_posix(), tar.extractfile(item).read())
        ensure(license_found, f"Missing npm license for {name}")
        if name in registry and registry[name]["core"]:
            lib = registry[name]
            ensure(spec["integrity"] == lib["sri"] and spec["license"] == lib["license"]
                   and spec["version"] == lib["version"], "Renderer lock mismatch")
            path = ".local/lib/" + lib["file"]
            bundle.copy("app/" + path, ROOT / path, lib["sha256"])
    print(f"{len(locked)} npm archive digests and notices checked.")


def app(bundle):
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", "engine", "src", "evidence/gallery"],
                                      cwd=ROOT).decode("utf8").split("\0")
    for name in sorted(filter(bool, tracked)):
        if Path(name).suffix in {".py", ".ts", ".tsx", ".css", ".json", ".js", ".mjs", ".yaml", ".md"}:
            bundle.copy("app/" + name, ROOT / name)
    for name in ("scripts/js-policy.mjs", "scripts/inspect-frame.mjs", "scripts/preflight.mjs",
                 "scripts/verify-design.mjs", "scripts/reviewer.py", "data/snapshot.json", "data/works.json.gz",
                 "requirements.txt", "package.json", "package-lock.json"):
        bundle.copy("app/" + name, ROOT / name)
    bundle.copy("app/dist/index.html", ROOT / "dist/index.html")
    for path in sorted((ROOT / "dist/assets").iterdir()):
        if path.suffix in {".woff2", ".css", ".js"}:
            bundle.copy("app/dist/assets/" + path.name, path)
    files = {entry["input"] for entry in vetted()}
    for name in sorted(files):
        bundle.copy("samples/" + name, SOURCE / "inputs" / name)
    bundle.copy("samples/sources.md", ROOT / "tests/fixtures/files/README.md")
    bundle.copy("Read me.txt", ROOT / "scripts/windows/Read me.txt")
    cmd = (ROOT / "scripts/windows" / START).read_text("ascii").replace("\n", "\r\n")
    bundle.put(START, cmd.encode("ascii"))


def build(target, cache, examples=False):
    ensure(not target.exists(), "Choose a new output archive")
    target.parent.mkdir(parents=True, exist_ok=True)
    current = target.with_name(target.name + ".building")
    with ZipFile(current, "x") as out:
        bundle = Bundle(out)
        interpreter(bundle)
        runtime_npm(bundle, cache)
        app(bundle)
        if examples:
            # Only include the enumerated, freshly verified example output.
            with tempfile.TemporaryDirectory(dir=ROOT / ".local") as stage:
                folder = Path(stage) / "Examples"
                build_gallery(folder, with_pair=True)
                for item in sorted(folder.rglob("*")):
                    if item.is_file():
                        bundle.copy("Examples/" + item.relative_to(folder).as_posix(), item)
        bundle.finish()
    current.rename(target)
    print(f"{target.name}  {len(bundle.hashes)} files  {target.stat().st_size:,} bytes  {digest(target)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--npm-sha512", type=Path,
                        default=Path.home() / "AppData/Local/npm-cache/_cacache/content-v2/sha512")
    parser.add_argument("--examples", action="store_true", help="Add audited HTML and raw data comparisons")
    args = parser.parse_args()
    build(args.archive, args.npm_sha512, examples=args.examples)
