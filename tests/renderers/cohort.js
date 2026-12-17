// A deterministic link simulation with measured bridge scores and a focus neighborhood.
function render({container,tables,width,height,d3,mark}){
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

 const sim=d3.forceSimulation(people).randomSource(d3.randomLcg(42)).stop()
  .force('link',d3.forceLink(links).id(p=>p.id).distance(e=>63/Math.sqrt(e.weight)+12).strength(0.42))
  .force('charge',d3.forceManyBody().strength(-135))
  .force('x',d3.forceX(0).strength(0.065)).force('y',d3.forceY(0).strength(0.08))
  .force('space',d3.forceCollide(d=>radius(d)+4).iterations(3));
 sim.tick(290);
 const parts=d3.groups(people,d=>d.component).sort((a,b)=>b[1].length-a[1].length);
 const primary=parts[0][1], minor=parts.slice(1).flatMap(d=>d[1]);
 const perRow=Math.max(1,Math.floor((plotW-24)/32));
 const strip=32*Math.ceil(minor.length/perRow);
 const ax=d3.scaleLinear().domain(d3.extent(primary,d=>d.x)).range([25,plotW-25]);
 const ay=d3.scaleLinear().domain(d3.extent(primary,d=>d.y)).range([77,62+plotH-strip-15]);
 primary.forEach(d=>{d.x=ax(d.x);d.y=ay(d.y)});
 minor.forEach((d,i)=>{
   d.x=28+32*(i%perRow);
   d.y=62+plotH-strip+16+32*Math.floor(i/perRow);
 });
 const edgeTag='line';
 function positionEdges(lines){
   lines.attr('x1',e=>e.source.x).attr('y1',e=>e.source.y).attr('x2',e=>e.target.x).attr('y2',e=>e.target.y);
 }

 const edges=edgeLayer.selectAll('.tie').data(links).join(edgeTag).attr('class','tie')
  .attr('fill','none').attr('stroke',e=>e.source.community===e.target.community?color(e.source):'#5b7085')
  .attr('stroke-opacity',e=>e.source.community===e.target.community?0.50:0.29)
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
    (e.source.community===e.target.community?0.50:0.29));
 }
 nodes.on('pointerenter.focus',(e,d)=>highlight(d)).on('pointerleave.focus',()=>highlight(null))
   .on('focus.focus',(e,d)=>highlight(d)).on('blur.focus',()=>highlight(null));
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
