"""Exercise the real browser verifier with a synthetic contract, never a live model."""

from engine.agents import preflight
from engine.gates import contract, evaluate
from engine.compute import execute, hierarchy
from tests.test_compute import GRAPH, triangles

result = execute(triangles(), GRAPH)
binding = {"table": "points", "field": "community"}
tree = hierarchy(dict(tables=result.tables, lineage=result.lineage, operators=GRAPH, id="probe"), binding)
design = dict(
    selected="Probe", hierarchy=binding, primitives=["d3.select"],
    marks=[dict(table="points", tag="circle", channels={"fill":"community","r":"betweenness"})],
)
code = """function render({container,tables,d3,mark,hierarchy}){
 const svg=d3.select(container).append('svg').attr('width',320).attr('height',180);
 for(const group of hierarchy.children){
   for(const leaf of group.children){
     const i=leaf.index, value=tables.points[i];
     const c=svg.append('circle').attr('cx',25+i*40).attr('cy',90)
       .attr('r',9+value.betweenness*12).attr('fill','hsl('+group.key*90+',55%,38%)');
     mark(c.node(),'points',i,'Item '+value.id)
   }
 }
}"""
checks = preflight(result.tables, code, design=design, tree=tree)
declared = contract(design, [{"table": "points", "fields": ["id"], "count": 7}])
assert evaluate(declared, result.tables, checks)["status"] != "must_fix"
assert [v["bindings"][0]["visible"] for v in checks["views"]] == [7] * 3
declared["targets"][0]["count"] = 8
assert evaluate(declared, result.tables, checks)["status"] == "must_fix"
assert checks["design"]["leaves"] == 7 and checks["design"]["groups"] == 3
assert checks["design"]["calls"] == ["d3.select"]
try:
    preflight(result.tables, code.replace("9+value.betweenness*12", "9"), design=design, tree=tree)
except RuntimeError as e:
    assert "Design mismatch" in str(e) and "betweenness" in str(e), e
else:
    raise AssertionError("Constant radius should not encode varying values")
print("Real preflight verified calls, grouping, leaf indices, encodings and rejected a false mapping.")

# Use unrelated IDs to check selective color against computed CSS on three screens.
records = {"stations":[{"id":k} for k in ["A", "B", "C", "D"]]}
focus = dict(type="highlight", values=["C"], color="#D67604")
sites = dict(selected="Local revision", primitives=["d3.select"],
             marks=[dict(table="stations", tag="circle", channels={"fill":"id"}, scales={"fill":focus})])
js = """function render({container,tables,d3,mark}){
 const svg=d3.select(container).append('svg').attr('width',320).attr('height',160);
 tables.stations.forEach((d,i)=>{
   const c=svg.append('circle').attr('cx',40+i*55).attr('cy',75).attr('r',12)
      .attr('fill', d.id==='C' ? '#d67604' : '#0a5874');
   mark(c.node(),'stations',i,d.id)
 })
}"""
intent = contract(sites, [{"table":"stations","fields":["id"],"count":4}])
for test, ok in [(js, True), (js.replace("==='C'", "==='A'"), False)]:
    checks = preflight(records, test, design=sites, observe=True)
    assert len(checks["views"]) == 3
    assert all(v["encodings"][0]["ok"] == ok for v in checks["views"])
    assert (evaluate(intent, records, checks)["status"] != "must_fix") == ok
print("Verified the intended highlight and blocked the wrong target at all three sizes.")
