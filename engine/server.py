"""Loopback-only HTTP application with streamed job events and immutable revisions."""

from contextlib import closing
from hashlib import sha256
import hmac
import socket
import argparse, json, os, re, sqlite3, threading, time, secrets, uuid
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
from mimetypes import guess_type
from .data import ROOT, STATE, DB, prepare, context, query, checked_rows
from .agents import Run, dump, configuration, preflight, fingerprint, Stopped
from .frame import frame, offline
from .sandbox import execute
from .enrichment import enrich
from .artifacts import persist
from .design import validate_inputs
from .gates import evaluate
from .vis.ir import compile_ir
from .data import META
from .files.reader import MAX_BYTES, FileError, require
from .files.run import study as file_study
from .files.store import FileStore, describe_plan, file_id
from .files.planner import plan as file_plan

STORE = STATE / ("history-" + META["sha256"][:14] + ".sqlite")
TOKEN = secrets.token_hex(24)
JOBS = {}
GATE = threading.BoundedSemaphore(2)
READERS = threading.BoundedSemaphore(2)
FILES = FileStore()
SESSION_SECRET = secrets.token_bytes(32)


def recorded_session(folder, snapshot):
    """Load a reviewed session as a unit. Never use a recording as a provider fallback."""
    path = folder / "manifest.json"
    if not path.exists():  # Compact distributions may ship only the original gallery.
        return []
    manifest = json.loads(path.read_bytes())
    if manifest["edition"] != folder.name or manifest["mode"] != "recorded live":
        raise ValueError("Unexpected edition")
    output = []
    previous = None
    for turn, item in enumerate(manifest["turns"], 1):
        name = f"q{turn}.json"
        raw = (folder / name).read_bytes()
        if (item["turn"] != turn or manifest["evidence"][name] != manifest["files"][name]
                or sha256(raw).hexdigest() != manifest["files"][name]):
            raise ValueError("Recording integrity check failed")
        study = json.loads(raw)
        if (study.get("mock") or study["id"] != item["id"] or study["snapshot"] != snapshot
                or study["parent"] != previous or study["fingerprint"] != fingerprint(study["tables"])
                or study["gate"]["status"] not in {"pass", "soft_optimize"}):
            raise ValueError("Unverified recording")
        previous = study["id"]
        output.append(dict(study, example=True, edition=folder.name))
    return output


def init():
    prepare()
    with closing(sqlite3.connect(STORE)) as c, c:
        c.execute("create table if not exists runs(id text primary key, doc text not null)")
        try:
            latest = recorded_session(ROOT / "runs" / "v5-20261219", context()["sha256"])
        except (ValueError, TypeError, KeyError, OSError):
            # A broken optional archive should not block new questions or personal history.
            import warnings
            warnings.warn("Skipped invalid recorded session. Verify with python -m scripts.release_contract")
            latest = []
        for study in latest:
            c.execute("insert or ignore into runs values (?,?)", (study["id"], dump(study)))
        for path in sorted((ROOT / "evidence" / "gallery").glob("*.json")):
            d = json.loads(path.read_text("utf8"))
            if d.get("snapshot") == context()["sha256"]:
                c.execute(
                    "insert or ignore into runs values (?,?)",
                    (d["id"], dump(dict(d, example=True))),
                )


def save(d):
    if "file" in d or file_id(d["id"]):
        raise ValueError("File studies must stay in the temporary workspace.")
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
                      json_extract(doc,'$.mock'), json_extract(doc,'$.edition')
               FROM runs ORDER BY 4 DESC"""
        ).fetchall()
    return [
        dict(id=i, title=t, parent=p, created=x, example=bool(e), fingerprint=f, archived=bool(a),
             mock=bool(m), edition=edition)
        for i, t, p, x, e, f, a, m, edition in rows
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
    rows, derived = enrich(result.tables, child.get("enrichments"), stop.is_set)
    if derived:
        trace.append(dict(run_id=run_id, node="Enrichment", columns=derived))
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
    # A linked rerun has new row counts. Rebase a declared 1:1 relation,
    # never copy old measurements or infer a promise from the new rendering.
    proof = {}
    original = child.get("contract")
    checks = preflight(rows, child["code"], design=design, observe=bool(original),
                       network=ir["data_abstraction"].get("network") if ir else None)
    if original:
        targets = []
        for target in original["targets"]:
            name = target["table"]
            if target["count"] != len(child["tables"][name]) and len(rows[name]) != len(child["tables"][name]):
                raise ValueError("The mark multiplicity changed. Request a new analysis.")
            count = len(rows[name]) if target["count"] == len(child["tables"][name]) else target["count"]
            targets.append(dict(target, count=count))
        intent = dict(original, targets=targets, derived_from=child["id"])
        gate = evaluate(intent, rows, checks)
        if gate["failures"]:
            raise ValueError("Linked check failed: " + gate["failures"][0]["detail"])
        proof = dict(contract=intent, gate=gate, repairs=0)
    trace.append(dict(run_id=run_id, node="Verifier", checks=checks, **proof))
    event("Verifier", "Recomputed with selected records", child["title"], checks=checks)
    return dict(
        {**child, **proof},
        id=run_id,
        created=int(time.time()),
        tables=rows,
        artifacts=persist(rows),
        elapsed_ms={"linked": round((time.monotonic() - started) * 1000, 2)},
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

    def session(self, create=False):
        """Different browser profiles on the same computer get different temporary workspaces."""
        name = "sl_files_" + str(self.server.server_port)
        cookie = self.headers.get("Cookie", "")
        match = re.search(r"(?:^|;\s*)" + name + r"=([0-9a-f]{32})\.([0-9a-f]{64})(?:;|$)", cookie)
        def sign(value):
            return hmac.digest(SESSION_SECRET, value.encode(), "sha256").hex()
        if match and hmac.compare_digest(sign(match[1]), match[2]):
            return match[1]
        if create:
            value = secrets.token_hex(16)
            self.new_cookie = f"{name}={value}.{sign(value)}; Path=/api/; HttpOnly; SameSite=Strict"
            return value
        return None

    def lookup(self, key):
        if file_id(key):
            return FILES.version(self.session(), key)
        return read(key)

    def respond(self, content, status=200, mime="application/json; charset=utf-8", download=None):
        data = content if isinstance(content, bytes) else dump(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        if getattr(self, "new_cookie", None):
            self.send_header("Set-Cookie", self.new_cookie)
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
                files, runs = FILES.start(self.session(create=True))
                runs = sorted(runs + summary(), key=lambda r: r["created"], reverse=True)
                return self.respond(dict(dataset=context(), runs=runs, files=files,
                                         config=configuration()[0], token=TOKEN))
            if p.startswith("/api/version/"):
                return self.respond(self.lookup(p.split("/")[-1]))
            if p.startswith("/api/frame/"):
                d = self.lookup(p.split("/")[-1])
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

    def reject_post(self, status, message=None):
        # Some Windows clients write the headers and body separately. Closing
        # with the second write still pending can turn the HTTP error into a
        # connection reset. Finish the response before a short, bounded drain.
        self.respond({"error": message} if message else {}, status)
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") or len(lengths) != 1
                or not re.fullmatch(r"[0-9]{1,5}", lengths[0]) or not 0 < int(lengths[0]) <= 65536):
            return
        try:
            self.connection.shutdown(socket.SHUT_WR)
            self.connection.settimeout(.2)
            self.rfile.read1(int(lengths[0]))
        except OSError:
            pass

    def receive_file(self, size):
        owner = self.session()
        if not owner:
            return self.reject_post(400, "Refresh to start a file session.")
        if self.headers.get_content_type() != "application/octet-stream":
            return self.reject_post(400, "Upload a file as binary data.")
        if not READERS.acquire(False):
            return self.reject_post(429, "Two readers are busy. Please retry shortly.")
        try:
            name = unquote(self.headers.get("X-File-Name", ""), errors="strict")
            sheet = self.headers.get("X-File-Sheet")
            body = self.rfile.read(size)
            require(len(body) == size, "File transfer was interrupted.")
            info = FILES.ingest(owner, name, body, int(sheet) if sheet is not None else None)
            return self.respond(info)
        finally:
            READERS.release()

    def file_action(self, data):
        owner = self.session()
        key = data.get("uploadId")
        if self.path == "/api/files/remove":
            return self.respond(FILES.remove(owner, key))
        if self.path == "/api/files/rows":
            return self.respond(FILES.inspect(owner, data))
        if self.path == "/api/files/profile":
            entry = FILES.get(owner, key)
            intent = file_plan(entry.source, data.get("question", ""), {"types": data.get("types")})
            return self.respond(describe_plan(entry, intent))
        return self.respond({}, 404)

    def do_POST(self):
        if not self.valid() or self.headers.get("X-ScholarLens") != TOKEN:
            return self.reject_post(403)
        upload = self.path == "/api/files"
        try:
            if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length") or []) != 1:
                return self.respond({"error": "A single content length is required."}, 400)
            size = int(self.headers["Content-Length"])
            if size < 0 or size > (MAX_BYTES if upload else 50000):
                return self.respond({"error": "File limit is 8 MiB." if upload else "Request is too large."}, 413)
            self.connection.settimeout(25)
            if upload:
                return self.receive_file(size)
            data = json.loads(self.rfile.read(size))
            require(isinstance(data, dict), "Invalid request body.")
            if self.path.startswith("/api/files/"):
                return self.file_action(data)
            key = data.get("key")
            require(isinstance(key, str) and 0 < len(key) <= 100, "A valid request ID is required.")
        except FileError as exc:
            return self.respond({"error": str(exc)}, 400)
        except (TypeError, ValueError, OSError, RecursionError):
            return self.respond({"error": "Malformed or incomplete request."}, 400)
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
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            base = self.lookup(data["parent"]) if data.get("parent") else None
            sel = data.get("selection", {})
            notify = lambda e: send("step", e)
            is_file = ("uploadId" in data or "scope" in data or "config" in data
                       or bool(base and "file" in base) or file_id(data.get("linked")))
            if is_file:
                require(not data.get("linked") and (not base or "file" in base),
                        "File studies cannot use an article query.")
                owner = self.session()
                entry = FILES.get(owner, data.get("uploadId"))
                d = file_study(entry, data, base, stop, notify)
            elif data.get("linked"):
                d = rerun(read(data["linked"]), base, sel, stop, notify)
            else:
                d = Run(data["question"], base, sel, notify, stop).run()
            if not stop.is_set():
                if is_file:
                    FILES.publish(owner, entry, d)
                else:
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
