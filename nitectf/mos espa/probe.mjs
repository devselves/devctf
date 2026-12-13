import { loadGame } from "./harness.mjs";
const api = await loadGame("./artifact/game.wasm");

function run(seed, policy, maxSteps = 6000) {
  const E = api.create(seed);
  let step = 0;
  while (!api.done(E) && step < maxSteps) {
    const o = api.obs(E);
    const act = policy(o, step);
    if (api.step(E, act[0], act[1], act[2], act[3])) break;
    step++;
  }
  return { won: api.won(E), gates: api.gates(E), total: api.total(E), steps: step };
}

const seeds = [1, 2, 3, 7, 42, 99, 12345, 2026];
// candidate controllers using guessed gate-relative indices
const policies = {
  zero: () => [0, 0, 0, 0],
  thrust: () => [1, 0, 0, 0],
  // steer turn toward i9 (gate y), strafe too
  "turn_i9": (o) => [1, 0, Math.max(-1, Math.min(1, 5 * o[9])), 0],
  "turn_-i9": (o) => [1, 0, Math.max(-1, Math.min(1, -5 * o[9])), 0],
  "strafe_i9": (o) => [1, Math.max(-1, Math.min(1, 5 * o[9])), 0, 0],
  "strafe_-i9": (o) => [1, Math.max(-1, Math.min(1, -5 * o[9])), 0, 0],
  // steer toward i1 (lateral?) and alt toward i16
  "multi": (o) => [1, clamp(-4 * o[1]), clamp(4 * o[9]), clamp(4 * o[16])],
};
function clamp(x){return Math.max(-1,Math.min(1,x));}

for (const [name, p] of Object.entries(policies)) {
  let w = 0, g = 0;
  for (const s of seeds) { const r = run(s, p); w += r.won ? 1 : 0; g += r.gates; }
  console.log(name.padEnd(12), "wins", w + "/" + seeds.length, "avgGates", (g / seeds.length).toFixed(1));
}
