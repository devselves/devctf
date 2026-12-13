import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap = null;  // capture buffer for current render pass
const imports = { c: {
  f0() {},                                   // background (view setup)
  f1(x, y, r, h, flag) { cap && cap.gates.push({ x:+x.toFixed(3), y:+y.toFixed(3), r:+r.toFixed(3), h:+h.toFixed(3), flag }); },
  f2(x, y, h, dist, id) { cap && cap.drones.push({ id, x:+x.toFixed(3), y:+y.toFixed(3), h:+h.toFixed(3), dist:+dist.toFixed(3) }); },
  f3(x, y, r) { cap && cap.jammers.push({ x:+x.toFixed(3), y:+y.toFixed(3), r:+r.toFixed(3) }); },
  f4() {},
} };
const { instance } = await WebAssembly.instantiate(bytes, imports);
const S = instance.exports;
const OBS = S.x2();
const E = S.x5(12345, 0);
function snap(step) {
  const o = Array.from(new Float32Array(S.memory.buffer, S.x9(E), OBS)).map(v => +v.toFixed(3));
  cap = { gates: [], drones: [], jammers: [] };
  S.xe(E);   // top-down render -> fills cap via f1/f2/f3
  const top = cap; cap = { gates: [], drones: [], jammers: [] };
  S.xf(E);   // side render
  const side = cap; cap = null;
  console.log(`\n== step ${step} gates=${S.xc(E)} ==`);
  console.log("OBS:", o.join(","));
  console.log("TOP drones:", JSON.stringify(top.drones));
  console.log("TOP gates (first 3):", JSON.stringify(top.gates.slice(0, 3)));
  console.log("TOP jammers (first 3):", JSON.stringify(top.jammers.slice(0, 3)));
  console.log("SIDE drones:", JSON.stringify(side.drones), "SIDE gates0:", JSON.stringify(side.gates.slice(0,2)));
}
let step = 0;
while (!(S.xb(E) !== 0) && step < 60) {
  if ([0, 1, 10, 30, 50].includes(step)) snap(step);
  S.x8(E, 1, 0, 0, 0);
  step++;
}
