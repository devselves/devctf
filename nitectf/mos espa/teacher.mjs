import { readFileSync } from "node:fs";
const bytes = readFileSync("./artifact/game.wasm");
let cap = null;
const imports = { c: {
  f0() {}, f4() {}, f3() {},
  f1(x, y, r, h, flag) { cap && cap.gates.push({ x, y, r, h, flag }); },
  f2(x, y, h, dist, id) { cap && cap.drones.push({ id, x, y, h, dist }); },
} };
const mod = await WebAssembly.compile(bytes);
async function fresh() { const { exports } = await WebAssembly.instantiate(mod, imports); return exports; }
function truth(S, E) {
  cap = { gates: [], drones: [] }; S.xe(E);
  const dTop = cap.drones.find(d => d.id === 0); const gTop = cap.gates.find(g => g.flag === 1) || cap.gates[0];
  cap = { gates: [], drones: [] }; S.xf(E);
  const dSide = cap.drones.find(d => d.id === 0); const gSide = cap.gates.find(g => g.flag === 1) || cap.gates[0];
  cap = null;
  if (!dTop || !dSide) return null;
  return {
    px: dTop.x, py: dTop.y, pa: dSide.y, ph: dTop.h,
    gx: gTop ? gTop.x : dTop.x + 8, gy: gTop ? gTop.y : dTop.y, ga: gSide ? gSide.y : dSide.y, gr: gTop ? gTop.r : 1.6,
    haveGate: !!gTop,
  };
}
const clamp = x => Math.max(-1, Math.min(1, x));

function teacher(t, Kx, Ky, Ka) {
  // home onto gate center in x (thrust, can reverse), y (strafe), altitude (alt)
  if (!t.haveGate) return [1, 0, 0, 0];
  const dx = t.gx - t.px, dy = t.gy - t.py, da = t.ga - t.pa;
  return [clamp(Kx * dx), clamp(Ky * dy), 0, clamp(Ka * da)];
}

async function evalGains(Kx, Ky, Ka, seeds) {
  let wins = 0, totGates = 0, finishes = 0;
  for (const s of seeds) {
    const S = await fresh();
    const E = S.x5(s, 0);
    let step = 0;
    while (!(S.xb(E) !== 0) && step < 20000) {
      const t = truth(S, E);
      const [a, b, c, d] = t ? teacher(t, Kx, Ky, Ka) : [1, 0, 0, 0];
      if (S.x8(E, a, b, c, d)) break;
      step++;
    }
    const won = S.xd(E) !== 0, g = S.xc(E), tot = S.x4(E);
    wins += won ? 1 : 0; totGates += g; if (g >= tot) finishes++;
  }
  return { Kx, Ky, Ka, wins, n: seeds.length, avgGates: (totGates / seeds.length).toFixed(1), finishes };
}

const seeds = [1, 2, 3, 7, 42, 99, 123, 777, 2026, 31337];
for (const Kx of [0.3, 0.6, 1.0]) for (const Ky of [2, 4]) for (const Ka of [2, 4]) {
  const r = await evalGains(Kx, Ky, Ka, seeds);
  console.log(`Kx=${r.Kx} Ky=${r.Ky} Ka=${r.Ka}  wins ${r.wins}/${r.n}  finishes ${r.finishes}  avgGates ${r.avgGates}`);
}
