"""Predeclared scoring rules and the single-response arm, completely offline."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from engine.agents import Stopped
from engine.data import prepare
from scripts.intent_live import read
from scripts.paired import MODEL, attempt, protocol
from tests.paired_score import references, signal, receipts, VIEWS


def observation(n):
    segment = dict(table="answer", visible=n, covered=n, total=n, accounted=1, excluded=0)
    channel = dict(table="answer", channel="r", field="value", ok=True)
    return dict(visible=n, clipped=0, views=[
        dict(width=w, height=h, visible=n, bindings=[segment.copy()], encodings=[channel.copy()],
             tooltip=True, select=True, keyboard_select=True)
        for w,h in sorted(VIEWS)])


class PairedTests(TestCase):
    @classmethod
    def setUpClass(cls):
        prepare()
        cls.reference = references()

    def test_one_ledger_per_batch_and_dry_run_never_dispatches(self):
        import argparse
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from scripts import paired
        parser = argparse.ArgumentParser()
        paired.add_batch_options(parser)
        batches = [parser.parse_args(flags).batch for flags in ([], ["--repeat"], ["--post-fix"])]
        self.assertEqual(batches, [paired.HOME, paired.REPEAT, paired.POST_FIX])
        self.assertEqual(len(set(batches)), 3)
        self.assertEqual(batches[-1].name, "paired-20261219-r3")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            parser.parse_args(["--repeat", "--post-fix"])
        with patch("sys.argv", ["paired", "--post-fix"]), patch.object(paired, "dispatch") as run, \
                redirect_stdout(StringIO()) as out:
            paired.main()
        run.assert_not_called()
        self.assertIn(batches[-1].name, out.getvalue())
        self.assertEqual(len(out.getvalue().splitlines()), 13)

    def test_six_distinct_pairs_in_alternating_order(self):
        legs = list(protocol())
        self.assertEqual(len(legs), 12)
        for first, second in zip(legs[::2], legs[1::2], strict=True):
            self.assertEqual(first[:3], second[:3])
            self.assertEqual({first[3],second[3]}, {"direct","harness"})
            self.assertEqual(first[3]=="direct", bool(first[0]%2))
            self.assertEqual(first[1]["n"], len(self.reference[first[1]["id"]]))
        self.assertEqual(len({t[2] for t in legs}), 6)
        self.assertEqual(sum(self.reference["careers"].values()), 6493)
        self.assertEqual(sum(self.reference["bibliography"].values()), 2601)

    def test_correctness_not_just_execution(self):
        expected = {"first":2,"second":9}
        sample = dict(tables={"answer":[{"bucket":key,"value":count} for key,count in expected.items()]},
                      gate=dict(status="soft_optimize",failures=[]), checks=observation(2),
                      contract=dict(targets=[dict(table="answer",count=2,channels={"r":"value"})]))
        self.assertTrue(signal(sample, expected)["pass"])
        self.assertFalse(signal({},expected)["pass"])
        for mutation in ("wrong","repeated","click","keyboard","coverage","channel","missing","failure"):
            candidate = deepcopy(sample)
            rows = candidate["tables"]["answer"]
            views = candidate["checks"]["views"]
            if mutation=="wrong":
                rows[0]["value"] = 5
            if mutation=="repeated":
                rows[1] = rows[0]
            if mutation=="click":
                views[1]["select"] = False
            if mutation=="keyboard":
                views[2]["keyboard_select"] = False
            if mutation=="coverage":
                views[0]["bindings"][0]["covered"] -= 1
            if mutation=="channel":
                views[2]["encodings"][0]["ok"] = False
            if mutation=="missing":
                views.pop()
            if mutation=="failure":
                candidate["gate"]["status"] = "must_fix"
            self.assertFalse(signal(candidate,expected)["pass"], mutation)

    def test_transport_error_stops_new_dispatch_without_replacing_a_failure(self):
        from scripts.paired import dispatch
        from scripts.intent_live import write
        home = Path(self.enterContext(TemporaryDirectory()))
        visited = []
        def fixture(base,i,case,question,mode):
            folder = base/case["id"]/mode
            (folder/"receipts").mkdir(parents=True)
            visited.append((i,mode))
            write(folder/"attempt.json",dict(status="failed",question=question,revision="frozen"))
            write(folder/"receipts/01.json",dict(http=500))
        with patch("scripts.paired.attempt",side_effect=fixture), patch("scripts.paired.revision",return_value="frozen"):
            self.assertFalse(dispatch(home,pause_on_error=True))
            self.assertEqual(visited,[(1,"direct")])
            self.assertFalse(dispatch(home,pause_on_error=True))
            self.assertEqual(visited,[(1,"direct"),(1,"harness")])

    def test_direct_arm_one_call_no_feedback_and_no_overwrite(self):
        home = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch('scripts.paired.revision',return_value='0'*40))
        env = dict(OPENAI_API_KEY="fixture-secret-only", SL_CHAT_TRANSPORT="stream",
                   SL_PROVIDER="openai",SL_ENDPOINT="https://gateway.example/v1", SL_MODEL=MODEL)
        sql = ("SELECT year AS bucket, count(*) AS value FROM papers WHERE team_size=1 "
               "GROUP BY year ORDER BY year")
        program = """function render({container,tables,d3,mark}){
          const svg=d3.select(container).append('svg');
          svg.selectAll('circle').data(tables.answer).join('circle')
             .attr('r',d=>d.value).attr('cx',(d,i)=>i*30+12).attr('cy',20)
             .each(function(d,i){mark(this,'answer',i,String(d.value))});
        }"""
        answer = json.dumps(dict(sql=sql,method="Area",tag="circle",channels={"r":"value"}, code=program))
        choice = dict(finish_reason="stop",message=dict(role="assistant",content=answer))
        reply = Mock(status_code=200)
        reply.json.return_value = dict(model=MODEL,choices=[choice],usage={"total_tokens":9})
        args = next(protocol())
        root = home/"solo"/"direct"
        with patch.dict(os.environ,env), patch("engine.agents.Run.send",return_value=reply) as send, \
                patch("engine.agents.preflight",return_value=observation(6)):
            attempt(home,*args)
            with self.assertRaisesRegex(Stopped,"already reserved"):
                attempt(home,*args)
        self.assertEqual(send.call_count,1)
        payload = send.call_args.args[1]
        self.assertNotIn("tools",payload)
        self.assertEqual(len(payload["messages"]),2)
        self.assertNotIn("techniques",payload["messages"][-1]["content"])
        self.assertEqual(json.loads(payload["messages"][-1]["content"])["question"],args[2])
        meta = read(root/"attempt.json")
        self.assertEqual(meta["status"],"returned",meta)
        doc = read(root/"result.json")
        self.assertEqual(len(receipts(root,meta,doc)),1)
        self.assertTrue(signal(doc,self.reference["solo"])["pass"])
        self.assertTrue(all(b"fixture-secret-only" not in p.read_bytes() for p in root.rglob("*.json")))
