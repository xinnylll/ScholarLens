"""Column inference over every row, retaining original values separately for evidence."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import math
import re
import unicodedata

from .reader import require

NUM = re.compile(r"^([+-]?)([$£€¥]?)([+-]?)(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]{1,3})?(%?)$")
DATE = re.compile(r"^(\d{4})[-/年](\d{1,2})(?:[-/月](\d{1,2})日?)?月?([ T].+)?$")
ID = re.compile(r"(?:^|[^a-z0-9])(id|uuid|code|zip|zipcode|postal|phone|sku|serial|isbn|identifier|index)(?:$|[^a-z0-9])|编号|序号|代码|邮编|电话|学号|单号|编码|账号|手机")
YEAR = re.compile(r"(?:^|\W|_)(?:year|yr|yyyy|fiscalyear|date|time|日期|时间|年|年份|年度)(?:$|\W|_)|年份|年度")
NULLS = {"", "na", "n/a", "nan", "null", "none", "nat", "缺失", "无数据", "未填", "#n/a"}
KINDS = {"number", "date", "category", "identifier", "text"}


def clean(x):
    if x is None:
        return None
    if type(x) is float and x.is_integer():
        x = int(x)
    s = str(x).strip()
    return None if s.casefold() in NULLS else s


def number(s):
    if not s or len(s) > 90:
        return None
    s = unicodedata.normalize("NFKC", s).replace("−", "-")
    debit = s.startswith("(") and s.endswith(")")
    if debit:
        s = s[1:-1]
    m = NUM.fullmatch(s)
    if not m or (m[1] and m[3]) or (debit and (m[1] or m[3])) or (m[4] and m[2]):
        return None
    unit = m[2] or m[4]
    v = float(s.replace(",", "").replace(unit, ""))
    if math.isfinite(v) and abs(v) <= 2**53 - 1 and (v == 0 or abs(v) >= 1e-100):
        return -v if debit else v, unit
    return None


def date_value(s, year=False):
    """Order by a UTC instant. Unzoned values retain their calendar date."""
    if not s or len(s) > 48:
        return None
    if year and re.fullmatch(r"[1-9]\d{3}年?", s):
        return s[:4]
    m = DATE.fullmatch(s)
    if not m:
        return None
    try:
        d = datetime(int(m[1]), int(m[2]), int(m[3] or 1))
        if m[4]:
            stamp = datetime.fromisoformat(d.date().isoformat() + m[4])
            if stamp.tzinfo:
                stamp = stamp.astimezone(timezone.utc).replace(tzinfo=None)
            if stamp.time() != datetime.min.time():
                return stamp.isoformat(timespec="microseconds" if stamp.microsecond else "seconds")
            d = stamp
        return d.date().isoformat()[:10 if m[3] else 7]
    except (ValueError, OverflowError):
        return None


def epoch(s):
    stamp = s + {4: "-01-01", 7: "-01"}.get(len(s), "")
    return datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc).timestamp() * 1000


@dataclass(frozen=True)
class Field:
    index: int
    name: str
    kind: str
    values: tuple
    missing: int
    invalid: int
    distinct: int
    unit: str = ""
    note: str = ""
    inferred: str = ""

    def public(self):
        valid = [v for v in self.values if v is not None]
        out = dict(index=self.index, name=self.name, kind=self.kind, inferred=self.inferred,
                   valid=len(valid), distinct=self.distinct, missing=self.missing, invalid=self.invalid,
                   unit=self.unit, note=self.note)
        if self.kind in ("number", "date") and valid:
            out.update(min=min(valid), max=max(valid))
        return out


def infer_field(index, name, values, override=None):
    require(override is None or override in KINDS, "Choose a supported field type.")
    s = tuple(clean(v) for v in values)
    filled = [item for item in s if item is not None]
    missing = len(s) - len(filled)
    key = re.sub(r"([a-z])([A-Z])", r"\1_\2", name).casefold()
    dates = tuple(date_value(v, bool(YEAR.search(key)) or override == "date") for v in s)
    nums = tuple(number(v) for v in s)
    units = Counter(v[1] for v in nums if v is not None)
    num_count = sum(units.values())
    # Mixed currency/percent scales cannot be compared by silently stripping symbols.
    marked = {u for u in units if u}
    mixed = len(marked) > 1 or ("%" in units and "" in units)
    leading = any(re.match(r"^0[0-9]+$", v) for v in filled)
    wide = any(re.fullmatch(r"\d{16,}", v) for v in filled)
    note = ""
    if not filled:
        suggested, note = "empty", "No usable values"
    elif ID.search(key):
        suggested, note = "identifier", "Identifier-like header"
    elif sum(v is not None for v in dates) >= .85 * len(filled):
        suggested = "date"
    elif leading or wide:
        suggested, note = "identifier", "Preserved leading zeroes or long digits"
    elif mixed:
        suggested, note = "text", "Mixed units. Standardize before comparing."
    elif num_count >= .85 * len(filled):
        suggested = "number"
    elif len(set(filled)) <= max(24, .5 * len(filled)) and max(map(len, filled)) <= 100:
        suggested = "category"
    else:
        suggested = "text"
    kind = override or suggested
    if kind == "number":
        require(not mixed, "Standardize mixed units before treating that column as numeric.")
        typed = tuple(v[0] if v is not None else None for v in nums)
    elif kind == "date":
        typed = dates
    else:
        typed = s
    n = sum(v is not None for v in typed)
    require(not override or n, f"Column {index+1} has no values of the selected type.")
    invalid = len(filled)-n
    if override and override != suggested:
        note = "Type changed for this study"
    unit = next(iter(marked), "") if kind == "number" else ""
    return Field(index, name, kind, typed, missing, invalid, len(set(typed)-{None}), unit, note, suggested)


def infer(source, overrides=None):
    overrides = {} if overrides is None else overrides
    require(isinstance(overrides, dict) and
            all(k in {str(i) for i in range(len(source["names"]))} and
                isinstance(v, str) and v in KINDS for k, v in overrides.items()),
            "Check column type changes against the current table.")
    return [infer_field(i, n, (row[i] for row in source["rows"]), overrides.get(str(i)))
            for i, n in enumerate(source["names"])]


def describe(source, fields):
    meta = {k: v for k, v in source.items() if k not in ("names", "rows", "positions")}
    return dict(meta, count=len(source["rows"]), fields=[f.public() for f in fields])
