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
function scene(S,E){cap={gates:[],drones:[]};S.xe(E);const tg=cap.gates.slice();let dT;for(const d of cap.drones)if(d.id===0)dT=d;
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates.slice();let dS;for(const d of cap.drones)if(d.id===0)dS=d;cap=null;
  if(!dT||!dS)return null;
  const arr=tg.map((g,i)=>({x:g.x,y:g.y,h:g.h,z:sg[i]?sg[i].y:dS.y})).filter(g=>g.x>dT.x-1.0).sort((a,b)=>a.x-b.x);
  return {px:dT.x,py:dT.y,pz:dS.y,ph:dT.h,g0:arr[0],g1:arr[1]};}
const P={vmax:0.55,vmin:0.18,missMarg:2.2,ky:5,dvy:5,lead:2,kh:5,dvh:4,leadH:1.5,ka:5,dva:5,blend:0.5};
function pol(sc,st){ if(!sc||!sc.g0)return[1,0,0,0];
  const vy=sc.py-st.ppy,vz=sc.pz-st.ppz,vh=sc.ph-st.pph,vx=sc.px-st.ppx;
  st.ppy=sc.py;st.ppz=sc.pz;st.pph=sc.ph;st.ppx=sc.px;
  const g0=sc.g0,dx=Math.max(0.3,g0.x-sc.px),vxe=Math.max(0.03,vx),tg=dx/vxe;
  const pyG=sc.py+vy*tg,pzG=sc.pz+vz*tg,phG=sc.ph+vh*tg;
  const missY=g0.y-pyG,missZ=g0.z-pzG,missH=wrap(g0.h-phG);
  const predMiss=Math.abs(missY)+Math.abs(missZ)+1.5*Math.abs(missH);
  let Vt=predMiss<P.missMarg?P.vmax:P.vmin;
  const g1=sc.g1||g0,cf=Math.max(0,Math.min(1,(1.5-(g0.x-sc.px))/1.5)),w=P.blend*cf;
  const tgtY=g0.y*(1-w)+g1.y*w,tgtZ=g0.z*(1-w)+g1.z*w,tgtH=g0.h*(1-w)+g1.h*w;
  return [clamp(4*(Vt-vx)),clamp(P.ky*(tgtY-sc.py)-P.dvy*vy+P.lead*missY),clamp(P.kh*wrap(tgtH-sc.ph)-P.dvh*vh+P.leadH*missH),clamp(P.ka*(tgtZ-sc.pz)-P.dva*vz+P.lead*missZ)];}
const t0=Date.now();
for(const seed of [1,2,3,7,42]){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppx:0,ppy:0,ppz:2,pph:0};
  while(!(S.xb(E)!==0)&&step<12000){const sc=scene(S,E);const a=pol(sc,st);if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  console.log(`seed ${seed}: gates ${S.xc(E)}/${S.x4(E)} step ${step} won ${S.xd(E)} (${(step/Math.max(1,S.xc(E))).toFixed(1)} s/gate)`);}
console.log("elapsed",((Date.now()-t0)/1000).toFixed(1),"s for 5 rollouts");
