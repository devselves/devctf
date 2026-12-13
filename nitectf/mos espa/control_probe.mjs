import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap = null;
const imports = { c: {
  f0() {}, f4() {},
  f1(x, y, r, h, flag) { cap && cap.gates.push({ x, y, r, h, flag }); },
  f2(x, y, h, dist, id) { cap && cap.drones.push({ id, x, y, h, dist }); },
  f3(x, y, r) {},
} };

async function fresh() {
  const { instance } = await WebAssembly.instantiate(bytes, imports);
  const S = instance.exports;
  return S;
}
function playerTop(S, E) { cap = { gates: [], drones: [] }; S.xe(E); const d = cap.drones.find(d => d.id === 0); const gate = cap.gates.find(g => g.flag === 1) || cap.gates[0]; cap = null; return { d, gate }; }
function playerSide(S, E) { cap = { gates: [], drones: [] }; S.xf(E); const d = cap.drones.find(d => d.id === 0); const gate = cap.gates.find(g => g.flag === 1) || cap.gates[0]; cap = null; return { d, gate }; }

// 1. control -> effect mapping: from fresh state apply one axis for 5 steps
const axes = [[1,0,0,0,"thrust+"],[0,1,0,0,"strafe+"],[0,0,1,0,"turn+"],[0,0,0,1,"alt+"],[5,0,0,0,"thrust+5(range)"],[0,0,0,-1,"alt-"]];
for (const [a,b,c,d,name] of axes) {
  const S = await fresh();
  const E = S.x5(777, 0);
  const t0 = playerTop(S, E), s0 = playerSide(S, E);
  let err = 0;
  for (let i=0;i<5;i++){ const e = S.x8(E,a,b,c,d); if(e){err=e;break;} }
  const t1 = playerTop(S, E), s1 = playerSide(S, E);
  console.log(name.padEnd(16),
    "dX", (t1.d.x-t0.d.x).toFixed(3),
    "dY(top)", (t1.d.y-t0.d.y).toFixed(3),
    "dAlt(side)", (s1.d.y-s0.d.y).toFixed(3),
    "dHead", (t1.d.h-t0.d.h).toFixed(3),
    err?("ERR "+err):"");
}

// 2. obs vs true gate geometry: does obs encode bearing/offset? dump offsets
console.log("\n-- obs vs gate geometry (seed 777, drifting) --");
{
  const S = await fresh();
  const E = S.x5(777, 0);
  for (let i=0;i<40;i++){
    if ([0,5,15,25,35].includes(i)){
      const t = playerTop(S,E), s = playerSide(S,E);
      const o = Array.from(new Float32Array(S.memory.buffer, S.x9(E), S.x2())).map(v=>+v.toFixed(3));
      const dyTop = (t.gate.y - t.d.y), dAlt = (s.gate.y - s.d.y), dx = (t.gate.x - t.d.x);
      console.log(`step${i} gate@(${t.gate.x.toFixed(1)},${t.gate.y.toFixed(2)}) player@(${t.d.x.toFixed(2)},${t.d.y.toFixed(2)},alt${s.d.y.toFixed(2)}) | dx=${dx.toFixed(2)} dyTop=${dyTop.toFixed(2)} dAlt=${dAlt.toFixed(2)}`);
      console.log("   obs:", o.join(","));
    }
    if (S.x8(E,1,0,0,0)) break;
  }
}
