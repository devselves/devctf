import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
async function fresh(){const instance=await WebAssembly.instantiate(mod,imports);return instance.exports;}
function topDrones(S,E){cap={gates:[],drones:[]};S.xe(E);const d=cap.drones.slice();const g=cap.gates.find(g=>g.flag===1)||cap.gates[0];cap=null;return {d,g};}
const clamp=x=>Math.max(-1,Math.min(1,x));
// homing, report trajectory of opponents and player over time
const S=await fresh();
const E=S.x5(7,0);
let step=0;
while(!(S.xb(E)!==0)&&step<30000){
  const {d,g}=topDrones(S,E);
  const me=d.find(x=>x.id===0);
  const act=g?[clamp(0.6*(g.x-me.x)),clamp(4*(g.y-me.y)),0,0]:[1,0,0,0];
  // need altitude too -> use side
  cap={gates:[],drones:[]};S.xf(E);const sg=cap.gates.find(x=>x.flag===1)||cap.gates[0];const sm=cap.drones.find(x=>x.id===0);cap=null;
  if(sg&&sm)act[3]=clamp(2*(sg.y-sm.y));
  if([0,50,100,200,400].includes(step)||S.xb(E)){
    const opp=d.filter(x=>x.id>0).map(x=>x.x.toFixed(0)).join(",");
    console.log(`step${step} gates=${S.xc(E)} me.x=${me.x.toFixed(1)} opp.x=[${opp}] done=${S.xb(E)} won=${S.xd(E)}`);
  }
  if(S.x8(E,...act))break;
  step++;
}
const {d}=topDrones(S,E);
console.log("FINAL step",step,"gates",S.xc(E),"/",S.x4(E),"won",S.xd(E),"done",S.xb(E));
console.log("final positions:",d.map(x=>`id${x.id}:x${x.x.toFixed(0)}`).join(" "));
