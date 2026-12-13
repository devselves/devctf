import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
async function fresh(){const i=await WebAssembly.instantiate(mod,imports);return i.exports;}
const clamp=x=>Math.max(-1,Math.min(1,x));
function truth(S,E){cap={gates:[],drones:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0);const gs=cap.gates.filter(g=>g.flag===1);const gT=gs[0]||cap.gates.find(g=>g.x>(dT?dT.x:0));
  cap={gates:[],drones:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0);const gS=cap.gates.find(g=>g.flag===1)||cap.gates.find(g=>g.x>(dS?dS.x:0));cap=null;
  return (dT&&dS)?{px:dT.x,py:dT.y,pa:dS.y,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:dT.y,ga:gS?gS.y:dS.y,have:!!gT}:null;}

// alignment-gated thrust: full speed when centered, ease when off-axis & near gate
function ctl(t,P){
  if(!t||!t.have)return [1,0,0,0];
  const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa;
  const off=Math.abs(dy)+Math.abs(da);
  // thrust: 1 if aligned; else reduce as approach (small dx) and off-axis
  let th=1;
  if(off>P.tol){ th = clamp(P.base + P.kx*dx - P.koff*off); }
  return [th, clamp(P.ky*dy), 0, clamp(P.ka*da)];
}
async function evalCtl(P,seeds){
  let wins=0,tot=0,fin=0,sumStep=0;
  for(const s of seeds){const S=await fresh();const E=S.x5(s,0);let step=0;
    while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);const a=ctl(t,P);if(S.x8(E,...a))break;step++;}
    wins+=S.xd(E)!==0?1:0;tot+=S.xc(E);if(S.xc(E)>=S.x4(E))fin++;sumStep+=step;}
  return {wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,avgStep:(sumStep/seeds.length).toFixed(0)};
}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
const grid=[
 {tol:0.6,base:0.2,kx:0.5,koff:0.5,ky:6,ka:6},
 {tol:0.8,base:0.3,kx:0.6,koff:0.4,ky:8,ka:8},
 {tol:1.0,base:0.4,kx:0.6,koff:0.3,ky:8,ka:8},
 {tol:0.5,base:0.0,kx:0.8,koff:0.6,ky:10,ka:10},
 {tol:1.2,base:0.5,kx:0.4,koff:0.2,ky:6,ka:6},
];
for(const P of grid){const r=await evalCtl(P,seeds);
  console.log(JSON.stringify(P),"->",`wins ${r.wins}/${r.n} fin ${r.fin} avgGates ${r.avgGates} avgStep ${r.avgStep}`);}
