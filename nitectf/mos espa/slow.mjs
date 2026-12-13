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
// VERY slow forward: only advance when well aligned; otherwise hold x and align
function slowpol(t,st,Vcruise){if(!t)return [1,0,0,0];
  const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pa-st.ppa;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pa;
  const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa;
  const mis=Math.abs(dy)+Math.abs(da);
  // forward target speed: cruise only if aligned, else crawl toward gate-0.3 (just before)
  let Vt = mis<0.4 ? Vcruise : 0.02; // nearly stop if misaligned
  // but don't let it stall far from gate: if dx large and misaligned, still creep a bit
  if(dx>1.5) Vt=Math.max(Vt, mis<1.0?Vcruise*0.5:0.05);
  return [clamp(5*(Vt-vx)),clamp(2*dy-8*vy),0,clamp(2*da-8*va)];}
for(const s of [42,3,123,777]){
  const S=await fresh();const E=S.x5(s,0);let step=0;const st={ppx:0,ppy:0,ppa:2};
  while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);if(S.x8(E,...slowpol(t,st,0.15)))break;step++;}
  console.log(`seed ${s}: gates ${S.xc(E)}/${S.x4(E)} step ${step} won ${S.xd(E)}`);
}
