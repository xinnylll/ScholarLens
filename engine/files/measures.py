"""Read-only aggregations and their exact row memberships.

Only the typed values of the chosen fields enter calculations. A membership
contains integer source indexes, never a string interpreted as SQL or JS.
"""

from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import ceil, fsum, log2
from statistics import StatisticsError, correlation, median

from ..compute import execute
from .profile import epoch
from .reader import require


def fmt(v, unit=""):
    if v and (abs(v) < .001 or abs(v) >= 1e10):
        n = f"{v:.5g}"
    else:
        n = f"{v:,.4f}".rstrip("0").rstrip(".")
    return n + "%" if unit == "%" else unit + n


def label(v):
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def plural(n, term):
    return f"{n:,} {term}" + ("" if n == 1 else "s")


def compact(v, n=60):
    v = " ".join(str(v).split())
    return v if len(v) <= n else v[:n-1] + "…"


@dataclass
class Result:
    title: str
    explanation: str
    caption: str
    tables: dict
    members: dict
    semantics: str
    axes: dict
    facts: dict
    operators: list = field(default_factory=list)
    lineage: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    network: dict | None = None
    notes: list = field(default_factory=list)

    def validate(self, intent):
        available = set(intent.indices)
        covered = set()
        require(set(self.tables) == set(self.members), "The result is missing a row mapping.")
        for table, rows in self.tables.items():
            lists = self.members[table]
            require(rows and len(rows) == len(lists), "Every result row needs a source.")
            for ids in lists:
                require(ids and len(ids) == len(set(ids)) and set(ids) <= available,
                        "Result membership fell outside the selection.")
                covered.update(ids)
        self.facts.update(scope=len(available), used=len(covered), excluded=len(available-covered))
        if available - covered:
            self.notes.append(f"{len(available-covered):,} of {len(available):,} rows excluded for "
                              "missing or invalid required values.")
        return self


def simple(title, method, caption, rows, memberships, semantics, axes, facts, **kw):
    return Result(title, method, caption, {"observations": rows}, {"observations": memberships},
                  semantics, axes, facts, **kw)


def summarize(values, method):
    if method == "count":
        return len(values)
    if method == "median":
        return median(values)
    total = fsum(values)
    return total if method == "sum" else total/len(values)


def description(stat, f):
    if stat == "count":
        return "Records"
    return f.name if f.name.casefold().split()[0] == stat else stat.capitalize() + " " + f.name


def date_groups(records, period):
    """Pick the finest shared time grain that fits the display, in UTC."""
    if period != "auto":
        length = {"day": 10, "month": 7, "year": 4}[period]
        require(all(len(s) >= length for _, s, *_ in records),
                "Choose a time period no finer than the date values in your file.")
    for grain, key in (("timestamp", lambda s: s), ("day", lambda s: s[:10]),
                       ("month", lambda s: s[:7]), ("year", lambda s: s[:4]),
                       ("decade", lambda s: s[:3] + "0"), ("century", lambda s: s[:2] + "00")):
        if period not in ("auto", grain):
            continue
        grouped = defaultdict(list)
        for i, s, *v in records:
            grouped[key(s)].append((i, v[0] if v else 1))
        if len(grouped) <= 480:
            return grain, grouped
    require(False, "Too many periods. Choose a coarser time unit or automatic grouping.")


def series(intent):
    x, y = intent.column("x"), intent.column("y")
    stat = intent.config["stat"]
    records = list(intent.records("x", "y") if y else intent.records("x"))
    require(records, "No complete time observations. Try another measure or count records.")
    grain, grouped = date_groups(records, intent.config["period"])
    label_y = (y.name if y and stat == "mean" and len(records) == len(grouped) else description(stat, y))
    unit = y.unit if y else ""
    rows, refs = [], []
    for stamp, data in sorted(grouped.items()):
        val = summarize([v for _, v in data], stat)
        rows.append(dict(date=stamp, instant=epoch(stamp), value=val, n=len(data)))
        refs.append([i for i, _ in data])
    first, last = rows[0], rows[-1]
    change = last["value"]-first["value"]
    if len(rows) == 1:
        caption = f"One observed period, {first['date']}, with {label_y} of {fmt(first['value'], unit)}."
    else:
        direction = "increased" if change > 0 else "decreased" if change < 0 else "had no net change"
        delta = fmt(abs(change)) + " percentage points" if unit == "%" else fmt(abs(change), unit)
        caption = (f"{label_y} {direction}" + (f" by {delta}" if change else "")
                   + f", from {fmt(first['value'], unit)} in {first['date']} to "
                     f"{fmt(last['value'], unit)} in {last['date']} across {len(rows):,} observed periods.")
    distinct = len({s for _, s, *_ in records})
    method = f"Group by {x.name} and calculate {description(stat, y).lower()} within each period."
    if len(rows) > 1:
        method += " Compare the first and last values."
    notes = ["Only observed periods contribute. No interpolation or extrapolation in the calculation."]
    if grain != "timestamp":
        notes.append(f"Grouped {distinct:,} distinct times by {grain}. All complete records contribute.")
    # Break joins at gaps relative to the usual period. Preserve the original time spacing.
    steps = [b["instant"]-a["instant"] for a, b in zip(rows, rows[1:])]
    only_years = all(len(r["date"]) == 4 for r in rows)
    only_months = all(len(r["date"]) == 7 for r in rows)
    usual = (366*86400000 if only_years and grain in ("timestamp", "year") else
             31*86400000 if only_months else median(steps) if steps else 0)
    for j, row in enumerate(rows):
        row["gap"] = j > 0 and steps[j-1] > 1.65 * usual
    require(len({r["instant"] for r in rows}) == len(rows),
            "Mixed date precision gives duplicate times. Standardize the date column first.")
    if len(rows) == 1:
        first.update(label=first["date"], position=1)
    return simple(f"{label_y} by {x.name}", method, caption, rows, refs,
                  "ordered" if len(rows) > 1 else "ranked", dict(x=x.name, y=label_y, unit=unit),
                  dict(periods=len(rows), first=first["value"], last=last["value"],
                       change=change, grain=grain), notes=notes)


def grouped(intent):
    x, y = intent.column("x"), intent.column("y")
    stat = intent.config["stat"] or "count"
    unit = y.unit if y else ""
    groups = defaultdict(list)
    for i, key, *v in (intent.records("x", "y") if y else intent.records("x")):
        groups[key].append((i, v[0] if v else 1))
    require(groups, "No records have all the required values. Choose different fields.")
    label_y = description(stat, y)
    summaries = [(k, summarize([v for _, v in data], stat), [i for i, _ in data])
                 for k, data in groups.items()]
    focus = intent.config.get("focus", "highest")
    direction = 1 if focus == "lowest" else -1
    summaries.sort(key=lambda r: (direction * r[1], str(r[0])))
    notes = []
    total_groups = len(summaries)
    limit = 14
    if total_groups > limit:
        # Keep extreme values when the question explicitly asks for a rank.
        # Otherwise pool by sample size, independently of the measured value.
        by_value = focus == "lowest" or "highest" in intent.matches
        ordered = ([r[0] for r in summaries] if by_value else
                   sorted(groups, key=lambda k: (-len(groups[k]), str(k))))
        keep = set(ordered[:limit-1])
        summaries = [r for r in summaries if r[0] in keep]
        other = [v for k in ordered[limit-1:] for v in groups[k]]
        name = f"Other ({total_groups-len(keep):,} labels)"
        while name in groups:
            name = "·" + name
        summaries.append((name, summarize([v for _, v in other], stat), [i for i, _ in other]))
        criterion = focus + " values" if by_value else "most frequent labels"
        notes.append(f"Showing the {limit-1} {criterion}, with ties sorted by label. "
                     "All remaining records are pooled and recalculated as Other.")
    rows, refs = [], []
    for j, (k, v, ids) in enumerate(summaries):
        rows.append(dict(label=label(k), value=v, n=len(ids), position=len(summaries)-j))
        refs.append(ids)
    lead = rows[0]
    individual = rows[:-1] if notes else rows
    peak = max(r["value"] for r in individual)
    ties = sum(r["value"] == lead["value"] for r in individual)
    qualifier = "separately shown " if notes else ""
    measure = fmt(lead["value"], unit)
    if total_groups == 1:
        caption = f"{compact(lead['label'])} is the only observed group. {label_y} is {measure}."
    elif ties == len(rows) and not notes:
        caption = (f"All {ties:,} groups have the same number of records ({measure} each)." if stat == "count"
                   else f"All {ties:,} groups have the same {label_y.lower()} of {measure}.")
    elif stat == "count":
        adjective = "fewest" if focus == "lowest" else "most"
        subject = f"{ties:,} {qualifier}groups tie for" if ties > 1 else f"{compact(lead['label'])} has"
        caption = f"{subject} the {adjective} records ({measure}" + (" each)." if ties > 1 else ").")
        if notes and ties == 1:
            caption = f"Among {qualifier}groups, " + caption
    elif ties > 1:
        caption = f"{ties:,} {qualifier}groups tie for the {focus} {label_y.lower()} at {measure}."
    else:
        caption = (f"Among {qualifier}groups, {compact(lead['label'])} has the {focus} "
                   f"{label_y.lower()} at {measure} ({plural(lead['n'], 'source row')}).")
    return simple(f"{label_y} by {x.name}", f"Group by {x.name} and calculate {label_y.lower()} on complete records.",
                  caption, rows, refs, "ranked", dict(x=x.name, y=label_y, unit=unit),
                  dict(groups=total_groups, peakShown=peak, tiesShown=sum(r["value"] == peak for r in individual),
                       focus=focus, highlighted=lead["value"], highlightedTies=ties), notes=notes)


def distribution(intent):
    x = intent.column("x")
    data = list(intent.records("x"))
    require(data, "No valid numeric observations.")
    values = [v for i, v in data]
    low, high = min(values), max(values)
    bins = min(32, max(4, ceil(log2(len(values)))+1)) if high > low else 1
    step = (high-low)/bins
    boundaries = [low+j*step for j in range(1, bins)]
    groups = defaultdict(list)
    for i, val in data:
        k = bisect_right(boundaries, val)
        groups[k].append(i)
    rows, refs = [], []
    for k, ids in sorted(groups.items()):
        a, b = low+k*step, (low+(k+1)*step if k < bins-1 else high)
        span = fmt(a, x.unit) if a == b else f"[{fmt(a, x.unit)}, {fmt(b, x.unit)}" + ("]" if k == bins-1 else ")")
        rows.append(dict(lower=a, upper=b, midpoint=(a+b)/2, value=len(ids), label=span,
                         position=len(groups)-len(rows), n=len(ids)))
        refs.append(ids)
    mid = median(values)
    stat = intent.config.get("stat") or "median"
    center = summarize(values, stat)
    caption = (f"{description(stat, x)} is {fmt(center, x.unit)} across {plural(len(values), 'record')}. "
               f"Observed values range from {fmt(low, x.unit)} to {fmt(high, x.unit)}.")
    method = (f"{bins} equal-width bins by Sturges’ rule (minimum 4, maximum 32). "
              "Bins include the left endpoint. Only the last includes the right endpoint. "
              "Empty intervals have no selectable records." if bins > 1 else "All valid values coincide.")
    if len(rows) < 3:
        method += " Show the occupied intervals as individual counts."
    return simple(f"Distribution of {x.name}", method, caption, rows, refs,
                  "bins" if len(rows) >= 3 else "ranked", dict(x=x.name, y="Records", xUnit=x.unit),
                  dict(min=low, max=high, median=mid, mean=fsum(values)/len(values), bins=bins,
                       statistic=stat, summary=center))


def pairs(intent):
    x, y, z = (intent.column(r) for r in "xyz")
    records = list(intent.records("x", "y"))
    require(len(records) >= 2, "Select at least two complete pairs or inspect a distribution.")
    xs, ys = [a for _, a, _ in records], [b for _, _, b in records]
    try:
        r = max(-1., min(1., correlation(xs, ys)))
    except StatisticsError:
        r = None
    notes = ["Pearson’s r describes a linear association. It does not establish causation."]
    if len(records) < 3:
        notes.append("Two pairs cannot establish a reliable pattern.")
    if r is None:
        caption = f"Pearson’s r is undefined across {len(records):,} pairs because a measure is constant."
    else:
        caption = (f"Pearson’s r for {x.name} and {y.name} is {r:.4f} across "
                   f"{len(records):,} complete pairs.")
    groups = defaultdict(list)
    for i, a, b in records:
        groups[a, b].append(i)
    binned = len(groups) > 1800
    if binned:
        groups.clear()
        limits = [(min(v), max(v)) for v in (xs, ys)]
        def cell(v, bounds):
            low, high = bounds
            return min(27, int((v-low)/(high-low)*28)) if high > low else 0
        for i, a, b in records:
            groups[cell(a, limits[0]), cell(b, limits[1])].append(i)
        notes.append("Large table. Each position is the mean of all pairs in a nonempty cell of a 28 × 28 grid. "
                     "Correlation uses all original pairs.")
    elif len(records) > len(groups):
        notes.append("Coincident pairs share one mark. Inspect its count and contributing rows.")
    if z:
        notes.append(f"Color groups use {z.name}. Mixed or missing labels are retained.")
    rows, refs = [], []
    for pair, ids in sorted(groups.items()):
        a, b = pair
        if binned:
            a = fsum(x.values[i] for i in ids)/len(ids)
            b = fsum(y.values[i] for i in ids)/len(ids)
        out = dict(first=a, second=b, n=len(ids))
        if z:
            labels = {z.values[i] for i in ids}
            out["group"] = "Mixed labels" if len(labels) > 1 else (next(iter(labels)) or "Missing label")
        rows.append(out)
        refs.append(ids)
    if len(rows) == 1:
        rows[0].update(label=f"({fmt(xs[0])}, {fmt(ys[0])})", value=len(records), position=1)
    return simple(f"{y.name} vs {x.name}", "Pair numeric measurements on the same row. "
                  "Compute Pearson’s r before grouping coincident points.", caption, rows, refs,
                  "paired" if len(rows) >= 2 else "ranked",
                  dict(x=x.name, y=y.name, unit=y.unit, xUnit=x.unit, color=z.name if z else "",
                       countSize=any(row["n"] > 1 for row in rows)) if len(rows) >= 2
                  else dict(x="Observed pair", y="Records"),
                  dict(pearson=r, pairs=len(records), pooled=binned), notes=notes)


def crosstab(intent):
    x, y = intent.column("x"), intent.column("y")
    records = list(intent.records("x", "y"))
    require(records, "Choose two columns with overlapping records.")
    columns = sorted({a for _, a, _ in records})
    labels = sorted({b for _, _, b in records})
    require(max(len(columns), len(labels)) <= 16, "Use up to 16 labels per field for a cross-tabulation.")
    counts = defaultdict(list)
    for i, a, b in records:
        counts[a, b].append(i)
    rows, refs = [], []
    for (a, b), ids in sorted(counts.items()):
        rows.append(dict(column=label(a), row=label(b), value=len(ids), colIndex=columns.index(a),
                         rowIndex=len(labels)-labels.index(b), n=len(ids)))
        refs.append(ids)
    if len(rows) == 1:
        rows[0].update(label=f"{rows[0]['column']} / {rows[0]['row']}", position=1)
    peak = max(r["value"] for r in rows)
    focus = intent.config.get("focus", "highest")
    extreme = "minimum observed" if focus == "lowest" else "maximum"
    score = min(r["value"] for r in rows) if focus == "lowest" else peak
    ties = sum(r["value"] == score for r in rows)
    return simple(f"{y.name} by {x.name}", "Count complete rows by label combination. Blank cells have zero records.",
                  f"{len(rows):,} observed combinations across {len(records):,} records. "
                  f"The {extreme} count is {score:,} in {plural(ties, 'combination')}.", rows, refs,
                  "cells" if len(rows) > 1 else "ranked", dict(x=x.name, y=y.name if len(rows)>1 else "Records"),
                  dict(nonempty=len(rows), peak=peak, ties=sum(r["value"] == peak for r in rows),
                       focus=focus, highlighted=score, highlightedTies=ties))


def rates(intent):
    x, y, z = (intent.column(r) for r in "xyz")
    groups = defaultdict(list)
    for i, k, yes, total in intent.records("x", "y", "z"):
        require(yes.is_integer() and total.is_integer() and 0 <= yes <= total and total > 0,
                "Use integer counts with 0 ≤ successes ≤ trials and positive trials.")
        groups[k].append((i, int(yes), int(total)))
    require(0 < len(groups) <= 30, "Choose 1 to 30 groups with complete count data.")
    rows, refs = [], []
    for k, items in sorted(groups.items()):
        successes = sum(v for _, v, _ in items)
        total = sum(v for _, _, v in items)
        require(total <= 2**53-1, "Trial count exceeds the supported range.")
        rows.append(dict(label=label(k), successes=successes, trials=total, position=len(rows)+1, n=len(items)))
        refs.append([i for i, _, _ in items])
    operators = [dict(op="proportion.wilson", table="observations", success="successes", total="trials")]
    result = execute({"observations": rows}, operators)
    out = result.tables["observations"]
    focus = intent.config.get("focus", "highest")
    extreme = min if focus == "lowest" else max
    peak = extreme(out, key=lambda row: row["rate"])
    maximum = max(r["rate"] for r in out)
    ties = sum(r["rate"] == peak["rate"] for r in out)
    prefix = f"The {focus} observed proportion" if len(out) > 1 else "The observed proportion"
    caption = (f"{prefix} is {fmt(peak['rate']*100, '%')} for {compact(peak['label'])} "
               f"({peak['successes']:,} of {peak['trials']:,}, 95% Wilson interval "
               f"{fmt(peak['low95']*100, '%')} to {fmt(peak['high95']*100, '%')}).")
    if ties > 1:
        caption += f" {ties} groups tie for the {focus} proportion."
    return simple(f"{y.name} / {z.name} by {x.name}",
                  f"Sum counts within {x.name}. Compute the proportion and a 95% Wilson interval for each group.",
                  caption, out, refs, "interval", dict(x=x.name, y="Proportion", fraction=True),
                  dict(groups=len(out), peak=maximum, ties=sum(r["rate"] == maximum for r in out),
                       focus=focus, highlighted=peak["rate"], highlightedTies=ties), operators=operators,
                  lineage=result.lineage, trace=result.trace,
                  notes=["Intervals assume independent binary trials. Overlap is not a test of group differences."])


def connections(intent):
    x, y, z = (intent.column(r) for r in "xyz")
    entries = defaultdict(list)
    incident = defaultdict(list)
    for i, left, right, *weight in (intent.records("x", "y", "z") if z else intent.records("x", "y")):
        a, b = sorted((label(left), label(right)))
        require(a != b, "Self-connections require a different analysis. Choose a table summary.")
        require(max(len(a), len(b)) <= 120, "Use shorter endpoint identifiers.")
        w = weight[0] if weight else 1.
        require(w > 0, "Use positive strengths or leave the strength field unassigned.")
        entries[a, b].append((i, w))
        incident[a].append(i)
        incident[b].append(i)
    require(entries, "No complete connections found.")
    require(len(incident) <= 300 and len(entries) <= 1400,
            "This local connection analysis supports up to 300 endpoints and 1,400 unique pairs. "
            "Try counting records by endpoint or use a smaller file.")
    nodes = [dict(id=k, degree=0) for k in sorted(incident)]
    ordered = sorted(entries.items())
    degrees = Counter(n for pair in entries for n in pair)
    for node in nodes:
        node["degree"] = degrees[node["id"]]
    links = [dict(source=a, target=b, weight=fsum(w for _, w in values), n=len(values))
             for (a, b), values in ordered]
    roles = dict(table="entities", key="id", edges="links", source="source", target="target", weight="weight")
    ops = [dict(op="graph." + op, **roles) for op in ("components", "louvain", "betweenness")]
    result = execute({"entities": nodes, "links": links}, ops)
    out = result.tables["entities"]
    # Preserve the exact analytical column. The screen has different precision
    # from a double. A separate, traceable value avoids a false visual ordering.
    for row in out:
        row["display_betweenness"] = round(row["betweenness"], 4)
    projection = dict(source="betweenness", field="display_betweenness", decimals=4)
    lineage = next(o for o in result.lineage if o["op"] == "graph.betweenness")
    lineage["fields"].append(projection["field"])
    lineage["display"] = projection
    next(o for o in result.trace if o["op"] == lineage["op"])["display"] = projection
    components = len({r["component"] for r in out})
    groups = len({r["community"] for r in out})
    peak = max(r["betweenness"] for r in out)
    leaders = [r for r in out if r["betweenness"] == peak]
    findings = (f"{len(nodes):,} endpoints and {len(links):,} distinct links, "
                f"{plural(components, 'connected component')} and {plural(groups, 'Louvain group')}. ")
    if peak == 0:
        findings += "No endpoint lies on a shortest path between two others."
    elif len(leaders) == 1:
        findings += f"Node {compact(leaders[0]['id'])} has the highest normalized betweenness ({peak:.4f})."
    else:
        findings += f"{len(leaders)} endpoints tie for the highest normalized betweenness ({peak:.4f})."
    return Result(f"Connections between {x.name} and {y.name}",
                  "Treat endpoints as undirected. Pool repeated pairs by " +
                  (f"summing {z.name}" if z else "counting records") +
                  ". Compute connected components, strength-weighted Louvain groups and unweighted shortest-path betweenness.",
                  findings, result.tables,
                  dict(entities=[sorted(incident[r["id"]]) for r in nodes],
                       links=[[i for i, _ in items] for _, items in ordered]),
                  "links", dict(x=x.name, y=y.name, color="Louvain group"),
                  dict(nodes=len(nodes), links=len(links), components=components, groups=groups, peak=peak),
                  ops, result.lineage, result.trace, dict(roles, directed=False),
                  ["Direction is ignored. Selected endpoints show incident source rows. "
                   "Group and bridge measures use the entire observed network.",
                   "Size uses betweenness rounded to four decimals. The data table retains the original score."])


OPERATIONS = {"compare": grouped, "counts": grouped, "series": series, "pairs": pairs,
              "distribution": distribution, "crosstab": crosstab, "rates": rates, "connections": connections}


def calculate(intent):
    result = OPERATIONS[intent.config["method"]](intent).validate(intent)
    if intent.summary_only:
        result.caption = "Descriptive summary only. " + result.caption
        result.facts["summaryOnly"] = True
    return result
