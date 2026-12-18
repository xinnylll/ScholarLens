"""Opt-in, metered production runs for a fixed public-data protocol.

One invocation starts at most one attempt. The on-disk reservation precedes
each POST. A timed-out or interrupted request still consumes a slot.
"""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import urlsplit

from engine.agents import PROMPT_VERSION, Run, Stopped
from engine.data import META, ROOT, STATE, prepare
from engine.frame import frame, offline
from engine.serialization import dump

LIMIT, ATTEMPTS = 30, 3
QUESTIONS = json.loads((ROOT / "tests/intent-questions.json").read_text("utf8"))
# The fourth slot is an independent question under the same accounting policy.
QUESTIONS += json.loads((ROOT / "tests/intent-extra.json").read_text("utf8"))
PARENTS = {2: 1, 3: 2}
ROLES = ("Planner", "Analyst", "Visualization", "Reviewer")
SAFE_ID = re.compile(r"^[A-Za-z0-9_./:-]{1,90}$")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(raw):
    return sha256(raw.encode() if isinstance(raw, str) else raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    text = dump(obj)
    if re.search(r"(?i)\bbearer\s+\S+|\bsk-[a-z0-9_-]{16,}|authorization\s*:", text):
        raise Stopped("Sensitive data blocked")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text + "\n", "utf8", newline="\n")
    tmp.replace(path)


def identifier(name):
    return name if isinstance(name, str) and SAFE_ID.fullmatch(name) and "sk-" not in name.lower() else None


def safe_reason(error):
    if isinstance(error, (Stopped, ValueError, TypeError, KeyError, RuntimeError)):
        text = re.sub(r"[\r\n\t]", " ", str(error))[:380]
        if not re.search(r"(?i)authorization|bearer|sk-|api.key|token=|[A-Z]:\\|https?://", text):
            return text
    return type(error).__name__


class Meter:
    """One shared, fail-closed reservation ledger for all turns of one study."""

    def __init__(self, home, *, continuation=False):
        self.home = home
        # Only the current invocation can receive a renewed authorization.
        # All earlier attempts and failed requests remain in the same ledger.
        self.continuation = continuation
        self.started = False
        home.mkdir(parents=True, exist_ok=True)
        self.receipts = home / "receipts"
        self.receipts.mkdir(exist_ok=True)

    def begin(self, turn):
        if turn not in range(1, len(QUESTIONS)+1):
            raise Stopped("Invalid turn")
        if (self.home / f"q{turn}.json").exists():
            raise Stopped("Already accepted")
        if turn in PARENTS and not (self.home / f"q{PARENTS[turn]}.audit.json").is_file():
            raise Stopped("Audit the previous turn first")
        if self.started and self.continuation:
            raise Stopped("A continuation can start only one attempt")
        if not self.continuation and self.count() >= LIMIT:
            raise Stopped("Study budget reached")
        slots = len(list(self.home.glob(f"q{turn}-attempt-*"))) + 1 if self.continuation else ATTEMPTS
        for i in range(1, slots+1):
            folder = self.home / f"q{turn}-attempt-{i}"
            try:
                folder.mkdir()
            except FileExistsError:
                continue
            self.started = True
            return i, folder
        raise Stopped("Turn attempt limit reached")

    def count(self):
        return len(list(self.receipts.glob("*.json")))

    def reserve(self, data):
        slots = self.count() + 1 if self.continuation else LIMIT
        if self.continuation and not self.started:
            raise Stopped("Start a continuation before dispatch")
        for i in range(1, slots + 1):
            path = self.receipts / f"{i:02}.json"
            try:
                with path.open("x", encoding="utf8", newline="\n") as f:
                    f.write(dump(dict(data, ordinal=i, status="reserved", continuation=self.continuation))+"\n")
                return path
            except FileExistsError:
                continue
        raise Stopped("Study budget reached")


def error_kind(response):
    """Map error diagnostics to a small vocabulary without exporting the message."""
    text = response.content[:8192].decode("utf8", "ignore").lower()
    for label, tokens in (
        ("model routing", ("no available channel", "model_not_found", "unsupported model", "无可用渠道")),
        ("limit", ("insufficient_quota", "rate_limit", "quota exceeded", "balance", "额度不足")),
        ("input size", ("context_length", "context window", "too many tokens")),
        ("parameters", ("unsupported_parameter", "response_format", "temperature", "max_tokens")),
        ("timeout", ("timeout", "timed out", "deadline exceeded", "超时")),
        ("upstream", ("upstream", "up_stream", "bad gateway", "上游")),
    ):
        if any(t in text for t in tokens):
            return label
    return "unclassified"


class MeteredRequest(Run):
    """Shared receipt boundary. Each public protocol supplies its own frozen questions."""
    allowed_roles = ROLES
    prompt_version = PROMPT_VERSION

    def __init__(self, meter, turn, attempt, question, parent=None, selection=None):
        super().__init__(question, parent, selection)
        self.meter, self.turn, self.attempt = meter, turn, attempt
        self.outputs = []
        target = urlsplit(self.endpoint)
        if (not self.key or self.config["provider"] != "openai" or not identifier(self.config["model"])
                or target.scheme != "https" or not target.hostname or target.username is not None
                or target.password is not None or target.path.rstrip("/") != "/v1" or target.query
                or target.fragment or not os.getenv("SL_ENDPOINT") or not os.getenv("SL_MODEL")):
            raise Stopped("Set the authorized compatible endpoint and listed model explicitly")

    def send(self, role, payload):
        if role not in self.allowed_roles:
            raise Stopped("Unknown role")
        path = self.meter.reserve(dict(turn=self.turn, attempt=self.attempt, run_id=self.id, role=role,
            transport="stream" if payload.get("stream") else "json",
            requested_model=self.config["model"], sent_at=now(), prompt_version=self.prompt_version,
            prompt_sha256=digest(payload["messages"][0]["content"]),
            body_sha256=digest(dump(payload)), temperature=payload.get("temperature")))
        row = read(path)
        suffix = " · authorized continuation" if self.meter.continuation else f"/{LIMIT}"
        print(f"Q{self.turn} attempt {self.attempt} · request {row['ordinal']}{suffix} · {role}", flush=True)
        begin = time.monotonic()
        try:
            response = super().send(role, payload)
            row.update(status="returned", http=response.status_code)
            if response.status_code != 200:
                try:
                    row["error_class"] = error_kind(response)
                finally:
                    response.close()
            else:
                reply = response.json()
                # Save billing counters and irreversible identifiers only. No raw
                # gateway response, hidden model text, request headers or HTTP logs.
                usage = reply.get("usage") or {}
                row["usage"] = {k: v for k, v in usage.items()
                                if k in ("prompt_tokens", "completion_tokens", "total_tokens")
                                and type(v) is int and v >= 0}
                row["returned_model"] = identifier(reply.get("model"))
                if isinstance(reply.get("id"), str):
                    row["response_id_sha256"] = digest(reply["id"])
                if isinstance(reply.get("choices"), list) and reply["choices"]:
                    choice = reply["choices"][0]
                    row["finish_reason"] = identifier(choice.get("finish_reason"))
                    message = choice.get("message") or {}
                    content = message.get("content")
                    if message.get("tool_calls"):
                        from engine.invocation import sensitive
                        if sensitive(dump(message), self.key):
                            raise Stopped("Sensitive response blocked")
                        row["function"] = payload.get("tool_choice", {}).get("function", {}).get("name")
                        content = message["tool_calls"][0].get("function", {}).get("arguments")
                    if isinstance(content, str):
                        if self.key in content or re.search(r"(?i)\bsk-[a-z0-9_-]{16,}|\bauthorization\s*:", content):
                            raise Stopped("Sensitive response blocked")
                        row["content_sha256"] = digest(content.strip())
                        if row.get("function"):
                            self.outputs.append(dict(ordinal=row["ordinal"], role=role, function=row["function"],
                                                     arguments=content))
            return response
        except Exception as error:
            row.update(status="failed", failure=type(error).__name__)
            raise
        finally:
            row.update(duration_ms=round((time.monotonic()-begin)*1000), cost_usd=None)
            write(path, row)
            print("Response", row.get("http", row["status"]), row.get("returned_model") or "unreported",
                  "tokens", row.get("usage", {}).get("total_tokens", "unreported"),
                  row.get("finish_reason") or row.get("error_class") or "", flush=True)


class MeteredRun(MeteredRequest):
    def __init__(self, meter, turn, attempt, parent, selection):
        if turn not in PARENTS and (parent is not None or selection):
            raise Stopped("Independent question cannot use previous results")
        super().__init__(meter, turn, attempt, QUESTIONS[turn-1], parent, selection)


def revision():
    # The JS launcher removes credential-like variables, including GIT_CONFIG_KEY_n.
    # Do not pass incomplete Git config pairs or provider settings to Git.
    env = {k: v for k, v in os.environ.items() if k.upper() in
           {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR"}}
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, env=env).strip()


def context_for(home, turn):
    if turn not in PARENTS:
        return None, {}
    previous = home / f"q{PARENTS[turn]}.json"
    report = home / f"q{PARENTS[turn]}.audit.json"
    if not previous.is_file() or not report.is_file():
        raise Stopped("Audit the previous turn first")
    proof = read(report)
    if (not proof.get("passed") or proof.get("turn") != PARENTS[turn]
            or digest(previous.read_bytes()) != proof["study_sha256"]):
        raise Stopped("Previous result is missing or changed")
    selection = proof["selection"] if turn == 2 else {}
    if turn == 2:
        if not selection:
            raise Stopped("A browser selection is required")
        ref = home / "inherited.json"
        if ref.is_file():
            origin = read(ref)
            if (origin.get("turn") != 1 or origin.get("study_sha256") != proof["study_sha256"]
                    or origin.get("audit_sha256") != digest(report.read_bytes())
                    or origin.get("selection") != selection):
                raise Stopped("Inherited selection changed")
    return read(previous), selection


def attempt(home, turn, *, continuation=False):
    prepare()
    meter = Meter(home, continuation=continuation)
    parent, selection = context_for(home, turn)
    if not all(os.getenv(k) for k in ("SL_MODEL", "SL_ENDPOINT", "OPENAI_API_KEY")):
        raise Stopped("Missing live credentials or target")
    base_revision = revision()
    number, folder = meter.begin(turn)
    run = MeteredRun(meter, turn, number, parent, selection)
    # Keep credentials only in the configured provider client. No inherited
    # model settings in the verifier, renderer, or later audit subprocesses.
    for k in list(os.environ):
        if re.search(r"key|token|auth|secret|pass(word)?|endpoint|debug|trace|cookie", k, re.I):
            del os.environ[k]
    meta = dict(mode="live", continuation=continuation, started=now(), run_id=run.id, turn=turn, attempt=number,
                model=run.config["model"], snapshot=META["sha256"], prompt_version=PROMPT_VERSION,
                revision=base_revision, parent=parent["id"] if parent else None,
                question_sha256=digest(run.question),
                engine_sha256=digest((ROOT / "engine/agents.py").read_bytes()),
                prompts={p.name: digest(p.read_bytes()) for p in sorted((ROOT / "engine/prompts").glob(f"*.{PROMPT_VERSION}.md"))})
    write(folder / "attempt.json", meta)
    try:
        result = run.run()
        if turn == 3 and (result["queries"] or result["tables"] != parent["tables"]
                          or result["fingerprint"] != parent["fingerprint"]):
            raise Stopped("Unchanged population required for the layout revision")
        write(folder / "result.json", result)
        (folder / "frame.html").write_text(frame(result), "utf8", newline="\n")
        (folder / "interactive.html").write_text(offline(result), "utf8", newline="\n")
        meta.update(status="rendered")
        print("Rendered. Independent audit required before proceeding.", flush=True)
    except Exception as error:
        meta.update(status="failed", reason=safe_reason(error), failure=type(error).__name__)
        print("Attempt stopped:", meta["reason"], flush=True)
        return 1
    finally:
        meta.update(finished=now(), calls=run.calls, tokens=run.tokens,
                    reservations=meter.count(), elapsed_s=round(time.monotonic()-run.start, 3),
                    elapsed_ms=run.timings, repairs=run.repairs.used)
        write(folder / "functions.json", run.outputs)
        write(folder / "trace.json", run.trace)
        write(folder / "events.json", run.events)
        write(folder / "attempt.json", meta)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--turn", type=int, required=True, choices=range(1, len(QUESTIONS)+1))
    parser.add_argument("--execute", action="store_true", required=True)
    parser.add_argument("--authorized-continuation", action="store_true",
                        help="Explicit authorization to run one more bounded attempt beyond the study defaults")
    args = parser.parse_args()
    if not re.fullmatch(r"live-[a-z0-9-]{4,40}", args.study):
        parser.error("Choose a short live- study label")
    try:
        return attempt(STATE / "intent" / args.study, args.turn, continuation=args.authorized_continuation)
    except Exception as error:
        print("Study stopped:", safe_reason(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
