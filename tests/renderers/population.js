// Scripted benchmark response. Exact indexed rows with a group overview and a WebGL detail layer.
function render({container,tables,width,height,relation,d3,Graphology,Sigma,mark,surface,pick,nextFrame}){
 const data=tables[relation.table], links=tables[relation.edges], directed=relation.directed;
 const root=d3.select(container), wide=width>=890, header=root.append('div')
  .style('height','46px').style('display','flex').style('align-items','center')
  .style('gap',wide?'16px':'8px').style('padding','0 12px').style('font-size',wide?'14px':'12px')
  .style('border-bottom','1px solid #d9e6eb').style('color','#18394c');
 const toggle=header.append('button').text('Group totals').attr('type','button')
  .style('padding','5px 10px').style('border','1px solid #acc7c8').style('background','#f3faf9')
  .style('border-radius','6px').style('color','#16434c').style('cursor','pointer');
 header.append('span').text(data.length.toLocaleString()+' '+(directed?'papers':'authors')+
  ' · '+links.length.toLocaleString()+' '+(directed?'references':'pairs'));
 const status=header.append('span').style('color','#146a65').style('margin-left','auto')
  .style('display',width<475?'none':'block').text('Positioning…');
 const host=root.append('div').style('position','absolute').style('inset',wide?'46px 242px 0 0':'46px 0 0 0').node();
 const legend=root.append('aside').style('display',wide?'block':'none').style('position','absolute')
  .style('inset','46px 0 0 auto').style('width','242px').style('padding','22px 16px')
  .style('border-left','1px solid #d9e6eb').style('background','#f8fbfc').style('overflow-y','auto');
 const overview=root.append('div').style('display','none').style('position','absolute')
  .style('inset','46px 0 0 0').style('overflow','auto').style('background','white')
  .style('grid-template-columns','repeat(auto-fill,minmax(155px,1fr))')
  .style('gap','10px').style('align-content','start').style('padding','12px');
 const members=data.map((row,i)=>({i,row,id:row[relation.key],group:row.community??row.year}));
 const index=new Map(members.map(v=>[v.id,v]));
 const groupList=Array.from(d3.group(members,d=>d.group),([key,items])=>({key,items,within:0,boundary:0}))
  .sort((a,b)=>b.items.length-a.items.length || a.key-b.key);
 const groups=new Map(groupList.map(d=>[d.key,d]));
 const rootGroup=d3.hierarchy({children:groupList},d=>d.children??d.items)
  .sum(d=>d.row?1:0).sort((a,b)=>b.value-a.value);
 d3.pack().size([1000,1000]).padding(2)(rootGroup);
 const palette=['#006f76','#2665a5','#497864','#ae6035','#77537e','#147f9a'];
 const graph=new Graphology({type:directed?'directed':'undirected'});
 rootGroup.children.forEach((tile,j)=>{
   const choice=j%palette.length;tile.data.color=palette[choice];
   tile.children.forEach(leaf=>{
     const d=leaf.data;
     d.x=leaf.x/1000;d.y=1-leaf.y/1000;
     d.size=Math.min(4.5,1.55+Math.sqrt(d.row.works??d.row.internal_refs??0)*0.32);
     d.color=tile.data.color;
     graph.addNode(d.id,{x:d.x,y:d.y,size:d.size,color:d.color,label:d.row.name});
   });
 });
 const arcs=links.map((row,i)=>{
   const a=index.get(row[relation.source]),b=index.get(row[relation.target]);
   if(a.group===b.group)groups.get(a.group).within++;
   else {groups.get(a.group).boundary++;groups.get(b.group).boundary++}
   const w=relation.weight?row[relation.weight]:1, size=Math.min(2.8,0.55*Math.sqrt(w));
   return {a,b,size,w,i};
 });
 let focus=null,nearby=new Set();
 const renderer=new Sigma(graph,host,{stagePadding:15,renderLabels:true,renderEdgeLabels:false,
  nodeReducer:(key,d)=>!focus||key===focus||nearby.has(key)?d:{...d,color:'#d3e0e5',label:''},
  edgeReducer:(key,d)=>!focus?d:graph.hasExtremity(key,focus)?
   {...d,color:'#007e77',size:Math.max(1.5,d.size)}:{...d,hidden:true},
  labelRenderedSizeThreshold:6,labelSize:12,labelDensity:0.18,defaultEdgeType:directed?'arrow':'line',
  enableCameraRotation:false,hideEdgesOnMove:false,minCameraRatio:0.04,maxCameraRatio:1.35});
 const layer=surface(host);
 legend.append('div').style('font-size','11px').style('letter-spacing','1.3px')
  .style('color','#017468').style('font-weight','700').text(directed?'CITATION NETWORK':'COAUTHOR NETWORK');
 legend.append('h3').style('margin','8px 0').style('font-size','20px').text(directed?'Publication year':'Louvain groups');
 legend.append('p').style('font-size','13px').style('line-height','1.5').style('color','#415c70')
   .text(directed?'Arrows point to cited papers. Larger dots have more outgoing references inside the snapshot.':
   'Larger dots have more papers. Thicker links mean more shared works. Colors repeat across groups.');
 legend.append('div').style('margin','20px 0 8px').style('font-weight','600').style('font-size','12px')
  .text(directed?'Papers by year':'Six largest groups by author count');
 const list=legend.append('div').selectAll('button').data(groupList.slice(0,6)).join('button')
  .style('display','flex').style('align-items','center').style('width','100%')
  .style('padding','10px 3px').style('background','none').style('border','0')
  .style('border-bottom','1px solid #d9e6eb').style('font-size','13px').style('color','#193951')
  .style('cursor','pointer').on('click',(e,d)=>pick(relation.table,d.items.map(item=>item.i)));
 list.append('span').style('background',d=>d.color).style('width','10px').style('height','10px')
  .style('border-radius','50%').style('margin-right','8px');
 list.append('span').text(d=>(directed?'':'Group ')+d.key);
 list.append('b').style('margin-left','auto').text(d=>d.items.length);
 legend.append('p').style('font-size','13px').style('line-height','1.6').style('color','#415c70')
  .text('Hover to focus links. Zoom to reveal labels. Click a group to select all its members.');
 renderer.on('enterNode',e=>{focus=e.node;nearby=new Set(graph.neighbors(focus));renderer.refresh()});
 renderer.on('leaveNode',()=>{focus=null;nearby.clear();renderer.refresh()});
 const summary=overview.selectAll('button').data(groupList).join('button')
  .style('background','#f0f7f7').style('padding','12px').style('border','1px solid #cbdfe0')
  .style('border-radius','7px').style('text-align','left').style('color','#123448')
  .style('cursor','pointer').on('click',(e,d)=>pick(relation.table,d.items.map(item=>item.i)));
 summary.append('b').text(d=>(directed?'Year ':'Community ')+d.key);
 summary.append('div').style('font-size','12px').style('line-height','1.6')
  .text(d=>d.items.length+' '+(directed?'papers':'authors')+' · '+d.within+' internal · '+d.boundary+' incident across groups');
 let totals=false;
 toggle.on('click',()=>{
   totals=!totals;
   overview.style('display',totals?'grid':'none');
   host.style.visibility=totals?'hidden':'visible';
   toggle.text(totals?'All links':'Group totals');
 });
 const batch=Math.ceil(arcs.length/3);
 function progress(start) {
   return nextFrame().then(()=>{
     arcs.slice(start,start+batch).forEach(d=>graph.addEdgeWithKey(String(d.i),d.a.id,d.b.id,
       {size:d.size,color:d.a.group===d.b.group?'rgba(8,36,44,0.30)':'rgba(5,15,32,0.15)'}));
     renderer.refresh();
     if(start+batch<arcs.length)return progress(start+batch);
   });
 }
 return progress(0).then(()=>{
   renderer.refresh();
   const base=renderer.graphToViewport({x:0,y:0});
   const unit=renderer.graphToViewport({x:1,y:0}).x-base.x;
   members.forEach(d=>{
     d.pos=renderer.graphToViewport({x:d.x,y:d.y});
     const text=d.row.name+'\n'+(directed?'Year '+d.row.year+' · '+d.row.internal_refs+' internal · '+
        d.row.external_refs+' external references':d.row.works+' papers · Community '+d.group);
     mark(layer.point(d.pos.x,d.pos.y,renderer.scaleSize(d.size),{fill:d.color}),relation.table,d.i,text);
   });
   arcs.forEach(d=>{
     const text=d.a.row.name+(directed?' → ':' ↔ ')+d.b.row.name+(directed?'':' · '+d.w+' shared papers');
     mark(layer.segment(d.a.pos.x,d.a.pos.y,d.b.pos.x,d.b.pos.y,renderer.scaleSize(d.size)),
       relation.edges,d.i,text);
   });
   const sync=()=>{
     const zero=renderer.graphToViewport({x:0,y:0});
     const k=(renderer.graphToViewport({x:1,y:0}).x-zero.x)/unit;
     layer.transform([k,0,0,k,zero.x-base.x*k,zero.y-base.y*k],renderer.scaleSize(1));
     status.text(k>2?'Detail':'Overview');
     host.dataset.camera=[zero.x,zero.y,k,unit].join(',');
     host.dataset.zoom=String(k);
   };
   renderer.on('afterRender',sync);
   sync();
   return ()=>{renderer.off('afterRender',sync);renderer.kill()};
 });
}
