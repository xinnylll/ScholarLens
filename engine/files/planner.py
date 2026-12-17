"""Select feasible computations by measured column roles. No model or dataset-name lookup."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
import unicodedata

from .profile import Field, infer
from .reader import FileError, require

METHODS = json.loads(Path(__file__).with_name("methods.yaml").read_text("utf8"))
ROLES = ("x", "y", "z")
SPECIAL = {
    "left": {"source", "src", "from", "sourceid", "fromid", "nodea", "origin", "起点", "来源", "源节点", "源"},
    "right": {"target", "dst", "to", "targetid", "toid", "nodeb", "destination", "终点", "目标", "目标节点"},
    "strength": {"weight", "strength", "ties", "count", "权重", "强度", "次数"},
    "success": {"success", "successes", "converted", "conversions", "positive", "positives", "hits",
                "events", "numerator", "passed", "合格数", "成功数", "成功", "转化数", "阳性数", "分子"},
    "trials": {"total", "trials", "tested", "denominator", "attempts", "samplesize", "samplecount",
               "n", "总数", "样本量", "试验数", "总人数", "分母"},
}
STATS = {
    "sum": ["sum", "total", "合计", "总和", "总计", "求和", "总额"],
    "median": ["median", "中位数"],
    "mean": ["mean", "average", "avg", "平均", "均值"],
    "count": ["count", "counts", "how many", "多少", "数量", "计数", "记录数"],
}


def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


def mentions(text, term):
    if not term:
        return False
    key = re.escape(normalize(term))
    if term.isascii():
        key = key.replace("_", r"[_ -]")
        return re.search(r"(?<![a-z0-9])" + key + r"(?![a-z0-9])", text) is not None
    return key in text


def role_name(field):
    return re.sub(r"[^a-z0-9\u3400-\u9fff]", "", normalize(field.name.split(".")[-1]))


def compatible(field, needs):
    kind = needs.removesuffix("?")
    return (field.distinct > 0 and (kind == "label" or kind == field.kind)
            and (kind != "category" or field.distinct <= 8))


@dataclass
class Intent:
    fields: list[Field]
    indices: list[int]
    config: dict
    choices: list[dict]
    basis: str
    warnings: list[str]
    matches: list[str]

    @property
    def spec(self):
        return METHODS[self.config["method"]]

    def column(self, key):
        i = self.config.get(key)
        return self.fields[i] if i is not None else None

    def records(self, *keys):
        """Yield complete cases. The primary key is always the original array index."""
        columns = [self.column(k) for k in keys]
        for i in self.indices:
            vals = [f.values[i] for f in columns]
            if None not in vals:
                yield i, *vals


def plan(source, question="", config=None, indices=None):
    require(isinstance(question, str) and len(question) <= 600, "Keep the file question under 600 characters.")
    config = {} if config is None else config
    require(isinstance(config, dict) and config.keys() <= {"method", "stat", "period", "types", *ROLES},
            "Use only the available method and field controls.")
    requested = config.get("method", "auto")
    require(isinstance(requested, str) and requested in {*METHODS, "auto"}, "Choose a supported analysis.")
    fields = infer(source, config.get("types"))
    n = len(source["rows"])
    indices = list(range(n)) if indices is None else list(indices)
    require(indices and all(type(i) is int and 0 <= i < n for i in indices)
            and len(indices) == len(set(indices)), "Select valid rows in this file.")
    text = normalize(question.strip())
    used = [f for f in fields if any(f.values[i] is not None for i in indices)]
    require(used, "All cells are missing for this selection. Check the data or select more rows.")
    present = {f.index: len({f.values[i] for i in indices} - {None}) for f in used}
    named = [f for f in used if mentions(text, f.name)]
    # Preserve input order for equally good measurements. Never pick the most extreme result.
    used.sort(key=lambda f: (f not in named, present[f.index] == 1))
    def of_type(k):
        return [f for f in used if f.kind == k]

    def special(key, pool):
        return next((f for f in pool if role_name(f) in SPECIAL[key]), None)

    numeric, time = of_type("number"), of_type("date")
    groups = [f for f in of_type("category") if present[f.index] <= 80]
    groups.sort(key=lambda f: (f not in named, present[f.index] == 1, present[f.index] > 14))
    ordinary = groups + time + of_type("text") + of_type("identifier") + numeric
    ordinary += [f for f in used if f not in ordinary]
    requested_stats = [k for k, terms in STATS.items() if any(mentions(text, w) for w in terms)]
    hits = {k: [w for w in item["keywords"] if mentions(text, w)] for k, item in METHODS.items()}
    options = []
    warnings = []

    def offer(key, bindings, reason, delta=0, automatic=True):
        spec = METHODS[key]
        pairs = list(zip(bindings, spec["roles"], strict=True))
        if any(not (compatible(f, needs) if f else needs.endswith("?")) for f, (_, needs) in pairs):
            return
        ids = [f.index for f in bindings if f]
        if len(ids) != len(set(ids)):
            return
        stats = spec["stats"]
        stat = next((k for k in requested_stats if k in stats), stats[0] if stats else None)
        if key == "series" and not bindings[1]:
            stat = "count"
        defaults = dict(method=key, stat=stat, **{k: f.index if f else None for k, f in zip(ROLES, bindings)})
        active = [w for w in hits[key] if not any(normalize(w) == normalize(f.name) for f in named)]
        weight = 200 if active else 0
        weight += sum(24 for f in bindings if f and f in named)
        score = spec["priority"] + delta + weight
        options.append(dict(method=key, label=spec["label"], reason=reason, defaults=defaults,
                            roles=spec["roles"], stats=stats, score=score, automatic=automatic,
                            signals=active))

    if time:
        t = time[0]
        varied = present[t.index]
        strong = varied >= 2 and (varied >= len(indices)*.25 or varied >= 6)
        offer("series", [t, numeric[0] if numeric else None],
              f"{t.name} has {varied:,} ordered time values. Repeated times can be grouped.",
              0 if strong else -30, varied >= 2)
    if numeric:
        num = numeric[0]
        if ordinary:
            candidates = [f for f in ordinary if f != num]
            if candidates:
                g = candidates[0]
                offer("compare", [g, num], f"{g.name} has {present[g.index]:,} labels for comparing {num.name}.",
                      0 if g.kind == "category" else -25,
                      g.kind in {"category", "date"} and 1 < present[g.index] <= 60)
        offer("distribution", [num], f"{num.name} has {present[num.index]:,} distinct numeric values.")
    if len(numeric) >= 2:
        a, b = numeric[:2]
        hue = next((f for f in groups if 1 < present[f.index] <= 8), None)
        offer("pairs", [a, b, hue], f"{a.name} and {b.name} are numeric measurements on the same records.",
              0 if min(present[a.index], present[b.index]) > 1 else -32, len(indices) > 1)
        success, trials = special("success", numeric), special("trials", numeric)
        eligible = bool(success and trials)
        left, right = (success, trials) if eligible else (a, b)
        label = next((f for f in ordinary if f not in (left, right)), None)
        if label:
            offer("rates", [label, left, right], "Check integer successes against positive trial counts by group.",
                  automatic=eligible and present[label.index] <= 30)
    fallback = ordinary[0]
    offer("counts", [fallback], f"Record counts preserve the observed labels of {fallback.name}.",
          -10 if fallback.kind in {"text", "identifier"} else 0)
    if len(ordinary) >= 2:
        two = ordinary[:2]
        offer("crosstab", two, "Count the records in each observed combination of two fields.",
              automatic=(len(groups) >= 2 and all(1 < present[f.index] <= 12 for f in two)))
        left, right = special("left", used), special("right", used)
        endpoints = bool(left and right)
        if not endpoints:
            left, right = two
        weight = special("strength", [f for f in numeric if f not in (left, right)])
        offer("connections", [left, right, weight], "Treat the endpoint columns as unordered pairs. "
              "The direction of a relationship cannot be inferred from the values.", automatic=endpoints)

    options.sort(key=lambda opt: (-opt["score"], opt["method"]))
    if requested == "auto":
        choice = next((o for o in options if o["automatic"] or o["signals"]), None)
        require(choice, "No compatible method for this selection. Check the detected fields.")
        if text and not choice["signals"] and not named and not requested_stats:
            warnings.append("No supported method or column matched this question. Showing an automatic summary.")
        if text:
            warnings.append("Questions match field names and analysis keywords only. Check the chosen fields. "
                            "Filters, causal claims and predictions are outside this mode.")
    else:
        choice = next((o for o in options if o["method"] == requested), None)
        if choice is None:
            raise FileError("This method needs different column types or more rows. Check the fields.")
    chosen = choice["defaults"] | config | {"method": choice["method"], "types": config.get("types") or {}}
    used_ids = []
    for key, (_, need) in zip(ROLES, choice["roles"]):
        index = chosen.get(key)
        if index is None and need.endswith("?"):
            continue
        require(type(index) is int and 0 <= index < len(fields) and compatible(fields[index], need),
                "Choose a compatible column for each role.")
        used_ids.append(index)
    require(len(used_ids) == len(set(used_ids)), "Use distinct columns for each role.")
    require(all(chosen.get(k) is None for k in ROLES[len(choice["roles"]):]),
            "Remove unused field assignments.")
    stats = choice["stats"]
    require(chosen["stat"] in (stats or [None]), "Choose a compatible calculation.")
    if chosen["method"] == "series":
        period = next((key for key, words in {"year": ("annual", "annually", "yearly", "每年", "年度", "逐年"),
                       "month": ("monthly", "每月", "按月"), "day": ("daily", "按天", "每日")}.items()
                       if any(mentions(text, w) for w in words)), "auto")
        chosen["period"] = config.get("period", period)
        require(chosen["period"] in ("auto", "year", "month", "day"), "Choose a supported time period.")
        if chosen["stat"] == "count":
            chosen["y"] = None
        else:
            require(chosen["y"] is not None, "Choose a numeric measure or count records.")
    else:
        chosen.pop("period", None)
    if chosen["stat"] == "sum":
        units = [fields[i].unit for i in used_ids]
        require("%" not in units, "Percentages should not be added. Choose mean or median.")
    basis = (choice["reason"] if requested == "auto" and not set(ROLES).intersection(config) else
             "Using the selected calculation and field assignments.")
    return Intent(fields, indices, chosen, options, basis, warnings, choice["signals"])
