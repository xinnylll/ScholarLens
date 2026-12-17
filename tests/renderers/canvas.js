// Generic 2D geometry test with a transform. Points and segments share an index.
function render({container,tables,width,height,surface,mark}){
 const c=document.createElement('canvas');
 c.width=width;c.height=height;container.appendChild(c);
 const layer=surface(c),ctx=c.getContext('2d');
 const items=tables.samples;
 items.forEach((d,i)=>{
   ctx.fillStyle='#148373';
   ctx.beginPath();ctx.arc(d.x,d.y,9,0,2*Math.PI);ctx.fill();
   mark(layer.point(d.x,d.y,9),'samples',i,d.name);
 });
 ctx.beginPath();ctx.moveTo(50,80);ctx.lineTo(240,80);ctx.stroke();
 mark(layer.segment(50,80,240,80,1),'lines',0,'Example connection');
 const b=document.createElement('button');
 b.textContent='Pan';b.style.position='absolute';b.style.right='6px';b.style.top='6px';
 b.addEventListener('click',()=>{
   const pixels=ctx.getImageData(0,0,width,height);
   ctx.clearRect(0,0,width,height);ctx.putImageData(pixels,30,20);
   layer.transform([1,0,0,1,30,20]);
 });
 container.appendChild(b);
}
