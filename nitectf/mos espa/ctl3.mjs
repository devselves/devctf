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

async function evalCtl(P,seeds,trace){
  let wins=0,tot=0,fin=0,sumStep=0;
  for(const s of seeds){const S=await fresh();const E=S.x5(s,0);let step=0;
    let ppx=0,ppy=0,ppa=2;
    while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);
      let a;
      if(!t)a=[1,0,0,0];
      else{const vx=t.px-ppx,vy=t.py-ppy,va=t.pa-ppa;
        ppx=t.px;ppy=t.py;ppa=t.pa;
        const dx=t.gx-t.px,dy=t.gy-t.py,da=t.ga-t.pa;
        a=[clamp(P.px*dx-P.dvx*vx), clamp(P.py*dy-P.dvy*vy), 0, clamp(P.pa*da-P.dva*va)];}
      if(S.x8(E,...a))break;step++;}
    const g=S.xc(E);wins+=S.xd(E)!==0?1:0;tot+=g;if(g>=S.x4(E))fin++;sumStep+=step;
    if(trace)console.log(`  seed ${s}: gates ${g} step ${step} won ${S.xd(E)}`);}
  return {wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,avgStep:(sumStep/seeds.length).toFixed(0)};
}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
const grid=[
 {px:0.6,dvx:3,py:3,dvy:4,pa:3,dva:4},
 {px:1.0,dvx:4,py:5,dvy:6,pa:5,dva:6},
 {px:0.8,dvx:5,py:4,dvy:8,pa:4,dva:8},
 {px:1.5,dvx:5,py:8,dvy:8,pa:8,dva:8},
 {px:0.5,dvx:6,py:6,dvy:10,pa:6,dva:10},
];
let best=null;
for(const P of grid){const r=await evalCtl(P,seeds);
  console.log(JSON.stringify(P),"->",`wins ${r.wins} fin ${r.fin} avgGates ${r.avgGates} avgStep ${r.avgStep}`);
  if(!best||+r.avgGates>+best.r.avgGates)best={P,r};}
console.log("\nBEST:",JSON.stringify(best.P));
await evalCtl(best.P,seeds,true);
