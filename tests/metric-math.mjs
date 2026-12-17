import assert from 'node:assert/strict'
import { channels } from '../engine/verify/metrics/channels.mjs'
import { networkMetrics } from '../engine/verify/metrics/network.mjs'

const design={marks:[{table:'r',excluded:[{index:1,kind:'aggregate',reason:'One summary row'}]}]}
const report=channels(design,{r:[{},{}]},[{table:'r',index:0,visible:true,values:{}}])
assert.equal(report.bindings[0].coverage,0.5)
assert.equal(report.bindings[0].accounted,1)
assert.equal(report.issues.length,0)
const spec={table:'n',key:'id',edges:'e',source:'u',target:'v'}
const n=[0,1,2,3].map(id=>({id})),e=[{u:0,v:1},{u:2,v:3}]
const line=(i,ys)=>({index:i,stroke:1.5,points:Array.from({length:41},(_,x)=>[x+10,ys(x)])})
const scene={width:100,height:100,labels:[],nodes:[],spacing:1,paths:[line(0,x=>10+x),line(1,x=>50-x)]}
const ref=networkMetrics(scene,{n,e},spec)
assert.equal(ref.edge_crossings,1)
assert(Math.abs(ref.detour-1)<1e-6)
assert.equal(ref.ambiguity,0)
assert.equal(ref.ink_ratio,null)
assert.equal(networkMetrics(scene,{n,e:[e[0],{u:0,v:3}]},spec).edge_crossings,0)
const baseline={id:'A',width:100,height:100,network:ref}
const same=networkMetrics(scene,{n,e},spec,baseline)
assert.equal(same.ink_ratio,1)
assert.equal(same.weighted_ink_ratio,1)
assert.equal(networkMetrics(scene,{n,e},spec,{...baseline,width:200}).ink_ratio,null)
const twin={...scene,paths:[line(0,()=>16),line(1,()=>16)]}
const overlap=networkMetrics(twin,{n,e},spec,baseline)
assert.equal(overlap.ambiguity,1)
assert.equal(overlap.edge_crossings,0)
assert(overlap.ink_ratio<1)
assert.equal(networkMetrics(twin,{n,e:[e[0],{u:1,v:3}]},spec).ambiguity,0)
console.log('Geometry math: shared endpoints, identical paths, crossing, width, baseline and exclusions passed')
