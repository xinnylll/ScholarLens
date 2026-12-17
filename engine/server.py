"""Loopback-only HTTP application with streamed job events and immutable revisions."""

from contextlib import closing
import argparse, json, os, re, sqlite3, threading, time, secrets, uuid
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from mimetypes import guess_type
from .data import ROOT, STATE, DB, prepare, context, query, checked_rows
from .agents import Run, dump, configuration, preflight, fingerprint, Stopped
from .frame import frame, offline
from .compute import execute
from .design import validate_inputs
from .vis.ir import compile_ir
from .data import META

STORE = STATE / ("history-" + META["sha256"][:14] + ".sqlite")
TOKEN = secrets.token_hex(24)
JOBS = {}
GATE = threading.BoundedSemaphore(2)


def init():
    prepare()
    with closing(sqlite3.connect(STORE)) as c, c:
        c.execute("create table if not exists runs(id text primary key, doc text not null)")
        for path in sorted((ROOT / "evidence" / "gallery").glob("*.json")):
            d = json.loads(path.read_text("utf8"))
            if d.get("snapshot") == context()["sha256"]:
                c.execute(
                    "insert or ignore into runs values (?,?)",
                    (d["id"], dump(dict(d, example=True))),
                )


def save(d):
    with closing(sqlite3.connect(STORE)) as c, c:
        c.execute("insert into runs values (?,?)", (d["id"], dump(d)))


def read(key):
    with closing(sqlite3.connect(STORE)) as c, c:
        r = c.execute("select doc from runs where id=?", (key,)).fetchone()
    if not r:
        raise ValueError("Unknown analysis")
    return json.loads(r[0])


def summary():
    with closing(sqlite3.connect(STORE)) as c, c:
        rows = c.execute(
            """SELECT id, json_extract(doc,'$.title'), json_extract(doc,'$.parent'),
                      json_extract(doc,'$.created'), json_extract(doc,'$.example'),
                      json_extract(doc,'$.fingerprint'), json_extract(doc,'$.archived'),
                      json_extract(doc,'$.mock')
               FROM runs ORDER BY 4 DESC"""
        ).fetchall()
    return [
        dict(id=i, title=t, parent=p, created=x, example=bool(e), fingerprint=f, archived=bool(a), mock=bool(m))
        for i, t, p, x, e, f, a, m in rows
    ]


def rerun(child, base, selection, stop, notify):
    if child["parent"] != base["id"] or not child["queries"]:
        raise ValueError("Missing linked computation")
    if not any(
        re.search(r"\bpicked_" + re.escape(k) + r"\b", dump(child["queries"]), re.I)
        for k in selection
    ):
        raise ValueError("Select the original type of mark")
    def check():
        if stop.is_set():
            raise Stopped("Run cancelled")

    started = time.monotonic()
    run_id = uuid.uuid4().hex[:16]
    history = []
    trace = []

    def event(role, action, detail, **extra):
        check()
        entry = dict(role=role, action=action, detail=detail,
                     seconds=round(time.monotonic() - started, 2), **extra)
        history.append(entry)
        notify(entry)

    event("Analyst", "Replay recorded selection query", "Original SQL with new selected rows")
    raw = query(child["queries"], base["tables"], selection, stop.is_set)
    result = execute(raw, child.get("operators", []), check=check)
    rows = result.tables
    design = child.get("design")
    if design:
        validate_inputs(child, rows, result.lineage)
        event("Planner", "Reuse selected design", design["rationale"], design=design)
    for item in result.trace:
        trace.append(dict(run_id=run_id, node="Operator", **item))
        event("Analyst", item["op"], item["method"], measurement=item)
    ir = None
    if child.get("vis_ir"):
        ir = compile_ir(child, child["candidates"], child.get("card"), rows,
                        child.get("operators", []), base["id"])
    checks = preflight(rows, child["code"], design=design,
                       network=ir["data_abstraction"].get("network") if ir else None)
    trace.append(dict(run_id=run_id, node="Verifier", checks=checks))
    event("Verifier", "Recomputed with selected records", child["title"], checks=checks)
    return dict(
        child,
        id=run_id,
        created=int(time.time()),
        tables=rows,
        vis_ir=ir,
        lineage=result.lineage,
        measurements=result.trace,
        trace=trace,
        checks=checks,
        selection=selection,
        title="Updated selection",
        caption="Recomputed using the linked query. Inspect the new rows before interpreting.",
        scope="Updated selection from " + base["title"],
        example=False,
        question="Update linked view",
        history=history,
        method="Reused the saved computation with the new selection.",
        fingerprint=fingerprint(rows),
        tokens=0,
        calls=0,
        linkedFrom=child["id"],
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def respond(self, content, status=200, mime="application/json; charset=utf-8", download=None):
        data = content if isinstance(content, bytes) else dump(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), usb=()")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="figure.html"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def valid(self):
        return self.headers.get("Host") in [
            "127.0.0.1:" + str(self.server.server_port),
            "localhost:" + str(self.server.server_port),
        ]

    def do_GET(self):
        if not self.valid():
            return self.respond({}, 403)
        u = urlparse(self.path)
        p = u.path
        try:
            if p == "/api/start":
                return self.respond(
                    dict(dataset=context(), runs=summary(), config=configuration()[0], token=TOKEN)
                )
            if p.startswith("/api/version/"):
                return self.respond(read(p.split("/")[-1]))
            if p.startswith("/api/frame/"):
                d = read(p.split("/")[-1])
                token = parse_qs(u.query).get("token", [""])[0][:60]
                return self.respond(
                    (frame(d, token) if token else offline(d)).encode(),
                    mime="text/plain;charset=utf-8" if token else "application/octet-stream",
                    download=not token,
                )
            if p == "/api/papers":
                ids = re.findall("W[0-9]+", parse_qs(u.query).get("ids", [""])[0])[:500]
                with closing(sqlite3.connect(DB)) as c:
                    c.row_factory = sqlite3.Row
                    return self.respond(
                        [
                            dict(r)
                            for r in c.execute(
                                "select * from papers where paper_id in ("
                                + ",".join("?" for _ in ids)
                                + ") order by year desc",
                                ids,
                            )
                        ]
                    )
            root = (ROOT / "dist").resolve()
            f = (root / ("index.html" if p == "/" else p[1:])).resolve()
            if not f.is_relative_to(root) or not f.is_file():
                return self.respond({}, 404)
            self.respond(f.read_bytes(), mime=guess_type(f.name)[0] or "application/octet-stream")
        except (KeyError, ValueError) as e:
            self.respond({"error": str(e)}, 400)

    def do_POST(self):
        if not self.valid() or self.headers.get("X-ScholarLens") != TOKEN:
            return self.respond({}, 403)
        if int(self.headers.get("Content-Length", "0")) > 50000:
            return self.respond({}, 413)
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        key = data["key"]
        if self.path == "/api/stop":
            if key in JOBS:
                JOBS[key].set()
            return self.respond({})
        if self.path != "/api/analyze" or not GATE.acquire(False):
            return self.respond({"error": "Runner busy. Try again shortly."}, 429)
        stop = threading.Event()
        JOBS[key] = stop

        def send(kind, d):
            try:
                self.wfile.write(("data: " + dump({kind: d}) + "\n\n").encode())
                self.wfile.flush()
            except OSError:
                stop.set()

        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            base = read(data["parent"]) if data.get("parent") else None
            sel = data.get("selection", {})
            notify = lambda e: send("step", e)
            if data.get("linked"):
                d = rerun(read(data["linked"]), base, sel, stop, notify)
            else:
                d = Run(data["question"], base, sel, notify, stop).run()
            if not stop.is_set():
                save(d)
                send("result", d["id"])
        except Exception as e:
            send(
                "error",
                (
                    str(e)[:550]
                    if isinstance(e, (ValueError, Stopped, RuntimeError, sqlite3.Error))
                    else type(e).__name__ + " · Review the request and try again."
                ),
            )
        finally:
            JOBS.pop(key, None)
            GATE.release()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    port = parser.parse_args().port
    init()
    print(f"ScholarLens • http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
