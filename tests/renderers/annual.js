// Ordered observations with Wilson whiskers and separate endpoint and trend estimates.
function render({container,tables,width,height,mark,d3}) {
 const data=tables.annual,delta=tables.contrast[0],trend=tables.trend[0];
 const small=width<580,compact=height<420,ink='#173650',teal='#04766e',muted='#4a6377';
 const left=small?46:65,right=width-(small?26:48),y0=compact?70:98,y1=height-(compact?70:110);
 const min=Math.max(0,Math.floor(d3.min(data,d=>d.low95)*20)/20);
 const max=Math.min(1,Math.ceil(d3.max(data,d=>d.high95)*20)/20);
 const x=d3.scalePoint().domain(data.map(d=>d.year)).range([left+15,right-10]).padding(0.12);
 const y=d3.scaleLinear().domain([min,max]).range([y1,y0]);
 const pct=v=>(v*100).toFixed(2)+'%';
 const signed=v=>(v>0?'+':'')+(v*100).toFixed(2);
 const svg=d3.select(container).append('svg').attr('width',width).attr('height',height);
 function text(key,x,y,s,size=13,color=ink,anchor='start',bold=400){
   return svg.append('text').attr('data-audit',key).attr('x',x).attr('y',y)
    .attr('font-size',size).attr('fill',color).attr('font-weight',bold).attr('text-anchor',anchor).text(s);
 }
 text('heading',18,26,'跨机构合作论文占比',small?16:19,ink,'start',700);
 text('unit',18,compact?46:52,'95% Wilson 区间  ·  纵轴截断  ·  选择年份可继续分析',small?12:13,muted);
 const steps=Math.round((max-min)*20);
 const axis=svg.append('g').attr('data-axis','y');
 d3.range(steps+1).forEach(j=>{
   const value=min+j/20;
   axis.append('line').attr('x1',left).attr('x2',right).attr('y1',y(value)).attr('y2',y(value))
    .attr('stroke','#dbe7ea').attr('stroke-dasharray','3 4');
   text('tick-'+j,left-8,y(value)+4,Math.round(value*100)+'%',12,muted,'end').attr('class','tick').attr('data-axis','y');
 });
 const line=d3.line().x(d=>x(d.year)).y(d=>y(d.rate));
 svg.append('path').attr('d',line(data)).attr('fill','none').attr('stroke','#297b82').attr('stroke-width',2.2);
 data.forEach((d,i)=>{
   const cx=x(d.year), upper=y(d.high95), lower=y(d.low95);
   svg.append('line').attr('data-interval','annual:'+i).attr('x1',cx).attr('x2',cx)
     .attr('y1',upper).attr('y2',lower).attr('stroke','#649da7').attr('stroke-width',2.3);
   [upper,lower].forEach(p=>svg.append('line').attr('x1',cx-6).attr('x2',cx+6)
    .attr('y1',p).attr('y2',p).attr('stroke','#649da7').attr('stroke-width',2));
   text('pct-'+i,cx,upper-9,pct(d.rate),small?12:14,teal,'middle',650);
   text('year-'+i,cx,y1+21,d.year,small?12:14,ink,'middle',600);
   if(!small&&!compact)text('count-'+i,cx,y1+41,d.success+' / '+d.total,12,muted,'middle');
   const node=svg.append('circle').attr('cx',cx).attr('cy',y(d.rate)).attr('r',small?6:7)
    .attr('fill',teal).attr('stroke','white').attr('stroke-width',2);
   mark(node.node(),'annual',i,d.year+' 年 · '+d.success+' / '+d.total+' = '+pct(d.rate)+
    '\n95% Wilson ['+pct(d.low95)+', '+pct(d.high95)+']\n机构信息不足 '+d.uncertain+' 篇');
 });
 const summary='首尾差 '+signed(delta.difference)+' 个百分点  ·  95% 区间 ['+
   signed(delta.low95)+', '+signed(delta.high95)+']';
 text('difference',16,height-(compact?25:39),summary,small?12:14,ink,'start',650);
 const result=trend.z==null?'趋势检验不可计算，观测结果无变异':
   '趋势检验  z = '+trend.z.toFixed(3)+'    双侧 p '+
   (trend.p_two_sided<0.0001?'< 0.0001':'= '+trend.p_two_sided.toFixed(4));
 text('trend',16,height-(compact?7:15),result,small?12:13,muted);
}
