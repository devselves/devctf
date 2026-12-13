// Headless harness for the mos espa round WASM. Stubs render imports; wraps the sim.
import { readFileSync } from "node:fs";

export async function loadGame(wasmPath) {
  const bytes = readFileSync(wasmPath);
  const imports = { c: { f0() {}, f1() {}, f2() {}, f3() {}, f4() {} } };
  const { instance } = await WebAssembly.instantiate(bytes, imports);
  const S = instance.exports;
  if (S.x0() !== 3) throw new Error("bad version " + S.x0());
  const OBS = S.x2();      // per-frame obs floats (32)
  const ACT = S.x3();      // action dim (4)
  const GATES = (E) => S.x4(E);
  const api = {
    S, OBS, ACT,
    roundId: S.x1(),
    create: (seed) => S.x5(seed >>> 0, 0),
    reset: (E, seed) => S.x7(E, seed >>> 0, 0),
    step: (E, a, b, c, d) => S.x8(E, a, b, c, d),   // f32 actions
    obs: (E) => new Float32Array(S.memory.buffer, S.x9(E), OBS),
    done: (E) => S.xb(E) !== 0,
    gates: (E) => S.xc(E),
    won: (E) => S.xd(E) !== 0,
    total: (E) => GATES(E),
    xa: (E) => S.xa(E),
  };
  return api;
}

// Run one episode with policy(obsStack:Float32Array[128], E, api) -> [a,b,c,d]
export function rollout(api, E, policy, maxSteps = 4000) {
  const { OBS } = api;
  // frame stack of 4, oldest first
  const stack = [new Float32Array(OBS), new Float32Array(OBS), new Float32Array(OBS), new Float32Array(OBS)];
  const input = new Float32Array(OBS * 4);
  let steps = 0;
  while (!api.done(E) && steps < maxSteps) {
    const o = api.obs(E);
    stack.shift();
    stack.push(Float32Array.from(o));
    for (let i = 0; i < 4; i++) input.set(stack[i], i * OBS);
    const [a, b, c, d] = policy(input, E, api);
    const err = api.step(E, a, b, c, d);
    if (err !== 0) return { err, won: false, gates: api.gates(E), steps };
    steps++;
  }
  return { err: 0, won: api.won(E), gates: api.gates(E), steps, total: api.total(E) };
}
