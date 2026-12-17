#!/bin/sh
# Local launcher for macOS and Linux. Use the installed browser (SL_BROWSER).
set -eu
cd "$(dirname "$0")"
case "${1:-start}" in start|review|test) ;; *) echo "Usage: ./run.sh [start|review|test]" >&2; exit 2 ;; esac
for tool in python3 node npm; do
    command -v "$tool" >/dev/null || { echo "Missing $tool on PATH" >&2; exit 1; }
done
python3 -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
node -e 'const [a,b]=process.versions.node.split(".").map(Number);if(a<22||a===22&&b<12)throw Error("Node 22.12+ required")'
[ -x .venv/bin/python ] || python3 -m venv .venv
. .venv/bin/activate
if ! python -c 'from importlib.metadata import version; assert all(version(n)==v for n,v in (l.strip().split("==") for l in open("requirements.txt") if l.strip()))' 2>/dev/null; then
    python -m pip --isolated install --index-url https://pypi.org/simple --disable-pip-version-check --only-binary=:all: -r requirements.txt
fi
if [ ! -x node_modules/.bin/vite ] || [ ! -f node_modules/.package-lock.json ] || [ package-lock.json -nt node_modules/.package-lock.json ]; then
    npm ci --ignore-scripts --include=dev --no-audit --no-fund --registry=https://registry.npmjs.org
fi
npm run build
if [ "${1:-start}" = review ]; then
    if [ "${2:-}" = --check ]; then
        exec python -X utf8 -m scripts.reviewer --check
    fi
    exec python -X utf8 -m scripts.reviewer
fi
if [ "${1:-start}" = test ]; then
    python -X utf8 -m tests.audit
    exec npm test
fi
echo 'Open http://127.0.0.1:8765 once the local server starts.'
exec python -X utf8 -m engine.server
