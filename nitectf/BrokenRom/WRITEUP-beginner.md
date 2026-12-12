# BrokenRom — beginner walkthrough

**Flag:** `nite{Bru71n_4w4y}`

You get three files: a little **virtual machine** (`vm`), a program that **damaged**
something (`corrupt`), and a **broken ROM** (`brokenrom.nte`) that the vm runs. Plus
`flag.sha256` — a fingerprint of the answer, so you can check when you've got it.

The story: "someone broke my ROM, can you fix it?" So the obvious first job is **repair
the ROM**. The twist: fixing it is only step 1 of 4.

## Step 1 — Fix the ROM

`corrupt` flips bytes of the ROM: `broken = original XOR mask`. Two lucky breaks let us
undo it:
- another part of the ROM leaks the **low half** of every original byte, and
- `corrupt` has a **SHA-256 checksum of the correct ROM baked in** — so we can brute the
  missing halves and *know* when we've rebuilt it exactly.

```bash
python3 -I solve/01_fix_rom_masks.py
python3 -I solve/01b_gen_brute_c.py
gcc -O3 -pthread -o /tmp/brute solve/01c_brute_highnibbles.c && /tmp/brute
python3 -I solve/01d_rebuild_fixed_rom.py      # -> fixed.nte, checksum matches
```

Now we have `fixed.nte`. If the challenge just wanted the repaired ROM, we'd be done.

## Step 2 — Realize the ROM is a locked box, not the treasure

Run the fixed ROM and watch what it does: it **reads a file `flag.txt` and writes `encflag`.**
It's an **encoder** — it scrambles a flag you give it. It never *prints* a flag. And no
`flag.txt` is included. So the flag isn't sitting in any file; the ROM is the *lock*, and
we have to figure out the key.

(The ROM also tries to detect debuggers by reading `/proc/self/status`. We sidestep that by
feeding it a fake "no debugger here" file — no actual debugger involved.)

## Step 3 — Understand the scrambler

By feeding the encoder test inputs and watching outputs, the scrambler turns out to be
simple: each output byte is the previous output byte XOR a **substitution** of the input
byte. The substitution table is decided by a single random number, and that random number
comes from the **clock** (`time()`) at the moment the author built the challenge.

So if we knew *when* the author ran it, we could rebuild the exact table and run the
scrambler backwards.

## Step 4 — Guess the clock, unlock the flag

The handout files are stamped `2026-12-10`. The author encoded the flag a bit before that.
We try each second in a window and keep the one where the scramble of `"nite{"` matches the
damage pattern we recovered in Step 1. It hits at **T = 1795326274** (about 17 days before
the file date).

With the clock known, rebuild the table and run the cipher backward against the damage
pattern, keeping only the answer whose SHA-256 matches `flag.sha256`:

```bash
python3 -I solve/cipher_closedform.py                       # cipher self-check: OK
python3 -I solve/03_recover_flag.py 1795326274 BrokenRom/flag.sha256
# FLAG: nite{Bru71n_4w4y}
```

## The lesson

"Fix the ROM" was a decoy for the *real* puzzle: the ROM is a time-locked encoder, and the
flag only falls out once you (1) repair it, (2) realize it encodes rather than reveals,
(3) reverse the cipher, and (4) brute-force the clock value it was seeded with. The
checksum and the SHA-256 fingerprint are your proof you got each step exactly right.
