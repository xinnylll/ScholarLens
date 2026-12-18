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

import { channels as readChannels } from '../engine/verify/metrics/channels.mjs'

// Repeated background colors are valid only when the Planner declared a focus.
const focus = {type:'highlight', values:['east','west'], color:'#EA7800'}
const values = ['west','north','east','south','west']
const paints = ['rgb(234, 120, 0)','rgb(1, 20, 40)']
for(const channel of ['fill','stroke']) {
  const tables = {sites:values.map(area=>({area}))}
  const actual = [0,1,0,1,0].map((p,index)=>({index,table:'sites',tag:'rect',visible:true,values:{[channel]:paints[p]}}))
  const probe = (scale, marks, ok)=>{
    const design = {primitives:[],marks:[{tag:'rect',table:'sites',channels:{[channel]:'area'},scales:{[channel]:scale}}]}
    const metrics=readChannels(design,tables,marks)
    assert.equal(metrics.encodings[0].ok,ok,JSON.stringify(scale))
    const check=()=>verifyDesign({design,tables},{calls:[]},marks)
    if(ok) {
      assert.equal(check().coverage[0].channels[0].test,'highlight')
      assert.equal(metrics.encodings[0].matched,3)
    } else assert.throws(check,/Design mismatch/)
  }
  probe(focus,actual,true)
  probe({...focus,color:paints[0]},actual,true)
  probe(undefined,actual,false)
  probe({...focus,values:['absent','west','east']},actual,false)
  probe({...focus,color:'#123456'},actual,false)
  for(const at of [0,1,2,3,4]){
    const altered=structuredClone(actual)
    altered[at].values[channel]=paints[1-at%2]
    probe(focus,altered,false)
  }
  probe(focus,actual.map(m=>({...m,values:{[channel]:paints[0]}})),false)
}

execFileSync('python',['-X','utf8','-m','tests.design_probe'],{stdio:'inherit'})
