"""Optional SQL after registered computations. Preserve every source column and index."""

from .data import query
from .serialization import fingerprint


def enrich(tables, statements, stop=lambda: False):
    if not statements:
        return tables, []
    if not isinstance(statements, dict) or not statements.keys() <= tables.keys():
        raise ValueError("Use an existing table as the enrichment target")
    if len(statements) > 5 or any(len(rows)>3000 for rows in tables.values()):
        raise ValueError("Enrichments require at most five queries and bounded input tables")
    # query() already provides prev_* inputs, an immutable database, the SQL
    # authorizer, column/byte limits, progress cancellation and a deadline.
    requests = {f"derived{i}": sql for i,sql in enumerate(statements.values())}
    answers = query(requests, previous=tables, stop=stop)
    revised, trace = dict(tables), []
    for name, alias in zip(statements, requests, strict=True):
        original, extended = tables[name], answers[alias]
        added = list(extended[0])[len(original[0]):]
        if len(original) != len(extended) or not added or list(extended[0])[:len(original[0])] != list(original[0]):
            raise ValueError(f"enrichments.{name}: SELECT original.*, then new fields. Return one row per input")
        for i, (before, after) in enumerate(zip(original, extended, strict=True)):
            if any(after[k] != v or type(after[k]) is not type(v) for k,v in before.items()):
                raise ValueError(f"enrichments.{name}: changed source row {i}. Preserve order by original.rowid")
        revised[name] = extended
        trace.append(dict(table=name, fields=added, query_hash=fingerprint(statements[name]),
                          rows=len(extended), source="preserved input row index", input_hash=fingerprint(tables)))
    return revised, trace
