"""Isolated local bundles in production frames, plus a new data-only card."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from engine.agents import Run
from engine.data import STATE, prepare
from engine.frame import frame
from engine.vis.dependencies import available
from engine.vis.retrieval import catalog
from tests.test_workflow import plan, REVIEW
from tests.tool_replies import replies
from tests.worker.fixture import CODE

OUT = STATE / "library-tests"
CASES = {
    "flow": (["d3-sankey"], """function render({container,Sankey}){
 const graph=Sankey.sankey().extent([[0,0],[300,100]])({
   nodes:[{},{},{}],links:[{source:0,target:1,value:1},{source:0,target:2,value:2}]});
 container.textContent=String(graph.nodes.length)+'/'+String(graph.links[1].width>graph.links[0].width);
}"""),
    "layers": (["elkjs"], """function render({container,ELK}){
 return new ELK().layout({id:"root",layoutOptions:{"elk.algorithm":"layered"},
 children:[{id:"a",width:12,height:12},{id:"b",width:12,height:12}],
 edges:[{id:"e",sources:["a"],targets:["b"]}]})
 .then(value=>{container.textContent=String(value.children.length)+'/'+String(value.children[0].x<value.children[1].x)})
}"""),
    "index": (["graphology"], """function render({container,Graphology}){
 const graph=new Graphology({type:"undirected"});
 graph.addNode("a");graph.addNode("b");graph.addEdge("a","b");
 container.textContent=String(graph.order)+'/'+String(graph.hasEdge("b","a"));
}"""),
    "gpu": (["sigma"], """function render({container,Sigma,Graphology}){
 const graph=new Graphology({type:"undirected"});
 graph.addNode("a",{x:0,y:0,size:7});graph.addNode("b",{x:1,y:1,size:7});graph.addEdge("a","b");
 const renderer=new Sigma(graph,container,{renderLabels:false});
 return ()=>renderer.kill();
}"""),
}


def new_card():
    with tempfile.TemporaryDirectory(dir=STATE) as directory:
        card = next(c for c in catalog().values() if c.name == "Point and interval").model_dump()
        card.update(id="new-local-observation", name="New local observation",
                    abstractions=["temporal"], signals=["annual", "observations"],
                    derivations=[], algorithm="Compare annual totals by symbol radii",
                    api=["Use supplied scales and a circle per observation"],
                    pitfalls=["Keep earlier years in the comparison."])
        Path(directory, card["id"] + ".yaml").write_text(json.dumps(card), "utf8")
        idea = plan(card["name"], [dict(table="counts", tag="circle", channels={"r": "n"})], [])
        del idea["design"]["proposal"]
        idea["design"].update(card=card["id"], libraries=["d3"], primitives=["d3.select"])
        sql = dict(queries={"counts": "SELECT year,count(*) n FROM papers GROUP BY year ORDER BY year"},
                   method="Annual paper counts", operators=[])
        with patch("engine.vis.retrieval.DIRECTORY", Path(directory)), patch(
            "engine.agents.configuration", return_value=(dict(provider="mock", model="fixture", live=True),
                                                        "mock", "http://127.0.0.1/")
        ), patch("engine.agents.requests.post", side_effect=replies(
            (idea, sql, CODE.replace("d.n*5", "d.n/40"), REVIEW)
        )) as requests:
            doc = Run("Compare annual observations by year").run()
        assert doc["vis_ir"]["technique"]["id"] == card["id"]
        assert doc["checks"]["visible"] == len(doc["tables"]["counts"]) == 6
        assert requests.call_count == 4
        prompt = json.loads(requests.call_args_list[2].kwargs["json"]["messages"][1]["content"])
        assert prompt["technique"]["api"] == card["api"]
        assert set(prompt["libraries"]) == {"d3"}
        print("Added card selected from temporary YAML, scripted Planner and real six-row preflight passed")


if __name__ == "__main__":
    prepare()
    OUT.mkdir(exist_ok=True)
    new_card()
    installed = available()
    for key, (libs, code) in CASES.items():
        if set(libs) <= installed.keys():
            html = frame(dict(code=code, tables={}, design=dict(libraries=libs)))
            (OUT / (key + ".html")).write_text(html, "utf8")
