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
function ctl(t,st,P){
  if(!t)return [1,0,0,0];
  const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pa-st.ppa;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pa;
  const dy=t.gy-t.py,da=t.ga-t.pa,dx=t.gx-t.px;
  const aligned=Math.abs(dy)<P.tol&&Math.abs(da)<P.tol;
  const targetX = aligned ? t.gx+P.ahead : (dx>P.hold? t.gx-P.hold : t.gx+P.ahead);
  const th=clamp(P.kp*(targetX-t.px)-P.kd*vx);
  return [th, clamp(P.ky*dy-P.dvy*vy), 0, clamp(P.ka*da-P.dva*va)];
}
async function evalCtl(P,seeds){
  let wins=0,tot=0,fin=0,sumStep=0;const per=[];
  for(const s of seeds){const S=await fresh();const E=S.x5(s,0);let step=0;const st={ppx:0,ppy:0,ppa:2};
    while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);if(S.x8(E,...ctl(t,st,P)))break;step++;}
    const g=S.xc(E);wins+=S.xd(E)!==0?1:0;tot+=g;if(g>=S.x4(E))fin++;sumStep+=step;per.push(g);}
  return {wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,avgStep:(sumStep/seeds.length).toFixed(0),per};
}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
const grid=[
 {tol:0.9,ahead:4,hold:1.5,kp:0.6,kd:3,ky:6,dvy:6,ka:6,dva:6},
 {tol:0.7,ahead:3,hold:2.0,kp:0.8,kd:4,ky:8,dvy:7,ka:8,dva:7},
 {tol:1.1,ahead:5,hold:1.0,kp:0.5,kd:3,ky:5,dvy:6,ka:5,dva:6},
 {tol:0.8,ahead:4,hold:1.5,kp:1.0,kd:4,ky:10,dvy:8,ka:10,dva:8},
 {tol:0.6,ahead:3,hold:2.5,kp:0.7,kd:4,ky:8,dvy:9,ka:8,dva:9},
];
let best=null;
for(const P of grid){const r=await evalCtl(P,seeds);
  console.log(JSON.stringify(P).slice(0,70),"->",`wins ${r.wins} fin ${r.fin} avgG ${r.avgGates} avgStep ${r.avgStep} [${r.per}]`);
  if(!best||r.fin>best.r.fin||(r.fin===best.r.fin&&+r.avgGates>+best.r.avgGates))best={P,r};}
console.log("BEST",JSON.stringify(best.P));
