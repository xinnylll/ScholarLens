"""Six public tasks. Without --execute, this module only prints the frozen protocol."""

import argparse
import os
from pathlib import Path
import time

from engine.agents import renderer_policy, Stopped
from engine.data import ROOT, STATE, META, prepare, profile, query, query_policy, NOTES
from engine.design import mark_policy
from engine.gates import Arguments, Name
from engine.invocation import sensitive
from .intent_live import Meter, MeteredRequest, digest, now, read, revision, safe_reason, write

TASKS = ROOT/"tests/paired.json"
DIRECT = ROOT/"tests/direct.v1.md"
EDITION = "paired-20261219"
HOME = STATE/"paired"/EDITION
REPEAT = HOME.with_name(EDITION+"-r2")
POST_FIX = HOME.with_name(EDITION+"-r3")
MODEL = "gpt-6.2-sol"


def protocol():
    definition = read(TASKS)
    for number, case in enumerate(definition["cases"], 1):
        question = case["prompt"] + "\n" + definition["format"].format(n=case["n"])
        modes = ("direct", "harness") if number % 2 else ("harness", "direct")
        for mode in modes:
            yield number, case, question, mode


class ObjectReply(Arguments):
    sql: str
    method: Name
    tag: Name
    channels: dict[Name,Name]
    code: str


def direct_context(question):
    return dict(question=question, catalog=profile(), dictionary=NOTES,
                execution={k:v for k,v in query_policy().items() if k!='stages'},
                marks=mark_policy(), renderer_policy=renderer_policy())


class Direct(MeteredRequest):
    allowed_roles = ("Direct",)
    prompt_version = "direct-v1"

    def send(self, role, payload):
        if self.calls != 1 or "tools" in payload:
            raise Stopped("One direct response only")
        response = super().send(role, payload)
        if response.status_code == 200:
            message = response.json()["choices"][0]["message"]
            if isinstance(message.get("content"), str) and not sensitive(message["content"], self.key):
                self.outputs.append(dict(ordinal=1, role=role, content=message["content"]))
        return response

    def once(self, n):
        prompt = DIRECT.read_text(encoding="utf-8")
        data = self.measured("profile", direct_context, self.question)
        raw = self.measured("direct", self.ask, "Direct", prompt, data, code=True)
        answer = ObjectReply.model_validate_json(raw)
        if answer.tag not in mark_policy()["tags"] or not set(answer.channels) <= set(mark_policy()["channel_keys"]):
            raise ValueError("Unknown element or visual channel")
        queries = {"answer": answer.sql}
        tables = self.measured("prepare", query, queries)
        design = dict(selected=answer.method, primitives=[],
                      marks=[dict(table="answer", tag=answer.tag, channels=answer.channels)])
        # The data specification and row count come verbatim from the question.
        target = dict(code=answer.code, expected=[dict(table="answer", fields=["bucket","value"], count=n)])
        checks, gate, contract = self.measured("verify", self._verify, target, tables, design, None, None, None)
        return dict(question=self.question, tables=tables, queries=queries, design=design, code=answer.code,
                    checks=checks, gate=gate, contract=contract, calls=self.calls, tokens=self.tokens,
                    id=self.id, snapshot=META["sha256"], repairs=0)


def attempt(home: Path, number, case, question, mode):
    folder = home / case["id"] / mode
    if folder.exists():
        raise Stopped("Trial already reserved")
    cls = Direct if mode == "direct" else MeteredRequest
    folder.mkdir(parents=True, exist_ok=False)
    run = cls(Meter(folder), number, 1, question)
    info = dict(started=now(), case=case["id"], number=number, mode=mode, question=question,
                model=run.config["model"], run_id=run.id, revision=revision(), snapshot=META["sha256"],
                tasks_sha256=digest(TASKS.read_bytes()), direct_sha256=digest(DIRECT.read_bytes()))
    write(folder/"attempt.json", info)
    try:
        doc = run.once(case["n"]) if mode == "direct" else run.run()
        write(folder/"result.json", doc)
        info["status"] = "returned"
    except Exception as error:
        info.update(status="failed", failure=type(error).__name__, reason=safe_reason(error))
    finally:
        info.update(finished=now(), calls=run.calls, tokens=run.tokens, elapsed_ms=run.timings,
                    wall_s=round(time.monotonic()-run.start,3))
        write(folder/"responses.json", run.outputs)
        write(folder/"trace.json", run.trace)
        write(folder/"attempt.json", info)
    print(case["id"], mode, info["status"], info["calls"], "requests", flush=True)


def dispatch(home, *, pause_on_error):
    for i, case, question, mode in protocol():
        folder = home/case["id"]/mode
        file = folder/"attempt.json"
        if file.exists():
            previous = read(file)
            if (previous.get("status") not in ("failed","returned") or previous["question"] != question
                    or previous["revision"] != revision()):
                raise Stopped("Frozen or incomplete trial. Preserve the ledger for review.")
            continue
        attempt(home, i, case, question, mode)
        if pause_on_error:
            calls = [read(p) for p in (folder/"receipts").glob("*.json")]
            if not calls or any(r.get("http")!=200 for r in calls):
                print("Provider interruption. Paused before next task. This trial stays recorded.")
                return False
    return True


def add_batch_options(parser):
    """Keep collection and offline auditing on the same immutable batch identities."""
    group = parser.add_mutually_exclusive_group()
    parser.set_defaults(batch=HOME)
    group.add_argument("--repeat", dest="batch", action="store_const", const=REPEAT,
                       help="Second batch after the upstream incident")
    group.add_argument("--post-fix", dest="batch", action="store_const", const=POST_FIX,
                       help="Third batch after role handoff repairs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="One charged run per new trial")
    add_batch_options(parser)
    args = parser.parse_args()
    if not args.execute:
        print("Preview only", args.batch.name)
        for i, case, question, mode in protocol():
            print(i, mode, case["id"], question.splitlines()[0])
        return
    if (os.getenv("SL_MODEL") != MODEL or os.getenv("SL_PROVIDER") != "openai"
            or os.getenv("SL_CHAT_TRANSPORT") != "stream" or os.getenv("SL_TOOL_MODE","functions") != "functions"
            or not os.getenv("OPENAI_API_KEY") or os.getenv("SL_ENDPOINT","").rstrip("/") != "https://www.168hours.top:20004/v1"):
        parser.error("Requires the explicitly authorized model and streaming endpoint")
    prepare()
    if not dispatch(args.batch, pause_on_error=args.batch != HOME):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
