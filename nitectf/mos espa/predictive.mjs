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
// scene: current gate g0 + next gate g1 (sorted by x ahead)
function scene(S,E){cap={gates:[],drones:[]};S.xe(E);const tg=cap.gates.slice();let dT;for(const d of cap.drones)if(d.id===0)dT=d;
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates.slice();let dS;for(const d of cap.drones)if(d.id===0)dS=d;cap=null;
  if(!dT||!dS)return null;
  // pair top/side by index, keep gates ahead of (or at) drone x, sorted
  const arr=tg.map((g,i)=>({x:g.x,y:g.y,h:g.h,z:sg[i]?sg[i].y:dS.y,flag:g.flag})).filter(g=>g.x>dT.x-1.0).sort((a,b)=>a.x-b.x);
  return {px:dT.x,py:dT.y,pz:dS.y,ph:dT.h,g0:arr[0],g1:arr[1]};}
const NAMES=["vmax","vmin","missMarg","ky","dvy","lead","kh","dvh","leadH","ka","dva","blend"];
function mk(p){const P={};NAMES.forEach((n,i)=>P[n]=p[i]);
  return function(sc,st){ if(!sc||!sc.g0){st.ppy=sc?sc.py:0;st.ppz=sc?sc.pz:2;st.pph=sc?sc.ph:0; return [1,0,0,0];}
    const vy=sc.py-st.ppy, vz=sc.pz-st.ppz, vh=sc.ph-st.pph, vx=sc.px-st.ppx;
    st.ppy=sc.py;st.ppz=sc.pz;st.pph=sc.ph;st.ppx=sc.px;
    const g0=sc.g0;
    const dx=Math.max(0.3, g0.x-sc.px);
    const vxe=Math.max(0.03, vx);
    const tg=dx/vxe;                        // steps to reach gate plane
    // predicted state at plane (heading has momentum; approximate with current vh)
    const pyG=sc.py+vy*tg, pzG=sc.pz+vz*tg, phG=sc.ph+vh*tg;
    const missY=g0.y-pyG, missZ=g0.z-pzG, missH=wrap(g0.h-phG);
    const predMiss=Math.abs(missY)+Math.abs(missZ)+1.5*Math.abs(missH);
    // forward speed: full unless predicted to miss the ring/heading
    let Vt = predMiss < P.missMarg ? P.vmax : P.vmin;
    // lookahead blend target for perpendicular axes: mostly g0, bias toward g1 when close to g0
    const g1=sc.g1||g0;
    const closeFrac=Math.max(0,Math.min(1,(1.5-(g0.x-sc.px))/1.5)); // near plane -> look to g1
    const w=P.blend*closeFrac;
    const tgtY=g0.y*(1-w)+g1.y*w, tgtZ=g0.z*(1-w)+g1.z*w, tgtH=g0.h*(1-w)+g1.h*w;
    // lead PD: drive predicted-miss to zero (predictive), plus small direct term
    const uy = P.ky*(tgtY-sc.py) - P.dvy*vy + P.lead*missY;
    const uz = P.ka*(tgtZ-sc.pz) - P.dva*vz + P.lead*missZ;
    const uh = P.kh*wrap(tgtH-sc.ph) - P.dvh*vh + P.leadH*missH;
    const thr = clamp(4*(Vt - vx));
    return [thr, clamp(uy), clamp(uh), clamp(uz)];};}
function rollout(P,seed,maxStep=12000){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppx:0,ppy:0,ppz:2,pph:0};const pol=mk(P);
  while(!(S.xb(E)!==0)&&step<maxStep){const sc=scene(S,E);const a=pol(sc,st);if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  return {gates:S.xc(E),won:S.xd(E)!==0,step,total:S.x4(E)};}
function scoreRun(r){ if(r.won) return 30000+(12000-r.step); if(r.gates>=r.total) return 12000+(12000-r.step); return r.gates*10; }
function fitness(p,seeds){let s=0;for(const sd of seeds){s+=scoreRun(rollout(p,sd));}return s/seeds.length;}
// CEM
// seeded from the it14 result; widen missMarg (tolerate more miss before slowing, bot-like) & raise vmin
let mean=[0.58,0.30,3.5, 6,6,2, 6,5,1.5, 6,6, 0.4];
let std =[0.08,0.12,1.5, 3,3,2, 3,3,1.5, 3,3, 0.3];
const LO=[0.45,0.1,1.0, 1,1,0, 1,1,0, 1,1, 0];
const HI=[0.6,0.55,7, 14,12,8, 14,12,8, 14,12, 1];
const POP=30,ELITE=7,ITERS=parseInt(process.argv[2]||"18");
const allSeeds=Array.from({length:50},(_,i)=>i*11+3);
function randn(){let u=0,v=0;while(!u)u=Math.random();while(!v)v=Math.random();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);}
for(let it=0;it<ITERS;it++){
  const seeds=[];for(let k=0;k<6;k++)seeds.push(allSeeds[(it*6+k)%allSeeds.length]);
  const pop=[];for(let i=0;i<POP;i++)pop.push(mean.map((m,j)=>Math.min(HI[j],Math.max(LO[j],m+std[j]*randn()))));
  pop.push(mean.slice());
  const scored=pop.map(p=>({p,f:fitness(p,seeds)})).sort((a,b)=>b.f-a.f);
  const elite=scored.slice(0,ELITE);
  mean=mean.map((_,j)=>elite.reduce((s,e)=>s+e.p[j],0)/ELITE);
  std=std.map((_,j)=>{const m=mean[j];return Math.max(0.02,Math.sqrt(elite.reduce((s,e)=>s+(e.p[j]-m)**2,0)/ELITE)*0.9+0.01);});
  const val=[5,17,31,53,97,151,211,307,401,499];
  let vw=0,vf=0,steps=[];for(const s of val){const r=rollout(mean,s);if(r.won)vw++;if(r.gates>=r.total){vf++;steps.push(r.step);}}
  const avgStep=steps.length?Math.round(steps.reduce((a,b)=>a+b,0)/steps.length):0;
  console.log(`it${it} best=${scored[0].f.toFixed(0)} val wins=${vw}/10 fin=${vf} avgFinStep=${avgStep} (${(avgStep/369).toFixed(1)} s/gate)`);
}
console.log("FINAL mean:",JSON.stringify(mean.map(x=>+x.toFixed(4))));
const test=Array.from({length:30},(_,i)=>i*13+5);let W=0,F=0,ss=[];
for(const s of test){const r=rollout(mean,s);if(r.won)W++;if(r.gates>=r.total){F++;ss.push(r.step);}}
console.log(`FINAL test: wins ${W}/30 finishes ${F}/30 avgFinStep ${ss.length?Math.round(ss.reduce((a,b)=>a+b,0)/ss.length):0}`);
import { writeFileSync } from "node:fs";
writeFileSync("./best_params.json",JSON.stringify({NAMES,mean}));
