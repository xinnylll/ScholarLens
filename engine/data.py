"""OpenAlex import and read-only, bounded analytical SQL."""

import sqlite3 as sql, json, gzip, hashlib, time, re, math
from pathlib import Path
from contextlib import closing
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".local"
STATE.mkdir(exist_ok=True)
META = json.loads((ROOT / "data/snapshot.json").read_text())
DB = STATE / (META["sha256"][:14] + ".db")
SCHEMA = """
CREATE TABLE papers(paper_id TEXT PRIMARY KEY,title TEXT,year INT,doi TEXT,citations INT,topic TEXT,team_size INT,institutions INT,missing_affiliations INT);
CREATE TABLE authors(author_id TEXT PRIMARY KEY,name TEXT,home TEXT,country TEXT,works INT);
CREATE TABLE credits(paper_id TEXT,author_id TEXT,PRIMARY KEY(paper_id,author_id));
CREATE INDEX by_author ON credits(author_id,paper_id);
CREATE TABLE affiliations(paper_id TEXT,author_id TEXT,institution_id TEXT,institution TEXT,country TEXT,PRIMARY KEY(paper_id,author_id,institution_id));
CREATE TABLE refs(paper_id TEXT,cited_id TEXT,PRIMARY KEY(paper_id,cited_id));
"""
TABLES = ["papers", "authors", "credits", "affiliations", "refs"]
NOTES = """SQLite. OpenAlex snapshot of articles with the TVCG DOI prefix, 2019–2024.
papers stores one row per work. year is publication_year. citations is snapshot cited_by_count. topic is primary_topic.display_name and may be null.
papers.team_size is the length of the source authorships list, before ID filtering or deduplication. Empty lists give zero. Entries without an author ID still count.
papers.institutions counts distinct reported institution IDs across all bylines. missing_affiliations counts bylines without a resolvable institution. At least two known institutions prove multi-institution participation, otherwise missing records can leave status unknown.
credits unique (paper_id,author_id) uses resolved IDs only. affiliations can have multiple records per byline. The key is (paper_id,author_id,institution_id). Both IDs are required. country is the reported institution country code or null.
authors stores one row per resolved author ID. works counts distinct snapshot papers. home is the most frequent institution by distinct papers over the full snapshot, breaking ties by institution ID. authors.country describes that home.
refs stores one row per distinct directed (paper_id,cited_id) pair. paper_id cites cited_id. External cited IDs are included. Works with empty reference lists have no outgoing rows.
Use stable IDs. Avoid double counting when joining. SQLite supports windows, json_group_array, sqrt and log. No read_csv, extensions or external data."""


def prepare():
    if DB.exists():
        return
    blob = (ROOT / "data/works.json.gz").read_bytes()
    assert hashlib.sha256(blob).hexdigest() == META["sha256"]
    tmp = DB.with_suffix(".building")
    if tmp.exists():
        tmp.unlink()
    db = sql.connect(tmp)
    db.executescript(SCHEMA)
    names = {}
    home = defaultdict(Counter)
    org = {}
    counts = Counter()
    for pid, title, y, doi, cit, topic, people, refs in json.loads(gzip.decompress(blob)):
        places = set()
        seen = set()
        pairs = set()
        missing = 0
        for aid, name, inst in people:
            if not inst:
                missing += 1
            places.update(x[0] for x in inst)
            if not aid:
                continue
            if aid not in seen:
                db.execute("INSERT INTO credits VALUES (?,?)", (pid, aid))
                counts[aid] += 1
                seen.add(aid)
                names[aid] = name or aid
            for iid, label, country in inst:
                if (aid, iid) in pairs:
                    continue
                pairs.add((aid, iid))
                org[iid] = (label, country)
                home[aid][iid] += 1
                db.execute(
                    "INSERT INTO affiliations VALUES (?,?,?,?,?)", (pid, aid, iid, label, country)
                )
        db.execute(
            "INSERT INTO papers VALUES (?,?,?,?,?,?,?,?,?)",
            (pid, title, y, doi, cit, topic, len(people), len(places), missing),
        )
        db.executemany("INSERT OR IGNORE INTO refs VALUES (?,?)", ((pid, r) for r in refs))
    for a, n in names.items():
        inst = min(home[a], key=lambda k: (-home[a][k], k), default=None)
        db.execute(
            "INSERT INTO authors VALUES (?,?,?,?,?)",
            (a, n, *org.get(inst, ("Unknown", None)), counts[a]),
        )
    db.commit()
    db.close()
    tmp.replace(DB)


def context():
    with closing(sql.connect(DB)) as c:
        counts = {k: c.execute("select count(*) from " + k).fetchone()[0] for k in TABLES}
        years = c.execute("select year,count(*) from papers group by year order by year").fetchall()
        return {**META, "counts": counts, "years": years}


def checked_rows(tables, selection):
    selected = {}
    if not isinstance(selection, dict):
        raise ValueError("Invalid selection")
    for k, idx in selection.items():
        if not idx:
            continue
        if k not in tables or not isinstance(idx, list) or len(idx) > 3000:
            raise ValueError("Invalid selection range")
        if any(type(i) != int or i < 0 or i >= len(tables[k]) for i in idx):
            raise ValueError("Selection belongs to another view")
        selected[k] = [tables[k][i] for i in sorted(set(idx))]
    return selected


def quote(n):
    return '"' + n.replace('"', '""') + '"'


def identifier(k):
    if (
        not re.fullmatch("[A-Za-z][a-zA-Z0-9_]{0,39}", k)
        or k.lower() in TABLES
        or k.lower().startswith(("prev_", "picked_", "sqlite_"))
    ):
        raise ValueError("Choose a unique simple output table name: " + str(k))
    return quote(k)


def attach(db, key, rows):
    cols = list(rows[0])
    nm = quote(key)
    db.execute("CREATE TEMP TABLE " + nm + " (" + ",".join(map(quote, cols)) + ")")
    db.executemany(
        "INSERT INTO " + nm + " VALUES (" + ",".join("?" for _ in cols) + ")",
        ([r[c] for c in cols] for r in rows),
    )


def summarize(tables, limit=2):
    # A bounded sample, never a full database dump.
    return {
        k: {
            "count": len(v),
            "columns": list(v[0]) if v else [],
            "sample": [
                {c: (a[:125] if isinstance(a, str) else a) for c, a in row.items()}
                for row in v[:limit]
            ],
        }
        for k, v in tables.items()
    }


def profile():
    with closing(sql.connect(DB)) as db:
        db.row_factory = sql.Row
        return {
            k: {
                "count": db.execute("select count(*) from " + k).fetchone()[0],
                "sample": dict(db.execute("select * from " + k + " limit 1").fetchone()),
            }
            for k in TABLES
        }


SAFE_FUNCTIONS = set(
    "abs round sum avg count max min total group_concat coalesce ifnull nullif cast replace trim ltrim rtrim instr typeof length substr substring printf format lower upper like glob unicode hex rank dense_rank row_number ntile lead lag percent_rank cume_dist first_value last_value sqrt log ln log10 exp pow power floor ceil ceiling date strftime json_group_array json_array json_object json_extract json_array_length iif mod sign".split()
)


def query_policy():
    """Describe the existing read-only interface. No generated SQL is executed here."""
    return {
        "statements": "One SELECT per output, non-recursive WITH and window functions allowed.",
        "stages": [
            "Queries prepare inputs before any operators. Never use placeholders for missing fields.",
            "Operators compute exactly the fields in the catalog. Do not request unsupported outputs.",
            "Optional enrichments add columns after operators on bounded results. Each target maps to "
            "SELECT t.*, ... AS new_field FROM prev_target t ... ORDER BY t.rowid. Join other prev_ tables "
            "by their stable keys. Preserve every original field and row order. Prefer direct outputs.",
        ],
        "relations": "Read only the supplied tables and previously completed named outputs.",
        "limits": "Recursive common table expressions, metadata queries and extensions are denied.",
        "functions": sorted(SAFE_FUNCTIONS),
    }


def authorize(op, x, y, db, src):
    if op == sql.SQLITE_SELECT:
        return sql.SQLITE_OK
    if op == sql.SQLITE_READ and (db == "temp" or x in TABLES):
        return sql.SQLITE_OK
    if op == sql.SQLITE_FUNCTION and str(y).lower() in SAFE_FUNCTIONS:
        return sql.SQLITE_OK
    return sql.SQLITE_DENY


def restricted_statement(db, statement):
    """Return actionable, fixed diagnostics without disclosing the rejected SQL."""
    denied = None

    def inspect(op, x, y, database, source):
        nonlocal denied
        decision = authorize(op, x, y, database, source)
        if decision == sql.SQLITE_DENY and denied is None:
            denied = op
        return decision

    db.set_authorizer(inspect)
    try:
        return db.execute(statement)
    except sql.DatabaseError:
        if denied == sql.SQLITE_RECURSIVE:
            raise sql.DatabaseError("Recursive queries are disabled. Use a non-recursive WITH or window "
                                    "functions over the supplied rows.") from None
        if denied == sql.SQLITE_FUNCTION:
            raise sql.DatabaseError("Function is not authorized. Use only functions in query_policy.") from None
        if denied == sql.SQLITE_READ:
            raise sql.DatabaseError("Read is not authorized. Use only the supplied relations.") from None
        if denied is not None:
            raise sql.DatabaseError("Operation is not authorized. Use a read-only SELECT.") from None
        raise


# Audited, immutable relational inputs for this dataset. Only server-side
# statements may use these higher bounds. Renderer type plays no role here.
RELATIONS = json.loads(Path(__file__).with_name("compute").joinpath("relations.yaml").read_text("utf8"))


def projections():
    return {k: {p: v[p] for p in ("description", "graph", "fields")} for k, v in RELATIONS.items()}


def query(queries, previous=None, selection=None, stop=lambda: False, *, projection=None):
    max_rows, max_size = 3000, 1000000
    if projection is not None:
        if (not isinstance(projection, str) or projection not in RELATIONS or queries
                or any((selection or {}).values())):
            raise ValueError("Use one registered full population without SQL or a row selection")
        queries = RELATIONS[projection]["queries"]
        max_rows, max_size = 50000, 12000000
        previous = None
    if not isinstance(queries, dict) or not 1 <= len(queries) <= 5:
        raise ValueError("Provide 1–5 named SQL statements")
    previous = previous or {}
    picked = checked_rows(previous, selection or {})
    db = sql.connect(DB.as_uri() + "?mode=ro&immutable=1", uri=True, cached_statements=0)
    db.row_factory = sql.Row
    out = {}
    try:
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA hard_heap_limit=134217728")
        db.setlimit(sql.SQLITE_LIMIT_LENGTH, 500000)
        db.setlimit(sql.SQLITE_LIMIT_COLUMN, 48)
        db.setlimit(sql.SQLITE_LIMIT_EXPR_DEPTH, 55)
        db.setlimit(sql.SQLITE_LIMIT_SQL_LENGTH, 16000)
        for k, v in previous.items():
            if v:
                attach(db, "prev_" + k, v)
            attach(db, "picked_" + k, picked.get(k, v[:1]))
            if k not in picked:
                db.execute("DELETE FROM " + quote("picked_" + k))
        until = time.monotonic() + 5
        db.set_progress_handler(lambda: int(time.monotonic() > until or stop()), 2500)
        for key, statement in queries.items():
            identifier(key)
            if not isinstance(statement, str) or not re.match(
                r"^\s*(SELECT|WITH)\b", statement, re.I
            ):
                raise ValueError("Expected a single SELECT or WITH query")
            cur = restricted_statement(db, statement)
            cols = [f[0] for f in cur.description]
            if len(set(s.lower() for s in cols)) != len(cols):
                raise ValueError("Duplicate output columns")
            rows = []
            size = 0
            for r in cur:
                row = dict(r)
                size += len(json.dumps(row, allow_nan=False))
                if size > max_size or len(rows) >= max_rows:
                    raise ValueError(
                        "Too many results. Aggregate or narrow the sample, and disclose the scope."
                    )
                rows.append(row)
            if not rows:
                raise ValueError(
                    f"No rows for {key}. Check fields or scope. Never ignore user filters."
                )
            db.set_authorizer(None)
            attach(db, key, rows)
            out[key] = rows
        return out
    finally:
        db.close()
