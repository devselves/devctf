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
function scene(S,E){cap={gates:[],drones:[]};S.xe(E);const tg=cap.gates;let dT,gT,gTi=-1;
  for(const d of cap.drones)if(d.id===0)dT=d;
  for(let i=0;i<tg.length;i++)if(tg[i].flag===1){gT=tg[i];gTi=i;break;}
  const tgx=tg.map(g=>g.x);
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates;let dS;for(const d of cap.drones)if(d.id===0)dS=d;
  // g0 = flagged; find next gate by x
  let g0=null,g1=null;
  if(gT){ g0={x:gT.x,y:gT.y,h:gT.h,z:sg[gTi]?sg[gTi].y:dS.y};
    let best=1e9,bi=-1; for(let i=0;i<tg.length;i++){if(tg[i].x>gT.x+0.5&&tg[i].x<best){best=tg[i].x;bi=i;}}
    if(bi>=0)g1={x:tg[bi].x,y:tg[bi].y,h:tg[bi].h,z:sg[bi]?sg[bi].y:dS.y};
  }
  cap=null;
  return dT&&dS?{px:dT.x,py:dT.y,pz:dS.y,ph:dT.h,g0,g1}:null;}
// ring-aware: steer only the predicted EXCESS beyond tolerance; full thrust unless big excess
function mkPol(P){return function(sc,st){ if(!sc||!sc.g0)return[1,0,0,0];
  const vy=sc.py-st.ppy,vz=sc.pz-st.ppz,vh=sc.ph-st.pph,vx=sc.px-st.ppx;
  st.ppy=sc.py;st.ppz=sc.pz;st.pph=sc.ph;st.ppx=sc.px;
  const g0=sc.g0,dx=Math.max(0.3,g0.x-sc.px),vxe=Math.max(0.05,vx),tg=dx/vxe;
  const pyG=sc.py+vy*tg,pzG=sc.pz+vz*tg,phG=sc.ph+vh*tg;
  // excess beyond ring tolerance (TOL) toward gate center
  const tol=P.tol;
  const exY=Math.max(0,Math.abs(g0.y-pyG)-tol)*Math.sign(g0.y-pyG);
  const exZ=Math.max(0,Math.abs(g0.z-pzG)-tol)*Math.sign(g0.z-pzG);
  const exH=Math.max(0,Math.abs(wrap(g0.h-phG))-P.htol)*Math.sign(wrap(g0.h-phG));
  const excess=Math.abs(exY)+Math.abs(exZ)+2*Math.abs(exH);
  // speed: full unless large excess (can't make it) -> slow
  let Vt = excess<P.slowAt ? P.vmax : P.vmin;
  // steer toward reducing predicted excess (aim at ring edge, not center) + damping
  const uy=P.ky*exY - P.dvy*vy;
  const uz=P.ka*exZ - P.dva*vz;
  const uh=P.kh*exH - P.dvh*vh;
  return [clamp(4*(Vt-vx)),clamp(uy),clamp(uh),clamp(uz)];};}
function rollout(P,seed){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppx:0,ppy:0,ppz:2,pph:0};const pol=mkPol(P);
  while(!(S.xb(E)!==0)&&step<12000){const sc=scene(S,E);const a=pol(sc,st);if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  return {g:S.xc(E),won:S.xd(E)!==0,step,tot:S.x4(E)};}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
for(const P of [
  {tol:1.2,htol:0.35,slowAt:1.5,vmax:0.58,vmin:0.2,ky:6,dvy:6,kh:6,dvh:5,ka:6,dva:6},
  {tol:1.0,htol:0.3,slowAt:2.0,vmax:0.58,vmin:0.15,ky:9,dvy:7,kh:9,dvh:6,ka:9,dva:7},
  {tol:1.3,htol:0.38,slowAt:1.2,vmax:0.58,vmin:0.25,ky:5,dvy:7,kh:5,dvh:6,ka:5,dva:7},
  {tol:0.8,htol:0.3,slowAt:2.5,vmax:0.5,vmin:0.15,ky:7,dvy:6,kh:7,dvh:5,ka:7,dva:6},
]){let W=0,fs=[],gg=0;for(const s of seeds){const r=rollout(P,s);W+=r.won?1:0;gg+=r.g;if(r.g>=r.tot)fs.push(r.step);}
  console.log(`tol=${P.tol} slowAt=${P.slowAt} vmax=${P.vmax} -> wins ${W}/10 avgG ${(gg/10).toFixed(0)} fin ${fs.length} avgStep ${fs.length?Math.round(fs.reduce((a,b)=>a+b)/fs.length):'-'} (${fs.length?(fs.reduce((a,b)=>a+b)/fs.length/369).toFixed(1):'-'} s/g)`);}
