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
  let wins=0,tot=0,fin=0,sumStep=0;const per=[];
  for(const s of seeds){const S=await fresh();const E=S.x5(s,0);let step=0;let ppx=0,ppy=0,ppa=2;
    while(!(S.xb(E)!==0)&&step<20000){const t=truth(S,E);let a;
      if(!t)a=[1,0,0,0];
      else{const vx=t.px-ppx,vy=t.py-ppy,va=t.pa-ppa;ppx=t.px;ppy=t.py;ppa=t.pa;
        const dy=t.gy-t.py,da=t.ga-t.pa;
        a=[clamp(P.ks*(P.vdes-vx)), clamp(P.ky*dy-P.dvy*vy), 0, clamp(P.ka*da-P.dva*va)];}
      if(S.x8(E,...a))break;step++;}
    const g=S.xc(E);wins+=S.xd(E)!==0?1:0;tot+=g;if(g>=S.x4(E))fin++;sumStep+=step;per.push(g);}
  return {wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,avgStep:(sumStep/seeds.length).toFixed(0),per};
}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
const grid=[
 {vdes:0.3,ks:4,ky:4,dvy:5,ka:4,dva:5},
 {vdes:0.4,ks:4,ky:5,dvy:6,ka:5,dva:6},
 {vdes:0.5,ks:5,ky:6,dvy:6,ka:6,dva:6},
 {vdes:0.4,ks:6,ky:8,dvy:8,ka:8,dva:8},
 {vdes:0.35,ks:5,ky:6,dvy:8,ka:6,dva:8},
 {vdes:0.6,ks:6,ky:8,dvy:8,ka:8,dva:8},
];
let best=null;
for(const P of grid){const r=await evalCtl(P,seeds);
  console.log(JSON.stringify(P),"->",`wins ${r.wins}/${r.n} fin ${r.fin} avgGates ${r.avgGates} avgStep ${r.avgStep} per[${r.per}]`);
  if(!best||r.wins>best.r.wins||(r.wins===best.r.wins&&+r.avgGates>+best.r.avgGates))best={P,r};}
console.log("BEST",JSON.stringify(best.P),best.r.wins,"wins");
