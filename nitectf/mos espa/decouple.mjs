import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap=null;
const imports={c:{f0(){},f4(){},f3(){},
  f1(x,y,r,h,flag){cap&&cap.gates.push({x,y,r,h,flag});},
  f2(x,y,h,dist,id){cap&&cap.drones.push({id,x,y,h,dist});}}};
const mod=await WebAssembly.compile(bytes);
const S=new WebAssembly.Instance(mod,imports).exports;
function me(E){cap={gates:[],drones:[]};S.xe(E);let dT;for(const d of cap.drones)if(d.id===0)dT=d;
  cap={gates:[],drones:[]};S.xf(E);let dS;for(const d of cap.drones)if(d.id===0)dS=d;cap=null;
  return {x:dT.x,y:dT.y,alt:dS.y,head:dT.h};}
// TEST 1: turn in place (no thrust) -> does heading change, does position move?
let E=S.x5(7,0);
console.log("== turn in place (axis2=1, no thrust) ==");
let p0=me(E);
for(let k=0;k<20;k++)S.x8(E,0,0,1,0);
let p1=me(E);
console.log(`start head=${p0.head.toFixed(3)} pos=(${p0.x.toFixed(2)},${p0.y.toFixed(2)})`);
console.log(`after 20 turn: head=${p1.head.toFixed(3)} pos=(${p1.x.toFixed(2)},${p1.y.toFixed(2)})  dHead=${(p1.head-p0.head).toFixed(3)} moved=${(Math.hypot(p1.x-p0.x,p1.y-p0.y)).toFixed(3)}`);

// TEST 2: establish heading, then PURE thrust -> velocity direction world +x or along heading?
console.log("\n== set heading then thrust ==");
let pa=me(E);
for(let k=0;k<15;k++)S.x8(E,1,0,0,0); // pure thrust
let pb=me(E);
const velAngle=Math.atan2(pb.y-pa.y, pb.x-pa.x);
console.log(`heading=${pa.head.toFixed(3)}  thrust moved dx=${(pb.x-pa.x).toFixed(2)} dy=${(pb.y-pa.y).toFixed(2)}  velAngle=${velAngle.toFixed(3)}`);
console.log(`=> ${Math.abs(velAngle)<0.1?'WORLD-FRAME (thrust=+x regardless of heading '+pa.head.toFixed(2)+') => HEADING DECOUPLED':'velAngle~heading? '+(Math.abs(velAngle-pa.head)<0.1?'BODY-FRAME (thrust along heading)':'other')}`);

// TEST 3: render head vs internal offset16 — is render.head the yaw actuator or velocity angle?
// turn to a target heading, hold, check it stays (yaw) vs decays (velocity)
console.log("\n== heading persistence (turn then coast) ==");
let E2=S.x5(7,0);
for(let k=0;k<10;k++)S.x8(E2,0,0,1,0); // turn
let h1=me(E2).head;
for(let k=0;k<30;k++)S.x8(E2,0,0,0,0); // coast, no turn
let h2=me(E2).head;
console.log(`after turn head=${h1.toFixed(3)}, after 30 coast head=${h2.toFixed(3)} (${Math.abs(h2-h1)<0.05?'PERSISTS=yaw actuator':'decays=velocity-coupled'})`);

// BOT finish distribution across 30 seeds (fast: just thrust bots, read opp offsets)
console.log("\n== bot finish-step distribution (30 seeds) ==");
const I=()=>new Int32Array(S.memory.buffer);
function oppG(E){const i=I();const b=E>>2;return [i[b+344/4],i[b+388/4],i[b+432/4]];}
const fins=[];
for(let s=0;s<30;s++){const Es=S.x5(s*7+1,0);let step=0;let firstFin=-1;
  while(step<16000){ // drive me slowly so race runs; bots advance regardless
    if(firstFin<0){const g=oppG(Es);if(Math.max(...g)>=369){firstFin=step;break;}}
    if(S.x8(Es,0.05,0,0,0))break;step++;}
  fins.push(firstFin);}
fins.sort((a,b)=>a-b);
console.log("first-bot-finish steps sorted:",fins.join(","));
const pct=(p)=>fins[Math.floor(p*fins.length)];
console.log(`min=${fins[0]} 10th%=${pct(0.1)} median=${pct(0.5)} max=${fins[fins.length-1]}`);
console.log(`=> target finish-step (10th% - 5%): ${Math.floor(pct(0.1)*0.95)}  => steps/gate <= ${(Math.floor(pct(0.1)*0.95)/369).toFixed(1)}`);
