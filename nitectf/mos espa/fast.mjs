import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
async function fresh(){const i=await WebAssembly.instantiate(mod,imports);return i.exports;}
const clamp=x=>Math.max(-1,Math.min(1,x));
function truth(S,E){cap={gates:[],drones:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0),gT=cap.gates.find(g=>g.flag===1)||cap.gates[0];
  cap={gates:[],drones:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0),gS=cap.gates.find(g=>g.flag===1)||cap.gates[0];cap=null;
  return (dT&&dS)?{px:dT.x,py:dT.y,pa:dS.y,gx:gT?gT.x:dT.x+8,gy:gT?gT.y:dT.y,ga:gS?gS.y:dS.y,have:!!gT}:null;}

async function evalCtl(Kp,Ky,Ka,seeds){
  let wins=0,tot=0,fin=0,sumStep=0;
  for(const s of seeds){
    const S=await fresh();const E=S.x5(s,0);let step=0;
    while(!(S.xb(E)!==0)&&step<20000){
      const t=truth(S,E);
      let act;
      if(!t||!t.have)act=[1,0,0,0];
      else{const dy=t.gy-t.py,da=t.ga-t.pa;
        act=[clamp(1-Kp*(Math.abs(dy)+Math.abs(da))),clamp(Ky*dy),0,clamp(Ka*da)];}
      if(S.x8(E,...act))break;step++;
    }
    wins+=S.xd(E)!==0?1:0;tot+=S.xc(E);if(S.xc(E)>=S.x4(E))fin++;sumStep+=step;
  }
  return {Kp,Ky,Ka,wins,n:seeds.length,avgGates:(tot/seeds.length).toFixed(0),fin,avgStep:(sumStep/seeds.length).toFixed(0)};
}
const seeds=[1,2,3,7,42,99,123,777,2026,31337];
for(const Kp of [0,0.3,0.6]) for(const Ky of [3,6]) for(const Ka of [3,6]){
  const r=await evalCtl(Kp,Ky,Ka,seeds);
  console.log(`Kp=${r.Kp} Ky=${r.Ky} Ka=${r.Ka}  wins ${r.wins}/${r.n}  fin ${r.fin}  avgGates ${r.avgGates}  avgStep ${r.avgStep}`);
}
