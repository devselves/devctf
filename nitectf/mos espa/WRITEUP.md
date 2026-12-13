# mos espa — niteCTF 2026 (misc / RL)

**Flag:** `nite{0r3g0n_duck5_l3v3l_c0m3b4ck_frfr_d9823a030ef}`

> Upload a neural-net policy (`.bin`). A judge runs it on 20 hidden seeds in a drone race
> against 3 opponent bots that start with a head start. Win 16 of 20 to pass.

Handout: a web page (`Mosespa.html` + `main.min.js`) that fetches a per-round WASM sim
(`/rounds/round-N.wasm`, SHA-256 verified) and an upload API. No model, no sim source — all
of it lives in the WASM.

---

## TL;DR

The page is only a renderer. The whole game — physics, gate rules, **and the opponent bots'
own steering law** — is in the round WASM. The winning move is not to train an RL agent from
scratch; it is to **reverse the bots' steering law out of the binary**, reimplement it
*without their 25% random fumble* (that fumble is the only reason they pace ~24 s/gate instead
of ~17), and **distill that fumble-free teacher into the mandated MLP** via behavior cloning +
DAgger. The resulting obs-only policy wins 93–100% of seeds — comfortably past 16/20.

The policy is **round-agnostic** (it's reactive, keyed on current+next gate geometry), so it
transfers across rounds untouched. The only per-round step is stamping the `.bin` header's
`round_id` to match the live round at upload time.

---

## 1. Surface map

- `main.min.js` is a renderer + uploader. `GET /api/round` → `{round_id, artifact}`;
  it downloads `artifact` (a `.wasm`), SHA-256-checks it, instantiates it, and drives it
  with **keyboard** input in the local preview. The judge (server-side) is what runs a
  *policy* instead.
- The WASM exports a tiny ABI (names minified to `x0..xf`):
  ```
  x0()            version (==3)        x2()  obs length (32 f32)
  x1()            round_id             x3()  action dim (4)
  x4(E)           total gates (369)    x5(seed,0) -> E   create
  x7(E,...)       reset                x8(E,thr,strafe,turn,alt:f32) -> err   STEP
  x9(E)           ptr to state f32[]   xb(E) done   xc(E) my gates   xd(E) won
  ```
  Actions are 4 continuous f32 in [-1,1]; an out-of-range action returns ERR.
- Opponent gate counts live at state offsets 344/388/432 (they start at [86,86,89] — the
  head start).

## 2. Reversed sim

Three facts pulled from the WASM (`game.wat` disassembly):

**Gate-pass rule** (func32): a gate counts iff
```
(dy^2 + dz^2) <= r^2            (inside the gate radius, r ~ 1.6)
AND |wrap(drone_heading - gate_heading)| <= 0.45 rad     (facing through it)
```
The heading term is the catch — you can't just fly through the ring, you must be aligned.

**Dynamics** (func29, shared by every drone):
```
omega = clamp(0.85*omega + 0.3*steer, +-2.5)
v     = clamp(0.985*v*(1 - 0.25*|turn|) + thrust, +-12)
dt    ~ 0.05
```
Thrust is body-frame; turn carries angular momentum. So "heading" is not a free actuator —
you steer by committing angular velocity ahead of time.

**Observation (32 f32/frame):** encodes current + next gate geometry and headings
(`g0dx, g0dh, g0dz, g1dh, ...`). Clean 2-gate lookahead → distillable.

## 3. The key insight — the bots hand you the answer

The bots are not scripted waypoints; func32 computes their actions with a **velocity-target
control law**:
```
speed target vt:  if dx < -0.2            -> -5           (overshot: back off)
                  elif |ey| <= 1.8        -> (dx>=5 OR |eh|<=0.18) ? 10 : 3
                  elif dx >= 5            -> 10
                  else                    -> 3            (close+misaligned: slow)
thrust = clamp(0.6*(vt - v))
strafe = clamp(0.6*(clamp(1.5*ey,+-6) - vy))
alt    = clamp(0.8*(clamp(2*ez,+-3)  - vz))
turn   = clamp(2*eh - 0.8*omega)
```
They **fumble 25% of steps** (`bot_random_rate` 0.2519 from `/api/round`) via an xorshift* RNG
that overwrites the 4 actions with noise. That fumble is their handicap: it paces them at
~24 s/gate. Strip it and the same law runs ~17 s/gate — fast enough to overcome the 86-gate
head start (they traverse 283 gates to my 369; first bot finishes steps 6799–7766).

My own earlier hand controllers (position-PD, full-throttle, ring-threading) all plateaued at
24–27 s/gate because they slowed too eagerly. The bot law is the thing that actually wins.

## 4. Teacher → policy

1. **Teacher:** reimplement the bot law fumble-free, CEM-tune its 13 gains for finish speed
   (`botcem.mjs`). Result: wins 30/30 test seeds, 50/50 collection seeds, **17.1 s/gate**.
2. **Distill:** the judge runs a *neural net*, not my JS. Behavior-clone the teacher into the
   mandated **128-128-128-4 tanh MLP** (`collect.mjs` → `train.mjs`, pure-JS trainer since
   ipanlinux has no numpy), input = 4 stacked obs frames (128).
3. **DAgger:** first BC pass won only 22/30 (distribution shift — the MLP drifts off-course
   into states the teacher never visited). One DAgger round (collect on the MLP's *own*
   trajectories, relabel with the teacher, retrain) → **39/40 (97.5%)**.

## 5. The `.bin` format (DRONEPOL v1)

```
24-byte header: "DRONEPOL"(8) | version u32 | round_id u32 | FNV-1a-64(body) u64
body: 33540 LE f32 in [-64,64] = W1[128x128] b1 W2[128x128] b2 W3[4x128] b3  (output rows first)
total: 134184 bytes.  MLP: tanh after every layer.
FNV-1a-64: offset 0xcbf29ce484222325, prime 0x100000001b3, mod 2^64.
```
`serialize.mjs` writes it; `verify.mjs` parses it back, checks the FNV digest, and re-evals the
policy **loaded from the bin** to prove the serialized weights are what wins.

## 6. Upload

The policy is **round-agnostic** (verified: round-54 weights win 98–100% on rounds 60 and 76
untouched). Only the `.bin` header's `round_id` must equal the live round / `X-Round-Id`.
Rounds roll fast (~minutes), so stamp immediately before uploading:

```bash
cd "nitectf/mos espa"
node make_bin.mjs policy.bin          # fetches live /api/round, stamps round_id
# then upload policy.bin via the site (auto-sets X-Round-Id), or:
R=$(curl -s https://mosespa.nitectf.com/api/round | python3 -c 'import sys,json;print(json.load(sys.stdin)["round_id"])')
curl -s https://mosespa.nitectf.com/api/uploads -X POST \
  -H "Authorization: Token <YOUR_CTFd_TOKEN>" -H "X-Round-Id: $R" \
  --data-binary @policy.bin
```
(The upload needs the CTFd token — done by hand, not by the solver, per the no-login rule.)

## 7. Reproduce

All compute runs on `ssh ipanlinux` (node v22), not locally.
```bash
# teacher
node botcem.mjs 30                     # CEM-tune bot law -> botlaw_params.json  (wins ~30/30)
# dataset + train + DAgger
OUT=dataset.bin node collect.mjs 50    # BC dataset from teacher
node train.mjs dataset.bin weights.json 40      # pure-JS MLP trainer -> weights.json
# DAgger: collect on weights.json, relabel, retrain -> weights2.json
node evalmlp.mjs weights2.json --bin policy.bin # obs-only eval + serialize
# verify from the bin on the live round
node verify.mjs policy.bin <round> <round-N.wasm>
```

## 8. Why it broke (one line)

The challenge shipped the opponents' winning policy *inside the binary*, handicapped only by a
random fumble. Reverse it, remove the handicap, copy it into the required net. The hard part
was reversing the body-frame velocity-target law out of WASM; everything after was plumbing.
