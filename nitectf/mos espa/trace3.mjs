import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const {instance}=await WebAssembly.instantiate(bytes,imports);const S=instance.exports;
const clamp=x=>Math.max(-1,Math.min(1,x));
function truth(){cap={gates:[],drones:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0);const gT=cap.gates.find(g=>g.flag===1);
  cap={gates:[],drones:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0);const gS=cap.gates.find(g=>g.flag===1);cap=null;
  return {dT,gT,dS,gS};}
const E=S.x5(2,0);
let step=0,ppx=0,ppy=0,ppa=2,lastG=0,stuckFrom=null;
while(!(S.xb(E)!==0)&&step<15000){
  const t=truth();const g=S.xc(E);
  let a=[1,0,0,0];
  if(t.dT&&t.dS){const vx=t.dT.x-ppx,vy=t.dT.y-ppy,va=t.dS.y-ppa;ppx=t.dT.x;ppy=t.dT.y;ppa=t.dS.y;
    const gx=t.gT?t.gT.x:t.dT.x+8,gy=t.gT?t.gT.y:t.dT.y,ga=t.gS?t.gS.y:t.dS.y;
    a=[clamp(0.6*(gx-t.dT.x)-3*vx),clamp(3*(gy-t.dT.y)-4*vy),0,clamp(3*(ga-t.dS.y)-4*va)];}
  if(g!==lastG){lastG=g;stuckFrom=step;}
  // detect stall: once past gate 35, print detail each step
  if(g>=39&&step%1===0&&step-(stuckFrom||0)<3 || (g>=40 && [0,2,5,20,100].includes(step-(stuckFrom||step)))){
    const gx=t.gT?t.gT.x.toFixed(1):'-',gy=t.gT?t.gT.y.toFixed(2):'-',ga=t.gS?t.gS.y.toFixed(2):'-';
    console.log(`step${step} g=${g} me=(${t.dT.x.toFixed(2)},${t.dT.y.toFixed(2)},alt${t.dS.y.toFixed(2)}) gate=(${gx},${gy},alt${ga}) act=[${a.map(x=>x.toFixed(2))}]`);
  }
  if(S.x8(E,...a))break;step++;
}
console.log("final gates",S.xc(E),"step",step);
