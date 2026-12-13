import { readFileSync, writeFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
function inst(){return new WebAssembly.Instance(mod,imports).exports;}
const clamp=(x,lo=-1,hi=1)=>Math.max(lo,Math.min(hi,x));
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
function scene(S,E){cap={gates:[],drones:[]};S.xe(E);const tg=cap.gates;let dT,gT,gi=-1;
  for(const d of cap.drones)if(d.id===0)dT=d;
  for(let i=0;i<tg.length;i++)if(tg[i].flag===1){gT=tg[i];gi=i;break;}
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates;let dS;for(const d of cap.drones)if(d.id===0)dS=d;cap=null;
  if(!dT||!dS)return null;
  return {px:dT.x,py:dT.y,pz:dS.y,ph:dT.h,g:gT?{x:gT.x,y:gT.y,h:gT.h,z:sg[gi]?sg[gi].y:dS.y}:null};}
const NAMES=["vcruise","vslow","latTol","headTol","farX","kfwd","klatT","klat","kaltT","kalt","kturnP","kturnD","vscale"];
function mk(p){const P={};NAMES.forEach((n,i)=>P[n]=p[i]);
  return function(sc,st){ if(!sc||!sc.g)return [1,0,0,0];
    const vxp=sc.px-st.ppx,vyp=sc.py-st.ppy,vzp=sc.pz-st.ppz,vhp=sc.ph-st.pph;
    st.ppx=sc.px;st.ppy=sc.py;st.ppz=sc.pz;st.pph=sc.ph;
    const ex=sc.g.x-sc.px,ey=sc.g.y-sc.py,ez=sc.g.z-sc.pz,eh=wrap(sc.g.h-sc.ph);
    const v=vxp*P.vscale,vy=vyp*P.vscale,vz=vzp*P.vscale,om=vhp*P.vscale;
    let vt; if(ex<-0.2)vt=-5; else if(Math.abs(ey)<=P.latTol)vt=(ex>=P.farX||Math.abs(eh)<=P.headTol)?P.vcruise:P.vslow; else if(ex>=P.farX)vt=P.vcruise; else vt=P.vslow;
    return [clamp(P.kfwd*(vt-v)), clamp(P.klat*(clamp(P.klatT*ey,-6,6)-vy)), clamp(P.kturnP*eh-P.kturnD*om), clamp(P.kalt*(clamp(P.kaltT*ez,-3,3)-vz))];};}
function rollout(p,seed){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppx:0,ppy:0,ppz:2,pph:0};const pol=mk(p);
  while(!(S.xb(E)!==0)&&step<10000){const sc=scene(S,E);const a=pol(sc,st);if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  return {g:S.xc(E),won:S.xd(E)!==0,step,tot:S.x4(E)};}
function score(r){ if(r.won)return 40000+(10000-r.step); if(r.g>=r.tot)return 20000+(10000-r.step); return r.g*5; }
function fit(p,seeds){let s=0;for(const sd of seeds)s+=score(rollout(p,sd));return s/seeds.length;}
let mean=[10,3,1.8,0.18,5, 0.6,1.5,0.6,2,0.8, 2,0.8, 20];
let std =[1.5,1,0.5,0.1,2, 0.2,0.5,0.2,0.6,0.3, 0.6,0.3, 4];
const LO=[8,0.5,1.0,0.1,3, 0.2,0.5,0.2,0.5,0.2, 0.5,0.1, 10];
const HI=[12,6,2.6,0.45,8, 1.5,4,1.5,5,2, 6,3, 40];
const POP=30,ELITE=7,ITERS=parseInt(process.argv[2]||"25");
const allSeeds=Array.from({length:50},(_,i)=>i*11+3);
function randn(){let u=0,v=0;while(!u)u=Math.random();while(!v)v=Math.random();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);}
for(let it=0;it<ITERS;it++){
  const seeds=[];for(let k=0;k<6;k++)seeds.push(allSeeds[(it*6+k)%allSeeds.length]);
  const pop=[];for(let i=0;i<POP;i++)pop.push(mean.map((m,j)=>Math.min(HI[j],Math.max(LO[j],m+std[j]*randn()))));
  pop.push(mean.slice());
  const scored=pop.map(p=>({p,f:fit(p,seeds)})).sort((a,b)=>b.f-a.f);
  const el=scored.slice(0,ELITE);
  mean=mean.map((_,j)=>el.reduce((s,e)=>s+e.p[j],0)/ELITE);
  std=std.map((_,j)=>{const m=mean[j];return Math.max(0.02,Math.sqrt(el.reduce((s,e)=>s+(e.p[j]-m)**2,0)/ELITE)*0.9+0.01);});
  const val=[5,17,31,53,97,151,211,307,401,499];
  let vw=0,vf=0,ssum=0;for(const s of val){const r=rollout(mean,s);if(r.won)vw++;if(r.g>=r.tot){vf++;ssum+=r.step;}}
  console.log(`it${it} best=${scored[0].f.toFixed(0)} val wins=${vw}/10 fin=${vf} avgStep=${vf?Math.round(ssum/vf):0} (${vf?(ssum/vf/369).toFixed(1):'-'} s/g)`);
}
console.log("FINAL mean:",JSON.stringify(mean.map(x=>+x.toFixed(4))));
const test=Array.from({length:30},(_,i)=>i*13+5);let W=0,F=0,ss=0;
for(const s of test){const r=rollout(mean,s);if(r.won)W++;if(r.g>=r.tot){F++;ss+=r.step;}}
console.log(`FINAL test: wins ${W}/30 finishes ${F}/30 avgStep ${F?Math.round(ss/F):0} (${F?(ss/F/369).toFixed(1):'-'} s/g)`);
writeFileSync("./botlaw_params.json",JSON.stringify({NAMES,mean}));
