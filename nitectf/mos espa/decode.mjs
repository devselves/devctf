import { loadGame } from "./harness.mjs";
const api = await loadGame("./artifact/game.wasm");
console.log("round", api.roundId, "OBS", api.OBS, "ACT", api.ACT);

function run(seed, policy, dump = []) {
  const E = api.create(seed);
  console.log("total gates", api.total(E));
  let step = 0;
  const rows = [];
  while (!api.done(E) && step < 4000) {
    const o = Float32Array.from(api.obs(E));
    if (dump.includes(step)) rows.push([step, api.gates(E), Array.from(o).map(x => +x.toFixed(3))]);
    const [a, b, c, d] = policy(o, step, E);
    const err = api.step(E, a, b, c, d);
    if (err) { console.log("err", err, "step", step); break; }
    step++;
  }
  console.log("END seed", seed, "won", api.won(E), "gates", api.gates(E), "/", api.total(E), "steps", step, "xa", api.xa(E).toFixed(3));
  return rows;
}

// constant forward thrust, no steering
const rows = run(12345, () => [1, 0, 0, 0], [0, 1, 2, 5, 20, 50, 100]);
for (const [s, g, o] of rows) {
  console.log(`step=${s} gates=${g}`);
  // print as index:value groups of 8
  for (let i = 0; i < o.length; i += 8) console.log("  [" + String(i).padStart(2) + "] " + o.slice(i, i + 8).map(v => String(v).padStart(8)).join(" "));
}
