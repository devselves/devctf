# multiplier: König.io bot (niteCTF 2026)

This is a king-of-the-hill tournament, not a flag challenge. Bots are RV32IM `.s` files played in 4-bot matches on a 28x28 map.
Points come from the TrueSkill-style rating: `500 * (mu - 3 sigma) / d`, capped at 500.
The rules are in `plan.txt` (a copy of `/guide`) and the ABI is in `shared.inc`.

**Submit:** `bot.s` (v4). Every new upload restarts the rating, so replace it only when a sim run shows a clear gain **in mean placement**, not in wins.

## Bot design (`bot.s`)

- Territory is tracked as a rectangle `R`. Each expedition grows `R` by one strip: walk to a corner of `R`, go out `D` cells, run along the side, come back in (capture).
  All turns on one loop go the same way, so the path never crosses its own tail.
- Safety uses **syscalls only**. Library calls can be replaced by an infector's payload; ecalls can't.
  - A wall guard (`K_POSE` + `K_GRID_SIZE` arithmetic) runs before the single `K_MOVE_FORWARD`.
  - `K_SCAN(0,0)` on our own cell detects a lost tail (we were infected), so the strip is not committed.
    Offset `(0,0)` gives the same cell whatever frame scan offsets use. Our own land also counts as OK (hunt slivers lie outside `R`).
    The check calibrates itself: on the first step outside `R` it must see our own tail under us.
    If it doesn't (the server may not flag the occupied cell), the check is switched off for the match instead of failing every strip.
- Planning order, on each return home:
  1. **Hunt.** `k_find_nearest_tail`. If that enemy tail is just outside one side of `R` (depth at most 8, lateral inside the side), run a 2-wide mini-strip through it.
     Crossing an enemy tail infects its owner: they lose the tail and our payload runs on them.
  2. **Wall anchor (from tick 40, `ANCHOR_T=240` ticks left).** Until `R` touches a wall, fill the narrowest wall gap.
     Walls don't close an enclosure, so wall-touching land can't be fully enclosed. This fixes losses to template-style perimeter rings.
     Anchoring from tick 0 cost too much early tempo and placed worse than v2. Anchoring at tick 80 placed worse still.
  3. **Greedy.** Pick the side with the largest `D * S`, where `D = min(space, per-side cap, time fit)`. A failed full strip halves that side's cap.
- The library call goes first in `plan`, and pose and time are reloaded after it, because the real library may overwrite caller-saved registers.
- Payload: `konig_payload_for_k_is_move_safe` always returns 1. Template-style victims then drive straight into a wall, which is worth +1,000 inside 30 ticks.

## Tooling (ipanlinux, no root)

```bash
# clang/lld 19, unpacked from the Ubuntu .debs
mkdir -p ~/konig/clang && cd ~/konig/clang
apt-get download clang-19 libclang-cpp19 libllvm19 llvm-19 lld-19 liblld-19
for d in *.deb; do dpkg-deb -x "$d" root; done

# assemble exactly as the server does, and dump the result
cd ~/konig/bot && ./kcc.sh bot.s     # clang --target=riscv32 -march=rv32im -mabi=ilp32 -c -I . bot.s
```

Simulator: `sim/konig_sim.py`. It implements an RV32IM VM with the guide's cycle table, faults, payloads with a 128-cycle budget,
infection, capture by flood-fill from the map edge, kills, and scoring and end rules. Guesses where the guide is silent are marked `ASSUME`.

```bash
scp sim/konig_sim.py bot.s sim/versions/bot_v*.s template.s shared.inc ipanlinux:konig/bot/
scp -r sim/opp ipanlinux:konig/bot/
ssh ipanlinux 'cd ~/konig/bot && python3 -I konig_sim.py bot.s template.s template.s template.s --matches 40 --seed 100'
ssh ipanlinux 'cd ~/konig/bot && python3 -I konig_sim.py bot.s template.s opp/randwalk.s bot_v2.s --matches 200 --seed 700 --quiet'   # mean rank / deaths / moves
ssh ipanlinux 'cd ~/konig/bot && python3 -I konig_sim.py bot.s template.s template.s template.s --matches 40 --only 8 --snap 10'          # replay one match
```

## Results (sim; ranked by mean placement, which drives the rating)

| Lineup | Matches | Mean rank (lower is better) |
|---|---|---|
| v4 vs 3 x template | 100 | v4 **1.00** (100/100 wins, 0 deaths) |
| v4 vs 3 x template, `--hide-tail` | 100 | v4 1.01 (tail check switches itself off) |
| v4 x2 vs v2 x2 | 200 | v4 **2.22 / 2.35**, v2 2.75 / 2.68 |
| v4 x2 vs no-anchor x2 | 200 | v4 **2.34 / 2.35** (0 deaths), no-anchor 2.66 / 2.65 (4 deaths) |
| v4, template, randwalk, no-anchor | 200 | v4 1.54, no-anchor 1.47 |
| v4, anchor@80, no-anchor, v2 | 200 | v4 **2.22**, 2.31, 2.54, v2 2.92 |

Version history (old versions are in `sim/versions/`):
- v1: strips only.
- v2: adds hunting and per-side caps.
- v3: adds the anchor from tick 0. It had no deaths but placed worse.
- v4: own land counts as OK, the tail check calibrates itself, and the anchor starts at tick 40.

## Unknowns to settle from real match replays

- Whether `K_SCAN` `dx, dy` are absolute or relative to facing. v4 only scans `(0,0)`.
- Whether the 3x3 spawn square is centred on the spawn point (assumed).
- Whether stepping onto your own tail is fatal (avoided anyway), and whether a bot that doesn't move in a tick stands still.
- Whether the server library overwrites `t`/`a` registers (v4 reloads after the call regardless).
