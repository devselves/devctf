import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
async function fresh(){const i=await WebAssembly.instantiate(mod,imports);return i.exports;}
const clamp=x=>Math.max(-1,Math.min(1,x));
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
function truth(S,E){cap={gates:[],drones:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0);const gT=cap.gates.find(g=>g.flag===1);
  cap={gates:[],drones:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0);const gS=cap.gates.find(g=>g.flag===1);cap=null;
  return (dT&&dS&&gT)?{px:dT.x,py:dT.y,pa:dS.y,ph:dT.h,gx:gT.x,gy:gT.y,ga:gS?gS.y:dS.y,gh:gT.h}:(dT&&dS?{px:dT.x,py:dT.y,pa:dS.y,ph:dT.h,gx:dT.x+8,gy:dT.y,ga:dS.y,gh:0,nog:1}:null);}
// print gate headings for a few seeds
for(const s of [42,3,1,2]){const S=await fresh();const E=S.x5(s,0);const t=truth(S,E);
  console.log(`seed ${s} gate1: pos=(${t.gx},${t.gy.toFixed(2)},${t.ga.toFixed(2)}) heading=${t.gh.toFixed(3)} rad (drone.h=${t.ph.toFixed(2)})  |diff|=${Math.abs(wrap(t.gh-t.ph)).toFixed(3)} >0.45? ${Math.abs(wrap(t.gh-t.ph))>0.45}`);}

// controller: align heading to gate.h + position via damped PD, moderate forward
function pol(t,st){if(!t)return [1,0,0,0];
  const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pa-st.ppa,vh=t.ph-st.pph;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pa;st.pph=t.ph;
  const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa,dh=wrap(t.gh-t.ph);
  const mis=Math.abs(dy)+Math.abs(da)+Math.abs(dh);
  let Vt=Math.min(0.4,Math.max(0.08,0.06*dx));Vt=Math.max(0.08,Vt-0.2*mis);
  return [clamp(5*(Vt-vx)),clamp(3*dy-6*vy),clamp(3*dh-5*vh),clamp(3*da-6*va)];}
console.log("\n-- with heading alignment --");
for(const s of [1,2,3,7,42,99,123,777,2026,31337]){const S=await fresh();const E=S.x5(s,0);let step=0;const st={ppx:0,ppy:0,ppa:2,pph:0};
  while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);if(S.x8(E,...pol(t,st)))break;step++;}
  console.log(`seed ${s}: gates ${S.xc(E)}/${S.x4(E)} step ${step} won ${S.xd(E)}`);}
