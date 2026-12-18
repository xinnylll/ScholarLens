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
