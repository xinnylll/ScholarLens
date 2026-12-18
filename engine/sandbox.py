"""Isolate registered Python operators from the provider and the interactive server.

The child accepts JSON data only. No model-supplied Python is imported, compiled or evaluated.
This is a limited worker for trusted library code, not an OS sandbox for arbitrary code.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
MAX_IN = 64 * 1024 * 1024
MAX_OUT = 96 * 1024 * 1024


def environment():
    keep = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "SYSTEMDRIVE", "LANG", "LC_ALL"}
    return {k: v for k, v in os.environ.items() if k.upper() in keep}


def execute(tables, operators, *, check=lambda: None, projection=None, timeout=18):
    from .compute import Result
    from .serialization import dump

    check()
    if operators == []:
        return Result(dict(tables), [], [])
    raw = dump(dict(tables=tables, operators=operators, projection=projection)).encode()
    if len(raw) > MAX_IN:
        raise ValueError("Operator input too large")
    # Regular file descriptors avoid cross-platform pipe deadlocks on large graphs.
    with tempfile.TemporaryDirectory(prefix="sl-operators-") as cwd, \
            tempfile.TemporaryFile(dir=cwd) as source, tempfile.TemporaryFile(dir=cwd) as result:
        source.write(raw)
        source.seek(0)
        command = [sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve())]
        with subprocess.Popen(command, cwd=cwd, env=environment(), stdin=source, stdout=result,
                              stderr=subprocess.DEVNULL) as worker:
            deadline = time.monotonic() + timeout
            try:
                while True:
                    check()
                    if time.monotonic() >= deadline:
                        raise ValueError("Operator worker time limit reached")
                    try:
                        worker.wait(timeout=0.12)
                        break
                    except subprocess.TimeoutExpired:
                        continue
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()
            if worker.returncode:
                raise ValueError("Operator worker failed or exceeded a resource limit")
        if result.tell() > MAX_OUT:
            raise ValueError("Operator result too large")
        result.seek(0)
        value = json.load(result)
    check()
    if "error" in value:
        raise ValueError(value["error"])
    return Result(**value)


def guard(event, args):
    if event in {"subprocess.Popen", "os.system", "os.exec", "os.fork", "os.spawn", "ctypes.dlopen"} \
            or event.startswith("socket."):
        raise PermissionError("Operator capability denied")
    if event == "open":
        _, _, flags = args
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise PermissionError("File writes disabled during operator execution")


def worker_main():
    # Isolated mode excludes the working directory, user site and PYTHONPATH.
    sys.path.insert(0, str(ROOT))
    from engine.compute import execute as compute
    from engine.serialization import dump

    if sys.platform.startswith("linux"):
        import resource
        for kind, maximum in [(resource.RLIMIT_CPU, 14), (resource.RLIMIT_AS, 1536 * 1024**2),
                              (resource.RLIMIT_FSIZE, MAX_OUT)]:
            _, hard = resource.getrlimit(kind)
            soft = maximum if hard == resource.RLIM_INFINITY else min(maximum, hard)
            resource.setrlimit(kind, (soft, hard))
    sys.addaudithook(guard)
    try:
        data = json.loads(sys.stdin.buffer.read(MAX_IN + 1))
        result = compute(data["tables"], data["operators"], projection=data["projection"])
        body = dump(vars(result)).encode()
        if len(body) > MAX_OUT:
            raise ValueError("Operator result too large")
    except (ValueError, KeyError, TypeError, ArithmeticError) as error:
        body = dump({"error": str(error)[:350]}).encode()
    sys.stdout.buffer.write(body)


if __name__ == "__main__":
    worker_main()
