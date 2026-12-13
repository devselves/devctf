import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
const S=new WebAssembly.Instance(mod,imports).exports;
const wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a;};
function truth(E){cap={gates:[],drones:[]};S.xe(E);let dT,gT;for(const d of cap.drones)if(d.id===0)dT=d;for(const g of cap.gates)if(g.flag===1){gT=g;break;}
  cap={gates:[],drones:[]};S.xf(E);let dS,gS;for(const d of cap.drones)if(d.id===0)dS=d;for(const g of cap.gates)if(g.flag===1){gS=g;break;}cap=null;
  return {px:dT.x,py:dT.y,pz:dS.y,phead:dT.h, gx:gT?gT.x:0,gy:gT?gT.y:0,gz:gS?gS.y:0,gh:gT?gT.h:0};}
const nObs=S.x2(); const memF=()=>new Float32Array(S.memory.buffer);
const E=S.x5(7,0);
const rows=[];
let step=0;
while(!(S.xb(E)!==0)&&step<400){
  const t=truth(E);
  const ptr=S.x9(E); const F=memF(); const obs=Array.from(F.subarray(ptr>>2, (ptr>>2)+nObs));
  // simple heading controller to move through gates
  const dh=wrap(t.gh-t.phead),dy=t.gy-t.py,dz=t.gz-t.pz;
  const a=[0.3, Math.max(-1,Math.min(1,3*dy)), Math.max(-1,Math.min(1,3*dh)), Math.max(-1,Math.min(1,3*dz))];
  rows.push({obs, gh:t.gh, dh:dh, phead:t.phead, dy, dz, gxrel:t.gx-t.px});
  if(S.x8(E,a[0],a[1],a[2],a[3]))break;step++;
}
// correlate each obs[i] with targets
function corr(a,b){const n=a.length;const ma=a.reduce((s,x)=>s+x,0)/n,mb=b.reduce((s,x)=>s+x,0)/n;
  let num=0,da=0,db=0;for(let i=0;i<n;i++){num+=(a[i]-ma)*(b[i]-mb);da+=(a[i]-ma)**2;db+=(b[i]-mb)**2;}
  return da*db===0?0:num/Math.sqrt(da*db);}
const targets={gh:rows.map(r=>r.gh),dh:rows.map(r=>r.dh),phead:rows.map(r=>r.phead),dy:rows.map(r=>r.dy),dz:rows.map(r=>r.dz),gxrel:rows.map(r=>r.gxrel)};
console.log("n samples",rows.length,"obs len",nObs);
for(const i of Array.from({length:nObs},(_,k)=>k)){
  const col=rows.map(r=>r.obs[i]);
  const best=Object.entries(targets).map(([k,v])=>[k,corr(col,v)]).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]))[0];
  const rng=[Math.min(...col),Math.max(...col)];
  if(Math.abs(best[1])>0.6||i<4)console.log(`obs[${i}] range[${rng[0].toFixed(2)},${rng[1].toFixed(2)}] ~ ${best[0]} r=${best[1].toFixed(2)}`);
}
console.log("\nHEADING presence: max |corr| with dh (gate-heading-minus-drone):",
  Math.max(...Array.from({length:nObs},(_,i)=>Math.abs(corr(rows.map(r=>r.obs[i]),targets.dh)))).toFixed(3));
console.log("max |corr| with gh (abs gate heading):",
  Math.max(...Array.from({length:nObs},(_,i)=>Math.abs(corr(rows.map(r=>r.obs[i]),targets.gh)))).toFixed(3));
