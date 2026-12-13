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
function scene(S,E){cap={gates:[],drones:[]};S.xe(E);const tg=cap.gates;let dT,gT,gi=-1;
  for(const d of cap.drones)if(d.id===0)dT=d;
  for(let i=0;i<tg.length;i++)if(tg[i].flag===1){gT=tg[i];gi=i;break;}
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates;let dS;for(const d of cap.drones)if(d.id===0)dS=d;cap=null;
  if(!dT||!dS||!gT)return dT&&dS?{px:dT.x,py:dT.y,pz:dS.y,ph:dT.h,g:null}:null;
  return {px:dT.x,py:dT.y,pz:dS.y,ph:dT.h,g:{x:gT.x,y:gT.y,h:gT.h,z:sg[gi]?sg[gi].y:dS.y}};}
// bot-style controller. vt levels mapped to thrust command.
function mkPol(P){return function(sc,st){ if(!sc||!sc.g){return [1,0,0,0];}
  const vy=sc.py-st.ppy,vz=sc.pz-st.ppz,vh=sc.ph-st.pph,vx=sc.px-st.ppx;
  st.ppy=sc.py;st.ppz=sc.pz;st.pph=sc.ph;st.ppx=sc.px;
  const dx=sc.g.x-sc.px, dy=sc.g.y-sc.py, dz=sc.g.z-sc.pz, dh=wrap(sc.g.h-sc.ph);
  // bot speed-target logic
  let vt;
  if(dx<-0.2) vt=-5;
  else if(Math.abs(dy)<=P.latTol) vt=(dx>=5||Math.abs(dh)<=P.headTol)?10:3;
  else if(dx>=5) vt=10;
  else vt=3;
  // map vt (sim speed units, max 12) to per-step target speed (max ~0.6); thrust PD
  const vtarget=vt/12*0.6;
  const thrust=clamp(P.ks*(vtarget - vx));
  // perpendicular PD (world approx; heading small) + heading via turn
  const strafe=clamp(P.ky*dy - P.dvy*vy);
  const turn=clamp(P.kh*dh - P.dvh*vh);
  const alt=clamp(P.ka*dz - P.dva*vz);
  return [thrust, strafe, turn, alt];};}
function rollout(P,seed){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppx:0,ppy:0,ppz:2,pph:0};const pol=mkPol(P);
  while(!(S.xb(E)!==0)&&step<12000){const sc=scene(S,E);const a=pol(sc,st);if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  return {g:S.xc(E),won:S.xd(E)!==0,step,tot:S.x4(E)};}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
for(const P of [
  {latTol:1.8,headTol:0.18,ks:5,ky:6,dvy:6,kh:6,dvh:5,ka:6,dva:6},
  {latTol:1.8,headTol:0.18,ks:8,ky:9,dvy:7,kh:9,dvh:6,ka:9,dva:7},
  {latTol:1.4,headTol:0.3,ks:6,ky:8,dvy:8,kh:8,dvh:7,ka:8,dva:8},
  {latTol:1.6,headTol:0.3,ks:10,ky:10,dvy:8,kh:10,dvh:7,ka:10,dva:8},
]){let W=0,fs=[],gg=0;for(const s of seeds){const r=rollout(P,s);W+=r.won?1:0;gg+=r.g;if(r.g>=r.tot)fs.push(r.step);}
  const avg=fs.length?Math.round(fs.reduce((a,b)=>a+b)/fs.length):0;
  console.log(`ks=${P.ks} ky=${P.ky} latTol=${P.latTol} -> wins ${W}/10 avgG ${(gg/10).toFixed(0)} fin ${fs.length} avgStep ${avg} (${avg?(avg/369).toFixed(1):'-'} s/g)`);}
