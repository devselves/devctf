import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
function inst(){const i=new WebAssembly.Instance(mod,imports);return i.exports;}
const clamp=x=>Math.max(-1,Math.min(1,x));
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
function truth(S,E){cap={gates:[],drones:[]};S.xe(E);let dT,gT;for(const d of cap.drones)if(d.id===0)dT=d;for(const g of cap.gates)if(g.flag===1){gT=g;break;}
  cap={gates:[],drones:[]};S.xf(E);let dS,gS;for(const d of cap.drones)if(d.id===0)dS=d;for(const g of cap.gates)if(g.flag===1){gS=g;break;}cap=null;
  return (dT&&dS)?{px:dT.x,py:dT.y,pa:dS.y,ph:dT.h,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:dT.y,ga:gS?gS.y:dS.y,gh:gT?gT.h:0}:null;}
// param names
const NAMES=["vmax","vfloor","kv","valign","wh","ks","ky","dvy","kh","dvh","ka","dva"];
function mk(p){const P={};NAMES.forEach((n,i)=>P[n]=p[i]);
  return function(t,st){if(!t)return [1,0,0,0];
    const vx=t.px-st.ppx,vy=t.py-st.ppy,va=t.pa-st.ppa,vh=t.ph-st.pph;st.ppx=t.px;st.ppy=t.py;st.ppa=t.pa;st.pph=t.ph;
    const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa,dh=wrap(t.gh-t.ph);
    const mis=Math.abs(dy)+Math.abs(da)+P.wh*Math.abs(dh);
    let Vt=Math.min(P.vmax,Math.max(P.vfloor,P.kv*dx));Vt=Math.max(P.vfloor,Vt-P.valign*mis);
    return [clamp(P.ks*(Vt-vx)),clamp(P.ky*dy-P.dvy*vy),clamp(P.kh*dh-P.dvh*vh),clamp(P.ka*da-P.dva*va)];};}
function rollout(pol,seed,maxStep=16000){const S=inst();const E=S.x5(seed,0);let step=0;const st={ppx:0,ppy:0,ppa:2,pph:0};
  while(!(S.xb(E)!==0)&&step<maxStep){const t=truth(S,E);const a=pol(t,st);if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;}
  return {gates:S.xc(E),won:S.xd(E)!==0,total:S.x4(E),step};}
function scoreRun(r){
  // reward finishing fast (speed) and winning; dense gates when not finishing
  if(r.won) return 20000 + (16000 - r.step);          // win: + big speed bonus
  if(r.gates>=r.total) return 10000 + (16000 - r.step); // finished but too slow: push speed hard
  return r.gates;                                       // dense progress
}
function fitness(p,seeds){const pol=mk(p);let s=0,w=0;for(const sd of seeds){const r=rollout(pol,sd);s+=scoreRun(r);w+=r.won?1:0;}
  return s/seeds.length;}
// init mean = the working 207-gate controller
let mean=[0.4,0.1,0.06,0.2,3, 5,3,6, 3,5, 3,6];
let std =[0.25,0.08,0.06,0.15,2, 3,3,4, 3,4, 3,4];
const LO=[0.2,0.02,0.02,0.0,0.5, 2,1,2, 1,2, 1,2];
const HI=[1.5,0.4,0.4,0.5,6, 12,14,16, 14,12, 14,16];
const POP=28,ELITE=7,ITERS=parseInt(process.argv[2]||"20");
const allSeeds=Array.from({length:40},(_,i)=>i*7+1);
function randn(){let u=0,v=0;while(!u)u=Math.random();while(!v)v=Math.random();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);}
for(let it=0;it<ITERS;it++){
  // training seeds rotate each iter (robustness), fixed within iter for fair comparison
  const seeds=[];for(let k=0;k<6;k++)seeds.push(allSeeds[(it*6+k)%allSeeds.length]);
  const pop=[];for(let i=0;i<POP;i++){const p=mean.map((m,j)=>Math.min(HI[j],Math.max(LO[j],m+std[j]*randn())));pop.push(p);}
  pop.push(mean.slice()); // elitism: keep current mean
  const scored=pop.map(p=>({p,f:fitness(p,seeds)}));
  scored.sort((a,b)=>b.f-a.f);
  const elite=scored.slice(0,ELITE);
  mean=mean.map((_,j)=>elite.reduce((s,e)=>s+e.p[j],0)/ELITE);
  std=std.map((_,j)=>{const m=mean[j];const v=elite.reduce((s,e)=>s+(e.p[j]-m)**2,0)/ELITE;return Math.max(0.02,Math.sqrt(v)*0.9+0.01);});
  // eval mean on a held-out validation set
  const val=[3,13,29,51,101,211,307,409];
  const pol=mk(mean);let vg=0,vw=0,vf=0;for(const s of val){const r=rollout(pol,s);vg+=r.gates;vw+=r.won?1:0;if(r.gates>=r.total)vf++;}
  console.log(`it${it} best=${scored[0].f.toFixed(1)} meanVal: avgG=${(vg/val.length).toFixed(0)} wins=${vw}/${val.length} fin=${vf}`);
}
console.log("FINAL mean:",JSON.stringify(mean.map(x=>+x.toFixed(4))));
// final broad eval
const pol=mk(mean);let W=0,F=0;const testSeeds=Array.from({length:30},(_,i)=>i*13+5);
for(const s of testSeeds){const r=rollout(pol,s);if(r.won)W++;if(r.gates>=r.total)F++;}
console.log(`FINAL test: wins ${W}/${testSeeds.length} finishes ${F}/${testSeeds.length}`);
