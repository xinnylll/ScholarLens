"""One question and one scripted four-role response, zero network calls."""

import json
import sqlite3
from contextlib import closing
from unittest.mock import patch

from engine.agents import Run
from engine.data import STATE
from engine.frame import vendor
from tests.test_workflow import REVIEW, plan
from tests.tool_replies import replies
from pathlib import Path

OUT = STATE / "parity"
QUESTION = "How many articles were published each year?"
ROWS = [(2021,), (2020,), (2020,), (2021,), (2021,), (2022,)]
PLAN = plan("Annual counts", [dict(table="counts", tag="circle", channels={"r": "n"})], [])
QUERY = dict(queries={"counts": "SELECT year, count(*) n FROM papers GROUP BY year ORDER BY year"},
             method="One synthetic row per article.", operators=[])
CODE = """// One circle per year, radius reflects the count
function render({container,tables,d3,mark,width,height}) {
 const svg=d3.select(container).append('svg').attr('width',width).attr('height',height);
 tables.counts.forEach((d,i)=>{
   const circle=svg.append('circle').attr('r',d.n*5).attr('cy',height/2)
    .attr('cx',width*(i+1)/(tables.counts.length+1)).attr('fill','#08776b');
   mark(circle.node(),'counts',i,d.year+' · '+d.n);
 });
}"""
RESPONSES = dict(planner=PLAN, analyst=QUERY, visual=CODE, review=REVIEW)


def run():
    OUT.mkdir(exist_ok=True, parents=True)
    db = OUT / "workspace.db"
    with closing(sqlite3.connect(db)) as c:
        c.execute("DROP TABLE IF EXISTS papers")
        c.execute("CREATE TABLE papers(year INTEGER NOT NULL)")
        c.executemany("INSERT INTO papers VALUES(?)", ROWS)
        c.commit()
    template = Path(__file__).with_name("template.txt").read_text("utf8")
    for name in ("d3", "plot"):
        template = template.replace("SL_LIB_" + name.upper(), vendor(name))
    (OUT / "template.txt").write_text(template, encoding="utf8")
    fixture = dict(papers=dict(count=len(ROWS), sample=dict(year=ROWS[0][0])))
    with patch("engine.data.DB", db), patch("engine.agents.profile", return_value=fixture), patch(
        "engine.agents.configuration", return_value=(dict(provider="mock", model="unit", live=True),
                                                   "mock", "http://127.0.0.1/")
    ), patch("engine.agents.requests.post", side_effect=replies(RESPONSES.values())):
        doc = Run(QUESTION).run()
    compare = {k: doc[k] for k in ("question", "queries", "tables", "calls")}
    compare["checks"] = {k: doc["checks"][k] for k in ("visible", "marks", "invalid", "byTable")}
    (OUT / "case.json").write_text(json.dumps(dict(local=compare, responses=RESPONSES)), encoding="utf8")


if __name__ == "__main__":
    run()
