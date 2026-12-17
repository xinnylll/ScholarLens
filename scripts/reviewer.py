"""Start a local, provider-free review session from the packaged app or source tree."""

import argparse
import os
from pathlib import Path
import re
import tempfile


def prepare_runtime():
    # This entry point never configures model calls, including on a workstation
    # that already has API credentials for the full article application.
    for key in list(os.environ):
        if (re.search(r"auth|password|secret|key|token|cookie|^sl_|endpoint", key, re.I)
                or key.upper() in {"NODE_OPTIONS", "NODE_PATH", "PYTHONHOME", "PYTHONPATH", "DEBUG", "BROWSER"}):
            os.environ.pop(key, None)
    root = Path(__file__).resolve().parents[1]
    bundled = root.parent / "runtime"
    if (bundled / "node.exe").is_file() and root.name == "app":
        os.environ["PATH"] = str(bundled) + os.pathsep + os.environ.get("PATH", "")
    if os.name == "nt":
        def installed(location):
            return any((Path(os.environ[key]) / location).is_file()
                       for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if key in os.environ)
        if not installed("Google/Chrome/Application/chrome.exe") and installed("Microsoft/Edge/Application/msedge.exe"):
            os.environ["SL_BROWSER"] = "msedge"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--check", action="store_true", help="Test local dependencies and exit")
    parser.add_argument("--edge", action="store_true")
    args = parser.parse_args()
    prepare_runtime()
    if args.edge:
        os.environ["SL_BROWSER"] = "msedge"

    from engine import server
    from engine.data import STATE
    from engine.vis.dependencies import LEGACY, read_bundle
    from engine.frame import validate
    from engine.files.visual import PROGRAM

    print("Preparing local data and checking renderer dependencies...", flush=True)
    for lib in LEGACY:
        read_bundle(lib)
    validate(PROGRAM.read_text("utf8"))
    if args.check:
        from engine.files.reader import parse
        from engine.files.planner import plan
        from engine.files.measures import calculate
        data = parse("test.csv", b"Year,Amount\n2020,15\n2021,9\n")
        result = calculate(plan(data))
        if result.facts["used"] != 2 or server.configuration()[0]["live"]:
            raise RuntimeError("Local self-check failed.")
        print("Local checks passed.", flush=True)
        return
    with tempfile.TemporaryDirectory(prefix="review-", dir=STATE) as tmp:
        server.STORE = Path(tmp) / "history.sqlite"
        server.init()
        with server.ThreadingHTTPServer(("127.0.0.1", args.port), server.Handler) as http:
            url = f"http://127.0.0.1:{http.server_port}/?upload=1"
            print("ScholarLens is ready. Open this address on this computer.", flush=True)
            print(url, flush=True)
            print("Press Ctrl+C to stop. Removing a file or stopping the server clears its studies.", flush=True)
            if not args.no_open:
                import webbrowser
                webbrowser.open_new_tab(url)
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                print("Stopped.")


if __name__ == "__main__":
    main()
