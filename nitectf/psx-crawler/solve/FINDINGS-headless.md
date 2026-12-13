# psx-crawler — headless emulation attempt (findings)

Goal: solve the PS1 link-game challenge fully on `ssh ipanlinux` (headless box),
since the PCSX-Redux download URLs are blocked on the Mac's (Gamuda) network.

## What was built (works)

A complete headless play-rig on the box, under `~/pcsxdl/`:

- **PCSX-Redux Linux AppImage** (downloaded on the box via puppeteer from
  `distrib.app`, which the box can reach even though the Mac network blocks it).
- Boots `crawler.exe` headless:
  `./PCSX-Redux-HEAD-x86_64.AppImage -cli -interpreter -softgpu -fastboot -exe=crawler.exe -run -sio1-server -sio1-port 6699 -dofile=<lua>`
- **Live link to the CTF server** via the handout bridge:
  `python3 bridge.py --link tcp://127.0.0.1:6699 --server psxcrawler.challsa.nitectf.com:1337`
  → `bridge up (TLS)` (stable; no disconnects observed).
- **Screenshots** via `PCSX.GPU.takeScreenShot()` → raw BGR555 → PNG
  (`conv1.py`/`conv_multi.py`). We can SEE the game.
- **Controller input** via `PCSX.SIO0.slots[1].pads[1].setOverride/clearOverride`
  (dot-call form; BUTTON consts: U=4 R=5 D=6 L=7 START=3 CROSS=14 CIRCLE=13).
- **Persistent command-driven session** (`crawler_session.lua` + `start_session.sh`
  + `attempt.sh`): send a movement/interaction script, get a screenshot after each
  step, optional full-RAM `DUMP` for offline flag grep.

Key Lua API facts for this build (all learned the hard way):
- `getMemPtr()` works (read+write RAM). `io.open` works. `GPU.takeScreenShot`,
  `getVRAM`, `setGPR`, `callGuest`, `createSaveState` all exist.
- `getRegisters()` returns an **FFI cdata** (not a Lua table); field reads were
  unreliable (gp read back as 0).
- **Breakpoints are unreliable here** (dynarec never honored them; even under
  `-interpreter`, exec breakpoints on hot addresses did not fire). Do NOT trust
  breakpoint-based conclusions. Use RAM scan + screenshots instead.
- Heavy work inside a `GPU::Vsync` callback (e.g. a 2 MB RAM scan) gets the
  listener killed by a watchdog — keep per-frame callbacks light.

## What we SAW (evidence/ screenshots)

- Boot lands directly in the **snowy "igloo" area** = the hidden SecretKeeper
  location. This matches the hint "Old Graveyard, now an igloo" and the
  SecretKeeper's line "Not even the camera follows you here."
  (`evidence/01-snow-igloo-secretkeeper-area.png`)
- A green gate with an NPC, two pillars, an orange NPC (centre), a brown figure,
  and the igloo with a dark doorway. (`evidence/02-gate-npc.png`)
- Walking UP into the igloo doorway loads a **dungeon interior room** (teal stone,
  orange figures). (`evidence/03-igloo-interior-dungeon.png`)
- The SecretKeeper's dialogue + the **decoy** `flag{s3cr3t_th4t_l13s}` are static
  strings in the exe (always in RAM). The challenge states the decoy is incorrect;
  the real `nite{...}` flag is **server-delivered** ("the dead talk").

## The wall (why headless can't finish it)

The game **streams map data from the server as you scroll** (it's a networked
crawler; `CRAWL-DIM-K1`/`N1` dimensions are server-provided). In headless PCSX:

- Idle (no movement) is stable indefinitely.
- Moving/scrolling works for only **~2 screen-steps**, then the game goes to a
  **permanent black stall** (does not recover even after long waits) — it is
  waiting for server map data that never arrives.
- The TLS bridge stays up, so this is NOT a socket drop. The game-level data path
  (SIO1 receive → the counter at gp+0x80a4 = 0x800b7044, which never advances;
  exception vector 0x80000080 never seen) is not delivering server data to the
  game in this headless configuration.

Net: we can reach and observe the initial SecretKeeper scene, but **cannot scroll
to / trigger the real-flag interaction** ("the dead talk") because that requires
functioning server-driven map streaming, which the headless link doesn't sustain.

## Recommended path to actually finish

Run PCSX-Redux **with a real display**, where the networked game is stable (the
author surely tested it that way). The Mac network blocks the download, but:

1. Download the **macOS build** on the box (box can reach `distrib.app`:
   `https://distrib.app/pub/org/pcsx-redux/project/dev-macos-arm`, Apple-Silicon
   only), then `scp` it to the Mac — the Mac just runs the file, no network needed,
   so the ban is irrelevant.
2. On the Mac: open PCSX-Redux, drag in `crawler.exe`, set SIO1 Client → the
   bridge, run `solve/crawler_flag.lua` (capture hook), play to the SecretKeeper /
   "the dead", and the capture tool grabs the server-delivered `nite{...}`.

(If the Mac is Intel, there is no macOS build on distrib.app — would need a Linux
box with a display, or Windows build under CrossOver/Wine.)

Alternative (no display): deep-RE the encrypted SIO1 protocol and request the flag
packet directly — days of work, uncertain, and fights the same server-auth logic.

## Rig files (headless-rig/)
- `start_session.sh` — launch PCSX+bridge persistently (setsid).
- `crawler_session.lua` — command-polling session (input + per-step screenshots + RAM DUMP).
- `attempt.sh "<cmds>"` — one clean fresh-boot attempt; pulls+converts all step shots; greps dump for nite{/flag{.
- `sendcmd.sh`, `conv1.py`, `conv_multi.py`, `crawler_shot.lua`, `psx.py` — helpers / disassembler.
Command tokens: `U:n R:n D:n L:n X:n O:n S:n W:n DUMP` (n = frames held).

## RE breakthrough (live-play session): the flag generator

Reached the real mechanic by reading the binary (live teleport confirmed entities are
NOT placed by coordinate — teleporting the player to the Flag's table coords lands in
empty snow on both maps, so Flag/SecretKeeper spawn conditionally).

Entity spawn table @0x8001c598 (5 entries, 16B {type, val1, val2, name_ptr}):
  0x102 Chest | 0x103 Flag | 0x101 SecretKeeper | 0x101 Samurai | 0x200 Enemy

Flag mechanic (handler ~0x80012db4): processes an entity, compares its NAME against a
table @0x8002c534 (the exe has 0x01010101 there — likely runtime/server-filled). On
match it sets seed s0=0x01234567, then (0x80012be0+) runs a DETERMINISTIC PRNG:

  gen = 0x80015fc4:  a0 ^= 0x6a09e667; murmur3 fmix (x0x85ebca6b, x0xc2b2ae35);
                     xorshift32 (shifts 13,17,5); state @gp+0x8090 (0x800b7030);
                     output % 120 (0x78).   seed path: s0 x 0x9e3779b1 (golden ratio).

Constants are all stock hash/PRNG (SHA256 h0, MurmurHash3 fmix, xorshift, golden ratio).
=> flag is probably LOCALLY, DETERMINISTICALLY generated (seed 0x01234567) and shown as
dialogue when the Flag entity is triggered. OPEN QUESTIONS before it can be computed:
  1. does this routine build the FLAG string, or procedural map/enemy content?
  2. is the seed purely 0x01234567, or mixed with the (possibly server-filled) name table?
  3. the char mapping (mod 120 -> charset?) and the flag length / output buffer.

Player position struct found live by RAM-diff: X@0x800083e4, Y@0x800083e8 (copies at
0x80097044, 0x80098820). Writing them teleports the player (confirmed), carries across maps.

NEXT if resumed: fully reverse 0x80015fc4 + 0x80015a9c + the gen loop (charset+length),
compute the seed-0x01234567 sequence in Python, wrap result lowercase in nite{...}.
Alternatively: find the Flag spawn condition and trigger it in-game.

## Offline reconstruction: RESULT = dead end (flag is not in the binary)

Emulated the actual generator with a MIPS interpreter (scratchpad: mipsemu.py +
genemu.py / genemu2.py), seed 0x01234567:
  - seed_rng(0x80015fc4) + helper(0x80015a9c): produce RANDOM BYTES (shuffle/hash
    state) — no flag string.
  - full handler (0x80012be0): the s2 buffer builds "TTES\n\n" = the 0x53455454 word,
    i.e. part of the "SETTINGS" UI label; all other output is random bytes.
Conclusion: that golden-ratio-xorshift PRNG is PROCEDURAL content / UI generation
(it's a procedural "crawler"), NOT the flag generator. The constants (SHA256 h0,
MurmurHash3 fmix, xorshift, golden ratio) are stock PRNG used for content.

=> The real flag is NOT locally computable. It is SERVER-DELIVERED when the Flag
entity is reached in-game (networked CRAWL-DIM protocol). Solving requires the
intended in-game progression / sequence-break to spawn+reach the Flag entity, which
the server gates — not shortcuttable by static RE or player teleport.
Status: UNSOLVED. Everything needed to resume (rig, RE, emulator harness) is here.

## CORRECTION + conclusive offline verdict

My first "emulated handler" claim was weak: that emulation DERAILED to a garbage pc
(0x00b67138) from missing game state, so it proved nothing. Redid it properly:

1. seed_rng(0x80015fc4, seed 0x01234567) emulated cleanly -> produces random bytes
   (it is the PRNG seeder, not a flag builder).
2. Scanned the whole binary for RNG-state (gp+0x8090/94/98) consumers: ALL live in
   0x80015a9c..0x800162f4 (the RNG module). 0x80015f20 (which I had wrongly stubbed
   as "graphics") is one of them: it hash-mixes (a0,a1,s1,s2) and does `sw` of a
   32-bit word into SCRATCHPAD (0x1f800000) indexed by a permutation table at
   0x800b0d84. That is procedural placement of hash data, NOT printable-char output.
3. Brute-searched the ENTIRE exe for nite{/flag{ via plaintext, single-byte XOR,
   byte add, and reverse: the ONLY hit is the decoy flag{s3cr3t_th4t_l13s} @0xca7c.

Conclusion (solid): the real flag is not present in the binary in any locally
computable form. The golden-ratio/xorshift/murmur RNG is procedural content
generation (shuffled tables + hashed scratchpad words) for this procedural crawler.
The real nite{...} is SERVER-DELIVERED when the Flag entity is reached in-game.
Offline reconstruction is therefore impossible; solving requires the in-game trigger
(reach/spawn the Flag entity so the server sends it), which the teleport-by-coord
approach could not force (entities spawn conditionally).
