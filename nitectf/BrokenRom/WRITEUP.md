# BrokenRom — niteCTF 2026 (rev)

**Flag:** `nite{Bru71n_4w4y}`

> "Someone broke my rom... Can you fix it? I might give you something good if you succeed.
> encflag has a length of 17 bytes. flag.sha256 contains the sha256 of the flag."

Handout: `vm` (ELF interpreter), `corrupt` (ELF corruptor), `brokenrom.nte` (1570-byte corrupted ROM), `flag.sha256`.

---

## TL;DR

A custom register-VM runs a ROM (`.nte`) that is an **encoder**: it reads `flag.txt`,
writes `encflag`. The handout ships a ROM that `corrupt` has XOR-damaged. The repair
is forced by a stored digest (recover the original `sectionB`). But the flag is *not*
in any shipped file — the repaired ROM, when run, **consumes** the flag. The cipher is
seeded by `time(NULL)` at the author's build moment, so recovery = **brute the author's
timestamp**, then invert the (now-understood) cipher against the corruption masks.

```
fix the ROM  ──►  understand it's an encoder  ──►  reverse the cipher
     │                                                    │
     └─ digest-forced repair                  out[i] = out[i-1] ^ S_R[flag[i]]
                                               R = one rand(), seeded by time()
                                                    │
        brute time() ──► T=1795326274 ──► invert vs masks + sha256 ──► FLAG
```

---

## 1. Reverse `corrupt` — the repair is digest-forced

`corrupt` damages the ROM's `sectionB` (the bytecode):

```
broken[i] = orig[i] ^ mask_i
  i <  17 : mask_i = f(encflag[i])              # also fed into an FNV-1a -> pcg64 seed
  i >= 17 : mask_i = f(pcg64_byte_i)
  f(b) = (1<<((2b)&6)) ^ (1<<((b>>2)&7)) ^ (1<<((b>>5)&7))     # 8-bit, 4-to-1 (60 values)
  seed = splitmix64( FNV1a(mask_0..16) ) x4  ->  pcg64 state/inc
```

`sectionA` leaks the **low nibble** of every original `sectionB` byte
(`D[k] = sB[k]^sB[k-3]`, packed 2 nibbles/byte). That pins the masks' low nibbles; the
17 high nibbles (the `f`-value set) are brute-forced, gated by a **SHA-256 digest of the
correct `sectionB`** hard-coded in `corrupt` (`6473017a…`). ~2.9e12 candidates, pruned by
a pcg low-nibble oracle, in multithreaded C.

```bash
# low-nibble + mask recovery, then the high-nibble brute, then rebuild + verify
python3 -I solve/01_fix_rom_masks.py            # masks, pcg model, low nibbles
python3 -I solve/01b_gen_brute_c.py             # emits solve/01c_brute_highnibbles.c
gcc -O3 -march=native -funroll-loops -pthread -o /tmp/brute solve/01c_brute_highnibbles.c
/tmp/brute                                      # -> seed + 17 masks
python3 -I solve/01d_rebuild_fixed_rom.py       # -> fixed.nte ; sha256(sectionB)==6473017a…
```

Result: `fixed.nte` (digest verified). **The "fix it" deliverable is done here.**
Recovered masks: `m = 02 10 64 70 80 8c 31 0d 51 54 31 0d c2 62 61 01 70`, where `m[i]=f(encflag[i])`.

## 2. Reverse `vm` — it's a self-permuting encoder

16 opcodes (MOVI/MOV/SHIFT/LD/ST/PUSH/POP/ADD/INC/DEC/MUL/XOR/CMP/JCC/SYS), 8 syscalls
(fopen/fread/fwrite/fclose + seed/rand/exit/time). The opcode & operand S-boxes are
**re-shuffled every instruction** by an LCG (`M=0x5851f42d4c957f2d, A=0x14057b7ef767814f`)
seeded from a ROM field (`"nite"`), so static disasm desyncs. We built a **bit-exact Python
interpreter** (`solve/vmint.py`). Two subtle bugs were the keystone:

- the `time` syscall truncates its result to the **low 32 bits** before seeding (`mov eax,eax`);
- `CMP`'s *greater* flag is `0x8`, not `0xd` (`cmovg` loads `flags|8`) — getting this wrong
  made the encode loop run 0 iterations (empty output).

Anti-debug: the ROM reads `/proc/self/status` and aborts if `TracerPid != 0`. Defeated
without a tracer via `LD_PRELOAD` redirecting that one `fopen` to a fake `TracerPid: 0` file.

Running `fixed.nte` shows it `fopen`s `flag.txt` (read) → `encflag` (write): **an encoder.**
No `flag.txt` ships, so it writes nothing. The flag is *not* in the handout.

## 3. Reverse the cipher

Black-box probing of the encoder (bit-exact interpreter, `time()` pinned):

- `out[1]^out[0]` depends only on `in[1]` → **XOR chain**: `out[i] = out[i-1] ^ S_R[in[i]]`, `IV=0`.
- all-`a` input → `c800c800…` (2-cycle) confirms `IV=0`, `S_R['a']=0xc8`.
- `rand()` is called **once** → a single 32-bit `R`; `S_R` is a position-independent,
  time-keyed 64-entry S-box over the flag alphabet `[A-Za-z0-9_{]`.

Closed form (`solve/cipher_closedform.py`, bit-exact vs the binary, **no VM**, millions/sec):

```python
seed = 0x746e6569 ^ byteshuffle(time()&0xffffffff)      # "nite"-keyed
# pcg stream: st=seed; 65x: st=(st*M+A) mod 2^64; r=(st>>32)&0xffffffff
# ALPHABET = A-Z,a-z,0-9,_,{   (64 chars); S[ALPHABET[j]] = byte (j%4) of pcg_out[j]
# default (any non-alphabet byte, incl '}') = pcg_out[64] & 0xff
# out[i] = out[i-1] ^ S[in[i]], IV=0
```

Elegant trap: `'{'` **is** in the S-box (real value) but `'}'` is **not** (default byte).
That asymmetry is what lets a 17-byte `nite{...}` flag stay self-consistent with the masks.

## 4. Break the seed → recover the flag

Only unknown left is `R`, i.e. the author's `time()` at encode. `out[0..4]` depends only on
`"nite{"` + the seed, so brute `T` with the prefix filter `f(enc("nite{",T)[0..4]) == m[0..4]`.
The handout mtime is `2026-12-10 00:20:06` (build/package time); the encode is earlier.

```bash
# time-seed brute (parallel). Hits T=1795326274 (~17.4 days before the build mtime).
python3 -u solve/02_brute_time_seed.py          # scans a window before the mtime
```

Then invert the chain against the masks under the `nite{...}` wrapper and confirm by sha256
— fully **local, VM-free**:

```bash
python3 -I solve/cipher_closedform.py                       # closed-form self-test OK
python3 -I solve/03_recover_flag.py 1795326274 BrokenRom/flag.sha256
# -> FLAG: nite{Bru71n_4w4y}
printf '%s' 'nite{Bru71n_4w4y}' | sha256sum                 # == dac067921f…  (flag.sha256)
```

---

## Why it's hard (and the one shortcut that mattered)

Four stacked layers: (1) digest-forced ROM repair, (2) a self-permuting VM that resists
static disasm, (3) anti-debug, (4) a `time()`-seeded cipher whose seed isn't shipped.
The flag lives behind all four. The decisive realization: **the cipher is a simple XOR
chain over a time-keyed S-box**, so once the single `time()` seed is brute-forced, inversion
against the corruption masks + the `sha256` filter yields a unique flag. Path that won:
brute the author's build timestamp (window-bounded, ~17 days back). The closed-form cipher
makes it window-independent (brute all 2³² seeds in C in seconds) if the window were unknown.

## Files

```
solve/vmint.py                 bit-exact VM interpreter (the keystone)
solve/cipher_closedform.py     VM-free closed-form cipher (+ self-test)
solve/01_fix_rom_masks.py      corruption model, masks, pcg, low-nibble recovery
solve/01b_gen_brute_c.py       emits the high-nibble brute
solve/01c_brute_highnibbles.c  multithreaded C brute (digest-gated)
solve/01d_rebuild_fixed_rom.py rebuilds + verifies fixed.nte
solve/02_brute_time_seed.py    parallel time() seed brute (prefix filter)
solve/03_recover_flag.py       invert chain vs masks + sha256  ->  flag  (local, VM-free)
solve/fixed.nte                the repaired ROM (digest verified)
```
