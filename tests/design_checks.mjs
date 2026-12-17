import { execFileSync } from 'node:child_process'
import assert from 'node:assert/strict'
import { verifyDesign } from '../scripts/verify-design.mjs'

const design = {
  selected:'Selection', primitives:['d3.select'],
  marks:[{table:'items', tag:'circle', channels:{fill:'group', r:'size'}}],
  hierarchy:{table:'items', field:'group'},
}
const input = {
  design, tables:{items:[{group:1, size:1},{group:2, size:3}]},
  hierarchy:{...design.hierarchy,children:[{},{}]},
}
const audit = {calls:['d3.select'],groups:2,leaves:2}
const marks = [1,2].map((i)=>({
  index:i-1,table:'items',tag:'circle',visible:true,values:{r:2*i,fill:['blue','red'][i-1]},
}))
assert.equal(verifyDesign(input,audit,marks).coverage[0].rows,2)
for (const delta of [{calls:[]},{groups:0},{leaves:0}])
  assert.throws(()=>verifyDesign(input,{...audit,...delta},marks), /Design mismatch/)
for (const delta of [{visible:false},{index:1},{tag:'rect'},{values:{r:7,fill:'blue'}},{values:{r:2,fill:'red'}}])
  assert.throws(()=>verifyDesign(input,audit,[{...marks[0],...delta},marks[1]]), /Design mismatch/)
execFileSync('python',['-X','utf8','-m','tests.design_probe'],{stdio:'inherit'})
