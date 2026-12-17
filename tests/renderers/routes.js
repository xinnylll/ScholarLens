// Route the unchanged pairs through the measured hierarchy and expose a reversible bundling strength.
function render({container,tables,width,height,d3,mark,hierarchy,pick}){
 const people=tables.people.map((d,i)=>({...d,i})), links=tables.ties.map((d,i)=>({...d,i}));
 const peopleById=new Map(people.map(p=>[p.id,p]));
 const folded=width<790, short=height<460;
 const sidebar=folded?0:Math.min(308,width*0.33);
 const plotW=width-sidebar, plotH=height-(folded&&!short?196:84);
 const cx=plotW/2,cy=62+plotH/2;
 const colors=['#086c74','#ca6931','#395fa3','#845295','#568145','#c34865',
  '#148491','#5e658c','#9c763a','#a34e43','#426252','#59697f'];
 const color=d=>{const slot=(d.community-1)%colors.length;return colors[slot]};
 const high=d3.max(people,d=>d.betweenness)||1;
 const radius=d=>(folded?3.4:4.3)+Math.sqrt(d.betweenness/high)*(folded?5.2:7.1);
 const stroke=d=>0.65+Math.sqrt(d.weight)*0.72;
 const communities=d3.group(people,d=>d.community);
 const neighbor=new Map(people.map(d=>[d.id,new Set()]));
 links.forEach(e=>{neighbor.get(e.source).add(e.target);neighbor.get(e.target).add(e.source)});
 people.forEach(d=>{
   d.other=new Set([...neighbor.get(d.id)].map(k=>peopleById.get(k).community).filter(g=>g!==d.community)).size;
 });
 const ranking=people.filter(d=>d.other>0 && d.betweenness>0)
  .sort((a,b)=>b.betweenness-a.betweenness || d3.ascending(a.id,b.id)).slice(0,folded?3:5);
 const svg=d3.select(container).append('svg').attr('width',width).attr('height',height);
 function text(key,x,y,value,size=13,fill='#19394e',anchor='start',weight=400){
  return svg.append('text').attr('data-audit',key).attr('x',x).attr('y',y)
   .attr('font-size',size).attr('font-weight',weight).attr('fill',fill)
   .attr('text-anchor',anchor).style('pointer-events','none').text(value);
 }
 const total=people.length+' 位作者  ·  '+links.length+' 对合作  ·  '+communities.size+' 个社区';
 text('totals',16,23,total,folded?15:17,'#162f49','start',700);
 text('legend',16,45,'颜色表示社区，点越大中介中心性越高，线越粗合作越多',folded?12:13,'#486379');
 const edgeLayer=svg.append('g'),nodeLayer=svg.append('g');

 const radiusMax=Math.min(plotW,plotH)/2-24;
 const tree=d3.hierarchy(hierarchy);
 d3.cluster().size([2*Math.PI,radiusMax]).separation((a,b)=>a.parent===b.parent?1:1.9)(tree);
 tree.children.forEach(group=>{
   const key=group.data.key;
   const first=group.children[0].x,last=group.children.at(-1).x;
   const arc=d3.arc().innerRadius(radiusMax+13).outerRadius(radiusMax+16)
     .startAngle(first-0.042).endAngle(last+0.042);
   nodeLayer.append('path').attr('d',arc()).attr('fill',color({community:key}))
    .attr('transform','translate('+cx+','+cy+')');
   group.children.forEach(leaf=>{
     const d=people[leaf.data.index];
     d.x=cx+Math.sin(leaf.x)*leaf.y;
     d.y=cy-Math.cos(leaf.x)*leaf.y;
     d.leaf=leaf;
   });
 });
 links.forEach(e=>{e.source=peopleById.get(e.source);e.target=peopleById.get(e.target);
    e.route=e.source.leaf.path(e.target.leaf)});
 const external=links.filter(e=>e.source.community!==e.target.community);
 const between=d3.rollups(external,rows=>rows,e=>{
   const a=e.source.community,b=e.target.community;
   return Math.min(a,b)+' ↔ '+Math.max(a,b);
 }).sort((a,b)=>b[1].length-a[1].length || d3.ascending(a[0],b[0]));
 const edgeTag='path';
 let beta=0.72;
 function positionEdges(paths) {
   const draw=d3.lineRadial().curve(d3.curveBundle.beta(beta)).angle(d=>d.x).radius(d=>d.y);
   paths.attr('transform','translate('+cx+','+cy+')').attr('d',e=>draw(e.route));
 }
 const control=d3.select(container).append('label').style('position','absolute')
  .style('right','12px').style('top','12px').style('color','#255867')
  .style('font-size','12px').style('display',folded?'none':'flex').style('align-items','center');
 control.append('span').text('捆绑强度');
 control.append('input').attr('type','range').attr('min',0).attr('max',1).attr('step',0.01)
  .attr('aria-label','捆绑强度').property('value',beta).on('input',event=>{
   beta=Number(event.target.value);
   positionEdges(edges);
 });

 const edges=edgeLayer.selectAll('.tie').data(links).join(edgeTag).attr('class','tie')
  .attr('fill','none').attr('stroke',e=>e.source.community===e.target.community?color(e.source):'#5b7085')
  .attr('stroke-opacity',e=>e.source.community===e.target.community?0.22:0.65)
  .attr('stroke-width',stroke).attr('stroke-linecap','round');
 positionEdges(edges);
 edges.each(function(e){mark(this,'ties',e.i,e.source.name+' ↔ '+e.target.name+
  '\n共同论文 '+e.weight+' 篇 · 社区 '+e.source.community+' ↔ '+e.target.community)});
 const nodes=nodeLayer.selectAll('circle').data(people).join('circle')
  .attr('cx',p=>p.x).attr('cy',p=>p.y).attr('r',radius).attr('stroke','#fff')
  .attr('stroke-width',1.4).attr('fill',color);
 nodes.each(function(d){
   mark(this,'people',d.i,d.name+'\n论文 '+d.papers+' 篇 · 并列排名 '+d.place+
    '\n社区 '+d.community+' · 连通分量 '+d.component+
    '\n中介中心性 '+d.betweenness.toFixed(4)+' · 直接连接其他社区 '+d.other+' 个');
 });
 function highlight(d) {
   nodes.attr('opacity',p=>!d||p===d||neighbor.get(d.id).has(p.id)?1:0.20);
   edges.attr('stroke-opacity',e=>d?(e.source===d||e.target===d?0.96:0.04):
    (e.source.community===e.target.community?0.22:0.65));
 }
 nodes.on('pointerenter.focus',(e,d)=>highlight(d)).on('pointerleave.focus',()=>highlight(null))
   .on('focus.focus',(e,d)=>highlight(d)).on('blur.focus',()=>highlight(null));
 if(!folded && height>=570) {
   const x=plotW+16;
   text('external',x,395,'跨社区合作 · '+external.length+' 对',15,'#17384b','start',650);
   text('action',x,416,'点选下方组合，查看对应作者关系',12,'#486379');
   between.slice(0,3).forEach(([pair,items],i)=>{
     const y=448+i*36;
     const hit=svg.append('rect').attr('x',x-4).attr('y',y-21)
      .attr('width',width-x-10).attr('height',30).attr('rx',5).attr('fill','#edf6f5')
      .attr('tabindex',0).attr('role','button').attr('data-pair',pair).style('cursor','pointer')
      .attr('aria-label','社区 '+pair+' · '+items.length+' 对');
     const choose=()=>pick('ties',items.map(e=>e.i));
     hit.on('pointerenter',()=>hit.attr('fill','#d6ebe8')).on('pointerleave',()=>hit.attr('fill','#edf6f5'))
      .on('click',choose).on('keydown',e=>{if(e.key==='Enter'||e.key===' ')choose()});
     text('pair-'+i,x+5,y,'社区 '+pair,13,'#20545d').style('stroke','none');
     text('number-'+i,width-24,y,items.length+' 对',13,'#00665f','end',650).style('stroke','none');
   });
 }
 if(!folded||!short) {
   const xx=folded?16:plotW+16, yy=folded?height-111:88, last=width-18;
   svg.append('line').attr('x1',folded?12:plotW).attr('x2',folded?last:plotW)
    .attr('y1',folded?yy-22:62).attr('y2',folded?yy-22:height-16).attr('stroke','#dae5ea');
   text('bridges',xx,yy,'跨社区连接者',folded?14:16,'#17384b','start',650);
   text('score',last,yy,'中介中心性',12,'#486379','end');
   ranking.forEach((p,i)=>{
     const y=yy+(i+1)*(folded?27:short?38:51);
     svg.append('circle').attr('cx',xx+5).attr('cy',y-4).attr('r',4.5).attr('fill',color(p));
     text('person-'+i,xx+18,y,p.name,folded?13:14,'#1a3b4b','start',600);
     text('centrality-'+i,last,y,p.betweenness.toFixed(4),13,'#01685f','end',600);
     if(!folded&&!short)text('detail-'+i,xx+18,y+18,'社区 '+p.community+' · 连接其他社区 '+p.other+' 个',12,'#486379');
     if(!folded)text('node-'+i,p.x,p.y+4,i+1,12,'#143449','middle',700).style('stroke-width','2.4px');
     if(!folded)text('order-'+i,xx-5,y,i+1,12,'#486379','end');
   });
 }
}
