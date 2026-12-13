import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
function inst(){return new WebAssembly.Instance(mod,imports).exports;}
const clamp=x=>Math.max(-1,Math.min(1,x));
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
function truth(S,E){cap={gates:[],drones:[]};S.xe(E);let dT,gT;for(const d of cap.drones)if(d.id===0)dT=d;for(const g of cap.gates)if(g.flag===1){gT=g;break;}
  cap={gates:[],drones:[]};S.xf(E);let dS,gS;for(const d of cap.drones)if(d.id===0)dS=d;for(const g of cap.gates)if(g.flag===1){gS=g;break;}cap=null;
  return (dT&&dS)?{px:dT.x,py:dT.y,pz:dS.y,phead:dT.h,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:dT.y,gz:gS?gS.y:dS.y,gh:gT?gT.h:0}:null;}
// FULL THROTTLE: thrust=1 always, perpendicular PD on y/alt/heading
function mk(P){return function(t,st){if(!t)return [1,0,0,0];
  const vy=t.py-st.ppy,va=t.pz-st.ppa,vh=t.phead-st.pph;st.ppy=t.py;st.ppa=t.pz;st.pph=t.phead;
  const dy=t.gy-t.py,da=t.gz-t.pz,dh=wrap(t.gh-t.phead);
  return [1, clamp(P.ky*dy-P.dvy*vy), clamp(P.kh*dh-P.dvh*vh), clamp(P.ka*da-P.dva*va)];};}
function rollout(P,seed){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppy:0,ppa:2,pph:0};const pol=mk(P);
  while(!(S.xb(E)!==0)&&step<16000){const t=truth(S,E);const a=pol(t,st);if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  return {gates:S.xc(E),won:S.xd(E)!==0,step,total:S.x4(E)};}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
for(const P of [
  {ky:5,dvy:5,kh:5,dvh:4,ka:5,dva:5},
  {ky:8,dvy:6,kh:8,dvh:5,ka:8,dva:6},
  {ky:3,dvy:8,kh:4,dvh:6,ka:3,dva:8},
]){let W=0,g=0,fs=[];for(const s of seeds){const r=rollout(P,s);W+=r.won?1:0;g+=r.gates;if(r.gates>=r.total)fs.push(r.step);}
  console.log(`ky=${P.ky} dvy=${P.dvy} -> wins ${W}/10 avgG ${(g/10).toFixed(0)} finishes ${fs.length} finishSteps[${fs.join(",")}]`);}
