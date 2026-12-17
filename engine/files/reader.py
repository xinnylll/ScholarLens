"""Bounded, value-only tabular imports with stable source-row addresses."""

import csv
from datetime import date, time, timedelta
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

MAX_BYTES = 8 * 1024**2
MAX_EXPANDED = 32 * 1024**2
MAX_ROWS, MAX_FIELDS, MAX_CELLS = 50_000, 80, 250_000
MAX_CHARS, CELL_CHARS, MAX_SHEETS = 6_000_000, 4096, 48
SUFFIXES = (".csv", ".tsv", ".json", ".xlsx", ".xls")
ROOT = Path(__file__).resolve().parents[2]
BAD_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\u202a-\u202e\u2066-\u2069]")


class FileError(ValueError):
    """Only safe, static guidance and numeric locators may be exposed."""


def require(test, hint):
    if not test:
        raise FileError(hint)


def check_file(name, raw, sheet):
    require(isinstance(name, str) and 0 < len(name) <= 180 and
            not BAD_TEXT.search(name) and not any(ch in name for ch in "/\\\r\n"),
            "Use a short filename without folders or control characters.")
    ext = Path(name).suffix.lower()
    require(ext in SUFFIXES, "Choose a CSV, TSV, Excel (.xlsx or .xls) or JSON file.")
    require(0 < len(raw) <= MAX_BYTES, "Choose a non-empty file up to 8 MiB.")
    require(sheet is None or type(sheet) is int and 0 <= sheet < MAX_SHEETS,
            "Choose a valid table or sheet.")
    return ext


def parse(name, raw, sheet=None):
    """The parser has its own time budget, no model configuration and no paths from the file."""
    ext = check_file(name, raw, sheet)
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG") if k in os.environ}
    env.update(OPENPYXL_LXML="False", OPENPYXL_DEFUSEDXML="True", PYTHONNOUSERSITE="1")
    try:
        worker = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "engine.files.worker", ext,
             str(sheet if sheet is not None else -1)],
            input=raw, capture_output=True, timeout=18, cwd=ROOT, env=env, check=True)
        data = json.loads(worker.stdout)
    except subprocess.TimeoutExpired:
        raise FileError("Reading took longer than 18 seconds. Export a smaller table.") from None
    except (ValueError, OSError, subprocess.CalledProcessError):
        raise FileError("Cannot read this file. Try a smaller CSV export with a header.") from None
    if "error" in data:
        raise FileError(data["error"])
    return dict(data, name=name, digest=sha256(raw).hexdigest(), size=len(raw), format=ext[1:])


def text_of(raw, allow_gb=False):
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        codecs = ["utf-16"]
    else:
        codecs = ["utf-8-sig", "gb18030"] if allow_gb else ["utf-8-sig"]
    for codec in codecs:
        try:
            text = raw.decode(codec)
            require(not BAD_TEXT.search(text), "Binary data or unsupported control characters in file.")
            return text, codec.upper().removesuffix("-SIG")
        except UnicodeError:
            pass
    raise FileError("Cannot decode text. Save the file as UTF-8 and try again.")


def value(v):
    if v is None or type(v) is bool:
        return v
    if isinstance(v, (int, float)):
        require(math.isfinite(v), "Non-finite numbers are unsupported. Use null for a missing value.")
        if abs(v) > 2**53 - 1 and float(v).is_integer():
            return str(v)  # Protect identifiers crossing a JavaScript boundary.
        return v
    if isinstance(v, (date, time)):
        return v.isoformat()
    if isinstance(v, timedelta):
        return str(v)
    require(isinstance(v, str), "Use scalar values. Convert lists inside a record into a separate table.")
    require(len(v) <= CELL_CHARS and not BAD_TEXT.search(v),
            "Cells must have at most 4,096 characters and no hidden control characters.")
    return v


def headers(row):
    names = [str(value(v) if v is not None else "").strip() for v in row]
    require(1 <= len(names) <= MAX_FIELDS, "Choose a table with 1 to 80 columns.")
    require(all(n and len(n) <= 120 and not any(c in n for c in "\r\n\t") for n in names),
            "Give every column a short, single-line name in the first row.")
    require(len({n.casefold() for n in names}) == len(names), "Rename duplicate column headers.")
    return names


def build(records, kind, warning=None):
    fields, rows, positions, skipped, length = None, [], [], 0, 0
    for number, record in records:
        require(number <= 1_048_576, "Row number is outside a supported table.")
        if not any(v is not None and (not isinstance(v, str) or v.strip()) for v in record):
            skipped += 1
            continue
        if fields is None:
            fields = headers(record)
            continue
        require(len(rows) < MAX_ROWS and (len(rows)+1)*len(fields) <= MAX_CELLS,
                "Select a smaller table with up to 50,000 rows and 250,000 cells.")
        require(len(record) <= len(fields) or not any(v not in (None, "") for v in record[len(fields):]),
                f"Row {number} has extra values. Check the header and delimiters.")
        cells = [value(v) for v in record[:len(fields)]]
        length += sum(len(str(v)) for v in cells)
        require(length <= MAX_CHARS, "Table text is larger than 6 million characters.")
        positions.append(number)
        rows.append(cells + [None] * (len(fields)-len(cells)))
    require(fields and rows, "No data rows found. Include a header and at least one non-empty row.")
    warnings = list(warning or [])
    if skipped:
        warnings.append(f"Skipped {skipped:,} empty records. Original positions are preserved.")
    return dict(names=fields, rows=rows, positions=positions, locator=kind, warnings=warnings)


def delimited(raw, ext):
    text, encoding = text_of(raw, True)
    first = next((s for s in text.splitlines() if s.strip()), "")
    # Choose by the header. A comma inside a quoted label is not a delimiter.
    def width(sep):
        try:
            return len(next(csv.reader([first], delimiter=sep, strict=True)))
        except csv.Error:
            return 0
    sep = "\t" if ext == ".tsv" else max((",", "\t", ";", "|"), key=width)
    records = csv.reader(StringIO(text, newline=""), strict=True, delimiter=sep)
    try:
        return dict(build(enumerate(records, 1), "record"), encoding=encoding, delimiter=sep)
    except csv.Error:
        raise FileError(f"Check quoting and cell lengths near line {records.line_num}.") from None


def choose(names, index):
    require(0 < len(names) <= MAX_SHEETS, "Choose a file with 1 to 48 visible tables.")
    require(all(isinstance(value(n), str) and 0 < len(n.strip()) <= 120 for n in names),
            "Use short, non-empty sheet names.")
    if index is None and len(names) > 1:
        return None, dict(sheets=names)
    i = 0 if index is None else index
    require(0 <= i < len(names), "The selected sheet is unavailable.")
    return i, dict(sheets=names, sheet=names[i], sheetIndex=i)


def unique(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "Duplicate JSON keys are ambiguous. Rename the fields.")
        out[k] = v
    return out


def flatten(obj, prefix=()):
    require(len(prefix) <= 6, "Flatten JSON objects nested more than six levels.")
    for k, v in obj.items():
        require(k.strip() == k and k, "Remove leading or trailing spaces from JSON keys.")
        path = prefix + (k,)
        if isinstance(v, dict):
            yield from flatten(v, path)
        else:
            yield path, value(v)


def json_table(raw, sheet):
    text, encoding = text_of(raw)
    data = json.loads(text, object_pairs_hook=unique)
    meta = dict(encoding=encoding)
    if isinstance(data, dict):
        arrays = {k: v for k, v in data.items() if isinstance(v, list)}
        require(arrays, "Use a JSON array of records or an object containing a records array.")
        if len(arrays) == len(data) and all(not isinstance(x, (dict, list)) for a in arrays.values() for x in a):
            require(len({len(x) for x in arrays.values()}) == 1, "Column arrays must have equal lengths.")
            require(len(arrays) <= MAX_FIELDS and len(next(iter(arrays.values()))) <= MAX_ROWS,
                    "JSON has too many rows or columns.")
            data = [dict(zip(arrays, vs)) for vs in zip(*arrays.values())]
        else:
            i, selection = choose(list(arrays), sheet)
            if i is None:
                return selection
            data = arrays[selection["sheet"]]
            meta.update(selection)
    require(sheet in (None, 0) or "sheet" in meta, "There is only one JSON table.")
    require(isinstance(data, list) and data, "Provide a non-empty JSON array.")
    if all(isinstance(x, list) for x in data):
        return dict(build(enumerate(data, 1), "item"), **meta)
    require(len(data) <= MAX_ROWS, "JSON has more than 50,000 records.")
    paths, records = {}, []
    for obj in data:
        require(isinstance(obj, dict), "Each JSON record should be an object with named values.")
        row = {}
        for path, v in flatten(obj):
            key = ".".join(path)
            require(paths.setdefault(key, path) == path, "A nested field conflicts with a dotted JSON key.")
            require(len(paths) <= MAX_FIELDS, "Too many fields after flattening. Select up to 80.")
            row[key] = v
        records.append(row)
    def stream():
        yield 0, list(paths)
        for n, obj in enumerate(records, 1):
            yield n, [obj.get(k) for k in paths]
    return dict(build(stream(), "item"), **meta)


def inspect_archive(raw):
    from defusedxml.ElementTree import iterparse
    with ZipFile(BytesIO(raw)) as z:
        files = z.infolist()
        require(len(files) <= 1024 and sum(f.file_size for f in files) <= MAX_EXPANDED,
                "Expanded workbook exceeds 32 MiB or has too many parts. Export one sheet as CSV.")
        names = {x.filename.lower() for x in files}
        require(len(names) == len(files) and "[content_types].xml" in names and "xl/workbook.xml" in names,
                "Invalid or ambiguous Excel workbook.")
        require(not any("vba" in n or n.endswith(".bin") or n.startswith(("xl/embeddings/", "xl/activex/"))
                        for n in names), "Remove macros and embedded objects before uploading.")
        # Bound sparse coordinates before openpyxl allocates rows or shared strings.
        cells = 0
        for f in files:
            if not f.filename.lower().startswith("xl/worksheets/") or not f.filename.endswith(".xml"):
                continue
            with z.open(f) as doc:
                for _, elem in iterparse(doc, events=("end",), forbid_dtd=True):
                    if elem.tag.endswith("}row"):
                        require(int(elem.get("r", 1)) <= MAX_ROWS+1000,
                                "Remove blank or formatted rows after the table.")
                    if elem.tag.endswith("}c"):
                        cells += 1
                        require(cells <= 600_000 and len(elem.get("r", "A1")) <= 10,
                                "Workbook has too many cells. Export a single table as CSV.")
                        col = re.match(r"([A-Z]+)", elem.get("r", "A1"))
                        require(col and (len(col[1]) == 1 or len(col[1]) == 2 and col[1] <= "CB"),
                                "Keep the table within the first 80 columns.")
                    elem.clear()


def xlsx(raw, sheet):
    import openpyxl
    from openpyxl.xml import DEFUSEDXML, LXML
    require(DEFUSEDXML and not LXML, "The protected Excel reader could not start.")
    inspect_archive(raw)
    # Read formulas as their last saved results only. A second stream identifies uncached cells.
    books = []
    try:
        for cached in (True, False):
            books.append(openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=cached,
                                                keep_vba=False, keep_links=False))
        names = [s.title for s in books[0].worksheets if s.sheet_state == "visible"]
        i, meta = choose(names, sheet)
        if i is None:
            return meta
        streams = []
        for book in books:
            ws = book[names[i]]
            ws.reset_dimensions()
            streams.append(ws.iter_rows())
        formulas = absent = errors = 0

        def stream():
            nonlocal formulas, absent, errors
            for number, (vals, code) in enumerate(zip(*streams, strict=True), 1):
                row = []
                for v, cell in zip(vals, code, strict=True):
                    if cell.data_type == "f":
                        formulas += 1
                        absent += v.value is None
                    errors += v.data_type == "e"
                    row.append(None if v.data_type == "e" else v.value)
                yield number, row
        data = build(stream(), "row")
        if formulas:
            data["warnings"].append(f"{formulas:,} formula cells read from saved values only. "
                                    f"{absent:,} without cached results treated as missing.")
        if errors:
            data["warnings"].append(f"{errors:,} Excel error cells treated as missing.")
        return dict(data, **meta)
    finally:
        for book in books:
            book.close()


def xls(raw, sheet):
    import xlrd
    book = xlrd.open_workbook(file_contents=raw, on_demand=True, ragged_rows=True)
    try:
        # BIFF sheet visibility is known before the sheet is materialized.
        visible = [i for i, v in enumerate(book._sheet_visibility) if v == 0]
        i, meta = choose([book.sheet_names()[j] for j in visible], sheet)
        if i is None:
            return meta
        tab = book.sheet_by_index(visible[i])
        def cell_value(cell):
            if cell.ctype in (xlrd.XL_CELL_BLANK, xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_ERROR):
                return None
            if cell.ctype == xlrd.XL_CELL_DATE:
                return xlrd.xldate_as_datetime(cell.value, book.datemode)
            if cell.ctype == xlrd.XL_CELL_BOOLEAN:
                return bool(cell.value)
            return cell.value
        rows = ((i+1, [cell_value(v) for v in tab.row(i)]) for i in range(tab.nrows))
        return dict(build(rows, "row", ["Legacy Excel reads saved values. Errors are missing. "
                                        "Macros and formulas are never run."]), **meta)
    finally:
        book.release_resources()


def read(ext, raw, sheet):
    if ext in (".csv", ".tsv"):
        require(sheet in (None, 0), "There is only one delimited table.")
        return delimited(raw, ext)
    return {".json": json_table, ".xlsx": xlsx, ".xls": xls}[ext](raw, sheet)
