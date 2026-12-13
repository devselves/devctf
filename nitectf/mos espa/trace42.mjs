import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(x,y,r){cap&&cap.jam.push({x,y,r});},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const {instance}=await WebAssembly.instantiate(bytes,imports);const S=instance.exports;
const clamp=x=>Math.max(-1,Math.min(1,x));
function truth(){cap={gates:[],drones:[],jam:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0);const gT=cap.gates.find(g=>g.flag===1);const jam=cap.jam.slice();
  cap={gates:[],drones:[],jam:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0);const gS=cap.gates.find(g=>g.flag===1);cap=null;
  return {dT,gT,dS,gS,jam};}
const E=S.x5(42,0);
let step=0,ppx=0,ppy=0,ppa=2;
while(!(S.xb(E)!==0)&&step<200){
  const t=truth();const g=S.xc(E);
  let a=[1,0,0,0];
  if(t.dT&&t.dS){const vx=t.dT.x-ppx,vy=t.dT.y-ppy,va=t.dS.y-ppa;ppx=t.dT.x;ppy=t.dT.y;ppa=t.dS.y;
    const gx=t.gT?t.gT.x:t.dT.x+8,gy=t.gT?t.gT.y:t.dT.y,ga=t.gS?t.gS.y:t.dS.y;
    const dx=gx-t.dT.x;let Vt=Math.min(0.5,Math.max(0.08,0.06*dx));
    a=[clamp(4*(Vt-vx)),clamp(6*(gy-t.dT.y)-6*vy),0,clamp(6*(ga-t.dS.y)-6*va)];}
  if([0,5,10,15,20,25,30,40,50].includes(step)){
    const gx=t.gT?t.gT.x.toFixed(1):'-',gy=t.gT?t.gT.y.toFixed(2):'-',ga=t.gS?t.gS.y.toFixed(2):'-';
    const nearjam=t.jam.filter(j=>Math.abs(j.x-t.dT.x)<6).map(j=>`(${j.x.toFixed(0)},${j.y.toFixed(1)})`).join("");
    console.log(`s${step} g=${g} me=(${t.dT.x.toFixed(2)},${t.dT.y.toFixed(2)},alt${t.dS.y.toFixed(2)}) gate=(${gx},${gy},alt${ga}) act=[${a.map(x=>x.toFixed(2))}] jam~${nearjam}`);
  }
  if(S.x8(E,...a))break;step++;
}
console.log("gates",S.xc(E),"step",step,"done",S.xb(E));
