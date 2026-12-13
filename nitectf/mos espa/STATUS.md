# mos espa — SOLVED (niteCTF drone-race RL)

## RESULT
Obs-only MLP policy (`policy.bin`, DRONEPOL) wins **60/60 (100%)** on the live round-60 sim,
verified by loading from the serialized .bin itself. Judge needs 16/20. Deliverable ready to upload.

Pipeline (all on ipanlinux per the run-rule):
  bot-law teacher (reversed from WASM func32, CEM-tuned) → wins 50/50 @ 17.1 s/gate
  → behavior-clone + DAgger into 128-128-128-4 tanh MLP → obs-only 60/60
  → serialize DRONEPOL .bin stamped with the LIVE round_id.
Policy is round-agnostic (transfer round54→60 = 100%); only the round_id header must match the live round.
Re-stamp anytime with `node make_bin.mjs` (fetches /api/round, writes policy.bin).

---
# (history below)
# mos espa — status (niteCTF drone-race RL)

## Challenge
Upload a `.bin` neural-net policy. Judge runs it on 20 hidden seeds; **16 wins required**.
`win` = thread all 369 gates AND all 3 bots still <369 when I finish.

## FULLY REVERSED (solid, evidenced)
- **Headless WASM harness** (`harness.mjs`/inline): round-54.wasm imports only render callbacks
  (c.f0..f4), instantiable in Node. Exports: x2=obs len 32, x3=4 actions, x4=369 gates,
  x5(seed,0)=create, x8(E,thrust,strafe,turn,alt:f32)=step→err, x9=state ptr, xb=done,
  xc=my gates, xd=won, xe/xf=render top/side. Opp gate counts at E offsets 344/388/432.
- **Controls**: 4 continuous f32 in [-1,1]. Out-of-range → x8 returns ERR 1. At heading≈0 the
  axes are world-aligned (thrust=+x, strafe=+y, alt=+z). Thrust is BODY-frame (along heading);
  turn imparts angular momentum (heading not a free actuator).
- **Gate-pass rule (func 32, decompiled + empirically confirmed)**: increment iff
  `(Δy²+Δz²) ≤ r²` (r=gate radius ~1.6) **AND** `|wrap(drone_heading − gate_heading)| ≤ 0.45 rad`.
  The heading term was the key unlock — seed42 gate1 heading=0.502>0.45 was unpassable at
  heading 0, passable once turned. Most gates have |h|<0.45 (pass at heading 0).
- **obs decode** (correlation): obs[0]=g0 x-dist, obs[30]=g0 heading-diff (r0.88),
  obs[31]=g0 altitude-diff (r0.89), obs[4]=g1(next-gate) heading-diff (r-0.86), obs[9/15/16]=
  gate x geometry (r0.96). So obs cleanly carries **current + next gate** geometry+heading →
  a 2-gate-lookahead reactive policy is obs-distillable.
- **DRONEPOL v1 format** (serializer built + unit-tested, `serialize.mjs`):
  24B header `"DRONEPOL"` + version u32@8 + round_id u32@12 + FNV-1a-64(body) u64@16;
  body = 33540 LE f32 in [-64,64], layout W1[128×128],b1,W2[128×128],b2,W3[4×128],b3
  (output-rows-first); total 134184 B. tanh after EVERY layer. Input = 4 obs frames, oldest first.
  FNV verified against known vectors (""→offset, "a"→af63dc4c8601ec8c). round_id=54.

## THE WALL (not yet solved)
- I can **reliably FINISH all 369 gates** but **cannot yet WIN**.
- Bots start 86 gates ahead; first bot finishes 369 at step **6799–7766** (min–max over 30 seeds;
  10th-pct 7007, median 7403). To win robustly I must finish by **~6950 → ≤18.8 steps/gate**.
- My best hand controllers plateau at **~24–27 s/gate** (finish step ~8900–10100) → **0 wins**.
  Tried: velocity-target PD (27), predictive-miss PD (24, CEM still slowly descending),
  ring-aware minimal-steer (fails), full-throttle (fails — perpendicular axes can't align at max speed).
- Bots' effective pace ~25 s/gate WITH 25% fumble → their CLEAN pace ~19 s/gate. My PD controllers
  are ~25% less efficient than the bot policy. Matching ~19 s/gate likely needs a **trained** policy.

## PIPELINE BUILT (ready, generic — reads best_params.json)
- `predictive.mjs` — CEM over a 12-param predictive controller (best teacher so far, ~24 s/gate).
- `collect.mjs` — behavior-cloning dataset (obs_stack 4×32 + teacher action), supports DAgger.
- `train.py` — numpy MLP trainer (128-128-128-4 tanh, Adam, MSE BC).
- `evalmlp.mjs` — runs trained MLP as OBS-ONLY policy in the real sim, reports win-rate, writes .bin.
- `serialize.mjs` — DRONEPOL writer (verified).

## LIKELY PATH FORWARD
1. The intended solution is almost certainly **train the MLP** (the challenge mandates this exact
   net + gives a win-reward, seed-based judge). Hand-distilling a PD teacher caps at the teacher's
   ~24 s/gate; need better.
2. Option A: distill best teacher → MLP (validate obs-only + .bin round-trip end to end), then
   **ES/CMA fine-tune the MLP weights directly on finish-speed/win reward** from a competent init.
3. Option B: direct deep-RL (PPO) on the MLP policy — bigger effort, uncertain.
4. Upload is done by the USER with their CTFd token (POST /api/uploads, X-Round-Id). I do not log in.

## WIN THRESHOLD MATH
finish_step < bot_first_finish. Bots: min 6799, 10th% 7007, median 7403. For 16/20:
target finish ≤ ~6950 (≤18.8 s/gate). Margin matters — bot finish varies per seed.
