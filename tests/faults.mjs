// Paired browser fixtures. The detector sees DOM geometry, rows and contracts,
// never the scenario name or the planted condition. One target per pair.
const colors=['#114982','#a4661e','#397343']
function attrs(table,i,keyboard=true) {
  return 'data-mark="'+table+':'+i+'" tabindex="'+(keyboard?'0':'-1')+'" aria-label="item '+i+'"'
}
function series(change) {
  const count=change==='palette_size'?13:3
  const rows=Array.from({length:count},(_,i)=>({value:i+1,key:String(i)}))
  const contract={table:'entries',tag:'circle',channels:{y:'value'}}
  const axis={discrete:true}
  if(['collapsed','palette','palette_size'].includes(change))contract.channels.fill='key'
  if(change==='palette') contract.scales={fill:{palette:{
    '0':'rgb(17, 73, 130)','1':'rgb(164, 102, 30)','2':'rgb(57, 115, 67)'}}}
  if(change==='magnitude') contract.scales={y:{type:'linear',domain:[1,3],range:[155,125],tolerance:0.01}}
  if(change==='radius')contract.channels.r='value'
  const fragment=bad=>{
    const fault=bad?change:''
    let svg='<svg width="360" height="250">'
    for(let i=0;i<rows.length;i++){
      if(fault==='missing'&&i===2)continue
      const x=50+(count>3?22:110)*i,y=count>3?180-5*i:155-15*i
      if(change==='interval'&&!bad)
        svg+='<line data-interval="entries:'+i+'" x1="'+x+'" x2="'+x+'" y1="'+(y-7)+'" y2="'+(y+7)+'" stroke="#123456"/>'
      const fill=fault==='palette_size'?'rgb('+(i*16)+',52,187)':change==='palette_size'?colors[i%3]:colors[fault==='collapsed'?0:
        fault==='palette'?2-i:i]
      const index=fault==='reverse'?2-i:i
      svg+='<circle '+attrs('entries',index,fault!=='keyboard')+' cx="'+x+'" cy="'+
        (fault==='magnitude'?y-7:y)+'" r="'+(fault==='radius'?8-i:4+i)+'" fill="'+fill+'"/>'
    }
    if(change==='smooth')svg+='<path fill="none" stroke="#446777" d="'+
      (bad?'M50 155 Q135 60 270 125':'M50 155 L160 140 L270 125')+'"/>'
    if(change==='truncation'||change==='zero'){
      svg+='<g data-axis="y">'+[0,1,2].map(i=>'<text class="tick" x="10" y="'+(160-i*40)+'">'+
        (i*5+(bad?20:0))+'</text>').join('')+'</g>'
    }
    const labelX=fault==='labels'?55:fault==='outside'?349:158
    svg+='<text x="45" y="35" fill="'+(fault==='contrast'?'#f1f1f1':'#123456')+'">Year</text>'
    svg+='<text x="'+labelX+'" y="35">Total</text></svg>'
    const spec={...axis}
    if(change==='zero')spec.magnitude=true
    if(change==='interval'){spec.compare=true;if(!bad)spec.interval=['low','high']}
    const entries=rows.map((row,i)=>({...row,key:change==='palette_size'&&!bad?String(i%3):row.key,
      low:row.value-0.5, high:row.value+0.5}))
    return {svg,input:{design:{marks:[contract],axis:spec},tables:{entries}}}
  }
  return fragment
}

function links(change) {
  return bad=>{
    const fault=bad?change:''
    const nodes=[[30,45],[30,105],[30,165],[300,45],[300,105],[300,165],[170,205]]
    if(fault==='overlap')nodes[6]=[32,48]
    if(fault==='occlusion')nodes[6]=[145,105]
    const edges=[0,1,2].map(i=>({a:i,b:fault==='cross'?5-i:i+3}))
    let svg='<svg width="360" height="250">'
    for(const [i,{a,b}] of edges.entries()){
      if(fault==='edge_missing'&&i===0) continue
      const via=fault==='shared'?'L70,100 L255,100 ':''
      svg+='<path '+attrs('paths',i)+' fill="none" stroke="#194d76" stroke-width="1.5" d="M'+
        nodes[a].join(',')+' '+via+'L'+nodes[b].join(',')+'"/>'
    }
    nodes.forEach(([x,y],i)=>{svg+='<circle '+attrs('points',i)+' cx="'+x+'" cy="'+y+'" r="6"/>'})
    svg+='<text x="112" y="'+(fault==='link_label'?108:22)+'">Group</text></svg>'
    const network={edges:'paths',table:'points',source:'a',target:'b',key:'id'}
    return {svg,input:{network,tables:{points:nodes.map((_,id)=>({id})),paths:edges},
      design:{marks:[{table:'points',tag:'circle'},{table:'paths',tag:'path'}]}}}
  }
}

export const cases = [
  ['missing','coverage'], ['reverse','encoding'], ['magnitude','encoding'],
  ['radius','encoding'], ['collapsed','encoding'], ['palette','encoding'],
  ['palette_size','category_overload'], ['truncation','truncated_axis'], ['zero','zero_baseline'],
  ['smooth','discrete_smoothing'], ['interval','missing_interval'], ['labels','label_overlap'],
  ['outside','overflow'], ['contrast','contrast'], ['keyboard','keyboard'],
].map(([id,expected])=>({id,expected,render:series(id)})).concat([
  ['overlap','node_overlap'], ['occlusion','node_edge_occlusion'], ['cross','edge_crossings'],
  ['shared','ambiguity'], ['link_label','label_edge_occlusion'],
].map(([id,expected])=>({id,expected,render:links(id)})))
