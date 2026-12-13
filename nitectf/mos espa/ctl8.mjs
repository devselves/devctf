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
  return (dT&&dS)?{px:dT.x,py:dT.y,pa:dS.y,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:dT.y,ga:gS?gS.y:dS.y}:null;}
function mk(P){return function(t,st){if(!t)return [1,0,0,0];
  const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pa-st.ppa;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pa;
  const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa;
  const misalign=Math.abs(dy)+Math.abs(da);
  // forward slows hard when misaligned so there is time to settle; floor keeps crossing
  let Vt=Math.min(P.vmax,Math.max(P.vfloor,P.kv*dx));
  Vt=Math.max(P.vfloor,Vt-P.valign*misalign);
  return [clamp(P.ks*(Vt-vx)),clamp(P.ky*dy-P.dvy*vy),0,clamp(P.ka*da-P.dva*va)];};}
async function evalCtl(P,seeds){
  const pol=mk(P);let wins=0,tot=0,fin=0;const per=[];
  for(const s of seeds){const S=await fresh();const E=S.x5(s,0);let step=0;const st={ppx:0,ppy:0,ppa:2};
    while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);if(S.x8(E,...pol(t,st)))break;step++;}
    const g=S.xc(E);wins+=S.xd(E)!==0?1:0;tot+=g;if(g>=S.x4(E))fin++;per.push(g);}
  return {wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,per};
}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
const grid=[];
for(const ky of [2,3,4]) for(const dvy of [8,12,16]) for(const valign of [0.15,0.3])
  grid.push({vfloor:0.06,vmax:0.5,kv:0.06,valign,ks:5,ky,dvy,ka:ky,dva:dvy});
let best=null;
for(const P of grid){const r=await evalCtl(P,seeds);
  if(!best||r.fin>best.r.fin||(r.fin===best.r.fin&&+r.avgGates>+best.r.avgGates))best={P,r};}
console.log("BEST",JSON.stringify(best.P));console.log("fin",best.r.fin,"avgG",best.r.avgGates,"per",best.r.per);
// show top 5
const results=[];for(const P of grid){results.push({P,r:await evalCtl(P,seeds)});}
results.sort((a,b)=>+b.r.avgGates-+a.r.avgGates);
for(const x of results.slice(0,6))console.log(`ky=${x.P.ky} dvy=${x.P.dvy} valign=${x.P.valign} -> fin ${x.r.fin} avgG ${x.r.avgGates} [${x.r.per}]`);
