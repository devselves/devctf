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
  return (dT&&dS)?{px:dT.x,py:dT.y,pa:dS.y,ph:dT.h,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:dT.y,ga:gS?gS.y:dS.y,gh:gT?gT.h:0}:null;}
function mk(P){return function(t,st){if(!t)return [1,0,0,0];
  const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pa-st.ppa,vh=t.ph-st.pph;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pa;st.pph=t.ph;
  const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa,dh=wrap(t.gh-t.ph);
  const mis=Math.abs(dy)+Math.abs(da)+P.wh*Math.abs(dh);
  let Vt=Math.min(P.vmax,Math.max(P.vfloor,P.kv*dx));Vt=Math.max(P.vfloor,Vt-P.valign*mis);
  return [clamp(P.ks*(Vt-vx)),clamp(P.ky*dy-P.dvy*vy),clamp(P.kh*dh-P.dvh*vh),clamp(P.ka*da-P.dva*va)];};}
async function evalCtl(P,seeds){const pol=mk(P);let wins=0,tot=0,fin=0;const per=[];
  for(const s of seeds){const S=await fresh();const E=S.x5(s,0);let step=0;const st={ppx:0,ppy:0,ppa:2,pph:0};
    while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);if(S.x8(E,...pol(t,st)))break;step++;}
    const g=S.xc(E);wins+=S.xd(E)!==0?1:0;tot+=g;if(g>=S.x4(E))fin++;per.push(g);}
  return {wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,per};}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
const grid=[
 {vmax:0.6,vfloor:0.1,kv:0.12,valign:0.15,wh:3,ks:6,ky:5,dvy:5,kh:5,dvh:4,ka:5,dva:5},
 {vmax:0.8,vfloor:0.15,kv:0.15,valign:0.12,wh:2,ks:8,ky:6,dvy:5,kh:6,dvh:4,ka:6,dva:5},
 {vmax:1.0,vfloor:0.2,kv:0.2,valign:0.1,wh:2,ks:8,ky:8,dvy:6,kh:8,dvh:5,ka:8,dva:6},
 {vmax:0.7,vfloor:0.12,kv:0.12,valign:0.2,wh:4,ks:6,ky:6,dvy:6,kh:6,dvh:5,ka:6,dva:6},
 {vmax:1.2,vfloor:0.25,kv:0.25,valign:0.08,wh:1.5,ks:10,ky:10,dvy:7,kh:10,dvh:6,ka:10,dva:7},
];
let best=null;
for(const P of grid){const r=await evalCtl(P,seeds);
  console.log(`vmax=${P.vmax} -> wins ${r.wins} fin ${r.fin} avgG ${r.avgGates} [${r.per}]`);
  if(!best||r.wins>best.r.wins||(r.wins===best.r.wins&&+r.avgGates>+best.r.avgGates))best={P,r};}
console.log("BEST",JSON.stringify(best.P));console.log("wins",best.r.wins,"avgG",best.r.avgGates);
