# psx-crawler — guided solve (Path A: PCSX-Redux + live server)

## What the binary told us (why we play, not extract)

- `flag{s3cr3t_th4t_l13s}` baked in the exe is a **decoy** — the SecretKeeper NPC
  hands it over, then the script literally says *"But that too was incorrect."*
- The **real flag is in-game text** — *"the dead talk in this land... the Old
  Graveyard"*, and the box hint: *"There was a graveyard where now there is an igloo."*
- There is **no second flag string in the binary** and **no hidden dimension name**
  (only `CRAWL-DIM-K1` / `CRAWL-DIM-N1`). The dead-talk text is **sent by the live
  server** over the encrypted link, then drawn on screen. So it must be played.
- Stats are stored **hashed in scratchpad RAM** (xxHash-style, session-keyed) — this
  is anti-cheat; freezing HP / teleporting by RAM write is unreliable. Play it straight.

Our capture tool (`crawler_flag.lua`) hooks the text engine + sweeps RAM, so the flag
is grabbed the instant it appears — even if your character dies right after.

## Wiring (do this once)

```
PCSX-Redux  ──SIO1 server :6699──  bridge.py  ──TLS :1337──  live CTF server
 (runs crawler.exe)                (relays)               psxcrawler.challsa.nitectf.com
```

1. **PCSX-Redux → Configuration → Network**
   - Enable **SIO1 Server**, port **6699** (host `127.0.0.1`).
   - (SIO1 Client is NOT needed — the bridge is the client. Leave it off.)
2. **Load the game:** File → Open ISO/EXE → `rev-psx-crawler-handout/crawler.exe`
   (or drag it in). Let it boot to the game.
3. **Start the bridge** (separate terminal, from the handout dir):
   ```
   python3 bridge/bridge.py --link tcp://127.0.0.1:6699 \
           --server psxcrawler.challsa.nitectf.com:1337
   ```
   - TLS is the default (the server is `ncat --ssl`) — do **not** pass `--insecure`.
   - First run creates `~/.crawler/player_id` (your save identity). To start a
     fresh run later: delete that file (progress is lost).
   - You want to see `bridge up (TLS)`; in-game the link status goes
     `LINKING` → **`LINK UP`**. If it says `LINK DENIED`, the handshake/id failed —
     delete `~/.crawler/player_id` and restart the bridge.

## Install the capture tool

In PCSX-Redux open the **Lua console** (File → Lua console, or the Lua editor),
paste the entire contents of `solve/crawler_flag.lua`, and run it. You should see:
```
=== crawler_flag.lua loaded ===
hook: breakpoint on set_text @0x8001947c installed
scan: done (...)
```
If it prints `addBreakpoint failed` instead, no problem — just type `scan()` in the
console whenever text is on screen; that sweep alone will find the flag.

## Playing to the flag

Controls: **D-Pad** move · **O** interact · **X** attack · **Start** menu.

1. The **SecretKeeper** gives the decoy + the hints (chest with a weapon, survive
   the winters, the dead speak in the Old Graveyard).
2. Grab the **weapon from the chest** first (you need it to survive).
3. Head to the **Old Graveyard — now an igloo / snowy area** (the box hint).
4. There, **interact (O) with the dead / gravestones.** When they "talk", the server
   sends the real flag and the game draws it.
5. Watch the Lua console: lines tagged `[TEXT]` / `[SCAN]` and a
   `*** CANDIDATE FLAG ***` marker. If nothing auto-prints the moment the dialogue
   is on screen, type **`scan()`** and read the candidates.

## Turning it into the flag

The format is `nite{flag string found in the game in lowercase}`. Take the string the
dead reveal, lowercase it, wrap it as `nite{...}`. (If the captured text already looks
like `something{...}`, the inside is the "flag string".) Paste it back here and I'll
confirm, write the final writeups, and add it to the board.

## If you get stuck

Tell me what the console prints (even partial/garbled text) or where you get stuck in
navigation. With a capture sample I can also pivot to decoding the link traffic
directly if the on-screen text is obfuscated.
