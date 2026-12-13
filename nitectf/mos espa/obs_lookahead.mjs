import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
const S=new WebAssembly.Instance(mod,imports).exports;
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
const nObs=S.x2();const memF=()=>new Float32Array(S.memory.buffer);
function scene(E){cap={gates:[],drones:[]};S.xe(E);const tg=cap.gates.slice();let dT;for(const d of cap.drones)if(d.id===0)dT=d;
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates.slice();let dS;for(const d of cap.drones)if(d.id===0)dS=d;cap=null;
  // sort gates by x ahead of drone
  const ahead=tg.map((g,i)=>({x:g.x,y:g.y,h:g.h,alt:sg[i]?sg[i].y:0,flag:g.flag})).filter(g=>g.x>dT.x-2).sort((a,b)=>a.x-b.x);
  return {px:dT.x,py:dT.y,pz:dS.y,phead:dT.h,g0:ahead[0],g1:ahead[1],g2:ahead[2]};}
const E=S.x5(7,0);const rows=[];let step=0;
while(!(S.xb(E)!==0)&&step<300){const s=scene(E);
  const ptr=S.x9(E);const F=memF();const obs=Array.from(F.subarray(ptr>>2,(ptr>>2)+nObs));
  if(s.g0){const dh=wrap((s.g0.h)-s.phead);
    rows.push({obs,
      g0dy:s.g0.y-s.py, g0dz:s.g0.alt-s.pz, g0dh:wrap(s.g0.h-s.phead), g0dx:s.g0.x-s.px,
      g1dy:s.g1?s.g1.y-s.py:0, g1dz:s.g1?s.g1.alt-s.pz:0, g1dh:s.g1?wrap(s.g1.h-s.phead):0, g1dx:s.g1?s.g1.x-s.px:0,
      g2dy:s.g2?s.g2.y-s.py:0, g2dh:s.g2?wrap(s.g2.h-s.phead):0,
    });
    S.x8(E, 0.4, Math.max(-1,Math.min(1,3*(s.g0.y-s.py))), Math.max(-1,Math.min(1,3*wrap(s.g0.h-s.phead))), Math.max(-1,Math.min(1,3*(s.g0.alt-s.pz))));
  } else S.x8(E,0.4,0,0,0);
  step++;}
function corr(a,b){const n=a.length;const ma=a.reduce((s,x)=>s+x,0)/n,mb=b.reduce((s,x)=>s+x,0)/n;let num=0,da=0,db=0;
  for(let i=0;i<n;i++){num+=(a[i]-ma)*(b[i]-mb);da+=(a[i]-ma)**2;db+=(b[i]-mb)**2;}return da*db===0?0:num/Math.sqrt(da*db);}
const tg={g0dy:"g0dy",g0dz:"g0dz",g0dh:"g0dh",g0dx:"g0dx",g1dy:"g1dy",g1dz:"g1dz",g1dh:"g1dh",g1dx:"g1dx",g2dy:"g2dy",g2dh:"g2dh"};
console.log("samples",rows.length);
for(const [k] of Object.entries(tg)){
  const tv=rows.map(r=>r[k]);
  let best=[-1,0];for(let i=0;i<nObs;i++){const c=corr(rows.map(r=>r.obs[i]),tv);if(Math.abs(c)>Math.abs(best[1]))best=[i,c];}
  console.log(`${k.padEnd(6)} -> obs[${best[0]}] r=${best[1].toFixed(2)}`);
}
