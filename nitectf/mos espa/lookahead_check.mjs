import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
const S=new WebAssembly.Instance(mod,imports).exports;
const E=S.x5(7,0);
// step a bit then inspect visible gates
for(let k=0;k<200;k++)S.x8(E,0.3,0,0,0);
cap={gates:[],drones:[]};S.xe(E);const topGates=cap.gates.slice();
cap={gates:[],drones:[]};S.xf(E);const sideGates=cap.gates.slice();cap=null;
console.log("TOP view visible gates:",topGates.length);
topGates.slice(0,8).forEach((g,i)=>console.log(`  [${i}] x=${g.x.toFixed(2)} y=${g.y.toFixed(2)} r=${g.r.toFixed(2)} h=${g.h.toFixed(3)} flag=${g.flag}`));
console.log("SIDE view visible gates:",sideGates.length);
sideGates.slice(0,8).forEach((g,i)=>console.log(`  [${i}] x=${g.x.toFixed(2)} alt=${g.y.toFixed(2)} flag=${g.flag}`));
console.log("my gates passed:",S.xc(E));
