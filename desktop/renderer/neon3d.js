export function initNeon3D(root){
  if(!root) return;
  const size=140, c=document.createElement('canvas'); c.width=size; c.height=size;
  c.style.filter='drop-shadow(0 0 14px rgba(161,0,255,.9))'; c.style.borderRadius='14px';
  root.innerHTML=''; root.appendChild(c);
  const ctx=c.getContext('2d'), cx=size/2, cy=size/2; let t=0;
  const V=[[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[0,0,1.6]];
  const F=[[0,1,2,3],[0,1,4],[1,2,4],[2,3,4],[3,0,4]];
  const ry=(p,a)=>{const[ x,y,z]=p,ca=Math.cos(a),sa=Math.sin(a);return [ca*x+sa*z,y,-sa*x+ca*z];};
  const rx=(p,a)=>{const[ x,y,z]=p,ca=Math.cos(a),sa=Math.sin(a);return [x,ca*y-sa*z,sa*y+ca*z];};
  const pr=(p)=>{const d=3.5,f=120;const k=f/ (p[2]+d);return [cx+p[0]*k, cy+p[1]*k];};
  const fill=(poly,a=0.18,isQuad=false)=>{ctx.beginPath();ctx.moveTo(poly[0][0],poly[0][1]);for(let i=1;i<poly.length;i++)ctx.lineTo(poly[i][0],poly[i][1]);ctx.closePath();ctx.fillStyle=`rgba(161,0,255,${isQuad?0.12:a})`;ctx.fill();ctx.strokeStyle='rgba(161,0,255,1)';ctx.lineWidth=2;ctx.shadowBlur=16;ctx.shadowColor='rgba(161,0,255,1)';ctx.stroke();ctx.shadowBlur=0;};
  function draw(){ t+=0.015; ctx.clearRect(0,0,size,size);
    const g=ctx.createRadialGradient(cx,cy,10,cx,cy,90); g.addColorStop(0,'rgba(161,0,255,.10)'); g.addColorStop(1,'rgba(161,0,255,0)'); ctx.fillStyle=g; ctx.fillRect(0,0,size,size);
    const R=V.map(p=>rx(ry(p,t*1.5),t*0.9)); const P=R.map(pr);
    const faces=F.map(idx=>({ z:idx.reduce((s,i)=>s+R[i][2],0)/idx.length, poly:idx.map(i=>P[i]), quad:idx.length===4 })).sort((a,b)=>a.z-b.z);
    faces.forEach(f=>fill(f.poly,0.18,f.quad)); requestAnimationFrame(draw);
  } draw();
}
