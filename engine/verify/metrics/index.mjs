import { channels } from './channels.mjs'
import { analyzeLayout } from './layout.mjs'
import { networkMetrics } from './network.mjs'

export const VIEWPORTS=[{width:900,height:560},{width:390,height:844},{width:1440,height:900}]
export function metrics(scene,observed,{design,tables,network,baseline}) {
  const readback=channels(design,tables,observed)
  const layout=analyzeLayout(scene,design,observed,tables)
  const issues=new Set([...readback.issues,...layout.issues])
  const ref=baseline?.views?.find(v=>v.width===scene.width&&v.height===scene.height)
  const graph=networkMetrics(scene,tables,network,ref?{...ref,id:baseline.id}:null)
  if(graph?.node_overlap)issues.add('node_overlap')
  if(graph?.node_edge_occlusion)issues.add('node_edge_occlusion')
  if(graph?.label_edge_occlusion)issues.add('label_edge_occlusion')
  if(graph?.possible_crossings>=3&&graph.crossing_rate>0.35)issues.add('edge_crossings')
  if(graph?.ambiguity>0.35)issues.add('ambiguity')
  if(graph?.edge_coverage!=null && graph.edge_coverage<1)issues.add('edge_coverage')
  const {bindings,encodings}=readback
  delete layout.issues
  return {
    width:scene.width,height:scene.height,marks:scene.marks,visible:scene.visible,
    bindings,encodings,layout,network:graph,issues:[...issues].sort(),
  }
}
