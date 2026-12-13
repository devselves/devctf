import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const {instance}=await WebAssembly.instantiate(bytes,imports);const S=instance.exports;
function truth(S,E){cap={gates:[],drones:[]};S.xe(E);const dT=cap.drones.find(d=>d.id===0),gT=cap.gates.find(g=>g.flag===1)||cap.gates[0];
  cap={gates:[],drones:[]};S.xf(E);const dS=cap.drones.find(d=>d.id===0),gS=cap.gates.find(g=>g.flag===1)||cap.gates[0];cap=null;
  return {dT,gT,dS,gS};}
const clamp=x=>Math.max(-1,Math.min(1,x));
const E=S.x5(777,0);
let step=0,hist=[],lastG=0;
while(!(S.xb(E)!==0)&&step<400){
  const t=truth(S,E);
  const g=S.xc(E);
  const dy=t.gT?t.gT.y-t.dT.y:0, da=t.gS?t.gS.y-t.dS.y:0, dx=t.gT?t.gT.x-t.dT.x:0;
  const act=[1,clamp(4*dy),0,clamp(2*da)];
  hist.push(`s${step} g=${g} px=${t.dT.x.toFixed(2)} py=${t.dT.y.toFixed(2)} pa=${t.dS.y.toFixed(2)} | gx=${t.gT?t.gT.x.toFixed(1):'-'} gy=${t.gT?t.gT.y.toFixed(2):'-'} ga=${t.gS?t.gS.y.toFixed(2):'-'} dx=${dx.toFixed(2)} dy=${dy.toFixed(2)} da=${da.toFixed(2)} act=[${act.map(x=>x.toFixed(2))}]`);
  if(g!==lastG){console.log("** passed gate ->",g,"at step",step);lastG=g;}
  if(S.x8(E,...act))break;
  step++;
}
console.log("DONE won",S.xd(E),"gates",S.xc(E),"step",step,"xa",S.xa(E).toFixed(3));
console.log("--- last 12 steps ---");
console.log(hist.slice(-12).join("\n"));
