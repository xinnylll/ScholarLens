"""One stdin payload, one bounded JSON result. No stderr or traceback with cell values."""

import json
import sys

from .reader import FileError, MAX_BYTES, read


def main():
    ext, index = sys.argv[1:]
    try:
        result = read(ext, sys.stdin.buffer.read(MAX_BYTES + 1), None if index == "-1" else int(index))
        text = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except FileError as exc:
        text = json.dumps({"error": str(exc)})
    except json.JSONDecodeError as exc:
        text = json.dumps({"error": f"Invalid JSON near line {exc.lineno}, column {exc.colno}."})
    except Exception:
        text = json.dumps({"error": "Malformed, encrypted or unsupported file. Try exporting a plain UTF-8 CSV."})
    sys.stdout.buffer.write(text.encode("utf8"))


if __name__ == "__main__":
    main()
