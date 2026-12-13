import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const {instance}=await WebAssembly.instantiate(bytes,imports);const S=instance.exports;
const clamp=x=>Math.max(-1,Math.min(1,x));
function truth(){cap={gates:[],drones:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0);const gT=cap.gates.find(g=>g.flag===1);const allg=cap.gates.slice();
  cap={gates:[],drones:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0);const gS=cap.gates.find(g=>g.flag===1);cap=null;
  return {dT,gT,dS,gS,allg};}
const E=S.x5(2,0);
let step=0,lastG=0,ppx=0,ppy=0,ppa=2,gatePassSteps=[];
while(!(S.xb(E)!==0)&&step<15000){
  const t=truth();
  const g=S.xc(E);
  if(g!==lastG){gatePassSteps.push(step);lastG=g;}
  let a=[1,0,0,0];
  if(t.dT&&t.dS){const vx=t.dT.x-ppx,vy=t.dT.y-ppy,va=t.dS.y-ppa;ppx=t.dT.x;ppy=t.dT.y;ppa=t.dS.y;
    const gx=t.gT?t.gT.x:t.dT.x+8,gy=t.gT?t.gT.y:t.dT.y,ga=t.gS?t.gS.y:t.dS.y;
    a=[clamp(0.6*(gx-t.dT.x)-3*vx),clamp(3*(gy-t.dT.y)-4*vy),0,clamp(3*(ga-t.dS.y)-4*va)];}
  if([0,100,300,600,1000,2000,5000].includes(step)){
    const me=t.dT,g1=t.gT;
    console.log(`step${step} gates=${g} me=(${me.x.toFixed(1)},${me.y.toFixed(2)},a${t.dS.y.toFixed(2)}) tgt=${g1?`(${g1.x.toFixed(1)},${g1.y.toFixed(2)})`:'-'} vx=${(me.x-ppx).toFixed(3)} ngates_onscreen=${t.allg.length}`);
  }
  if(S.x8(E,...a))break;step++;
}
console.log("gates",S.xc(E),"step",step);
console.log("first 15 gate-pass steps:",gatePassSteps.slice(0,15).join(","));
if(gatePassSteps.length>2){const d=[];for(let i=1;i<gatePassSteps.length;i++)d.push(gatePassSteps[i]-gatePassSteps[i-1]);console.log("steps-between-gates:",d.slice(0,20).join(","));}
