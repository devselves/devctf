import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
async function fresh(){const i=await WebAssembly.instantiate(mod,imports);return i.exports;}
const clamp=x=>Math.max(-1,Math.min(1,x));
function truth(S,E){cap={gates:[],drones:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0);const gT=cap.gates.find(g=>g.flag===1);
  cap={gates:[],drones:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0);const gS=cap.gates.find(g=>g.flag===1);cap=null;
  return (dT&&dS)?{px:dT.x,py:dT.y,pa:dS.y,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:dT.y,ga:gS?gS.y:dS.y,have:!!gT}:null;}
function mk(P){return function(t,st){if(!t)return [1,0,0,0];
  const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pa-st.ppa;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pa;
  const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa;
  // forward velocity profile with floor: slow near gate, never stop
  const misalign=Math.abs(dy)+Math.abs(da);
  let Vtar=Math.min(P.vmax, Math.max(P.vfloor, P.kv*dx));
  Vtar=Math.max(P.vfloor, Vtar - P.valign*misalign); // slow further if not aligned, but keep floor
  const th=clamp(P.ks*(Vtar - vx));
  return [th, clamp(P.ky*dy-P.dvy*vy), 0, clamp(P.ka*da-P.dva*va)];};}
async function evalCtl(P,seeds){
  const pol=mk(P);let wins=0,tot=0,fin=0,sumStep=0;const per=[];
  for(const s of seeds){const S=await fresh();const E=S.x5(s,0);let step=0;const st={ppx:0,ppy:0,ppa:2};
    while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);if(S.x8(E,...pol(t,st)))break;step++;}
    const g=S.xc(E);wins+=S.xd(E)!==0?1:0;tot+=g;if(g>=S.x4(E))fin++;sumStep+=step;per.push(g);}
  return {wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,avgStep:(sumStep/seeds.length).toFixed(0),per};
}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
const grid=[
 {vfloor:0.08,vmax:0.5,kv:0.06,valign:0.08,ks:4,ky:6,dvy:6,ka:6,dva:6},
 {vfloor:0.1,vmax:0.45,kv:0.08,valign:0.1,ks:5,ky:8,dvy:7,ka:8,dva:7},
 {vfloor:0.06,vmax:0.4,kv:0.05,valign:0.06,ks:4,ky:8,dvy:8,ka:8,dva:8},
 {vfloor:0.12,vmax:0.5,kv:0.1,valign:0.12,ks:6,ky:10,dvy:8,ka:10,dva:8},
 {vfloor:0.05,vmax:0.35,kv:0.05,valign:0.05,ks:5,ky:6,dvy:8,ka:6,dva:8},
 {vfloor:0.1,vmax:0.6,kv:0.08,valign:0.15,ks:6,ky:8,dvy:8,ka:8,dva:8},
];
let best=null;
for(const P of grid){const r=await evalCtl(P,seeds);
  console.log(`vf=${P.vfloor} vmax=${P.vmax} ky=${P.ky} -> wins ${r.wins} fin ${r.fin} avgG ${r.avgGates} avgStep ${r.avgStep} [${r.per}]`);
  if(!best||r.fin>best.r.fin||(r.fin===best.r.fin&&+r.avgGates>+best.r.avgGates))best={P,r};}
console.log("BEST",JSON.stringify(best.P),"fin",best.r.fin,"avgG",best.r.avgGates);
