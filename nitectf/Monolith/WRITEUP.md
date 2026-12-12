# Monolith (niteCTF 2026, rev)

Status: **solved**. Flag accepted: `nite{2ba87cda024ebde7d61c00e402f00280}`.

```
seed: 2ba87cda024ebde7d61c00e402f00280
```

`worldgen` takes this as its argument, and it also prints seeds in this order (`seed: 0x...` for `random`).
The flag is this hex string wrapped as `nite{...}`.

## Handout

| File | What it is |
|---|---|
| `handout/worldgen` | ELF x86-64, stripped. `worldgen <128bit_hex_seed\|random> world.wrld` |
| `handout/viewer` | raylib voxel viewer for `.wrld` files (window title "Monolith") |
| `handout/chal.wrld` | the world to invert |

All code below was run on the Linux box (`ssh ipanlinux`, working dir `~/monolith`), with the handout in `~/monolith/handout` and the scripts from `solve/` in `~/monolith`.

```bash
ssh ipanlinux 'mkdir -p ~/monolith/handout'
COPYFILE_DISABLE=1 scp handout/{worldgen,viewer,chal.wrld} ipanlinux:monolith/handout/
scp solve/*.py ipanlinux:monolith/
```

## 1. File format

`chal.wrld` = `u32 raw_len` + zlib stream. The save routine (`0x404860`) writes:

| Offset | Size | Content |
|---|---|---|
| `0x00000` | `0x40000` | layer A: 512x512 surface height (u8) |
| `0x40000` | `0x40000` | layer B: 512x512 surface block id (u8) |
| `0x80000` | 4 | `N` sparse block records |
| `0x80004` | `5*N` | `u32 key, u8 block`, qsorted by key; `key = (row*512 + col)*96 + y` |

```bash
python3 -I -c "import zlib,struct;d=open('handout/chal.wrld','rb').read();r=zlib.decompress(d[4:]);print(struct.unpack('<I',d[:4])[0],len(r),struct.unpack_from('<I',r,0x80000)[0])"
# 909592 909592 77060
```

Block ids come from the viewer's name table (`xxd -s 0xe0908 -l 0x90 handout/viewer`; NUL-separated, in id order):
1 Bedrock, 2 Rock, 3 Soil, 4 Grass, 5 Sand, 6 Snow, 7 Water, 8 Forest floor, 9 Desert sand, 10 Tundra soil,
11 Gravel, 12 Wood, 13 Leaves, 14 Ore, 15 Cairn stone, 16 Cairn cap, 17 Cobble, 18 Roof.

## 2. Ruling things out

- **Nothing planted:** block-type counts, height ranges and surface mixes of `chal.wrld` all fall inside the spread of 12 random worlds:
  ```bash
  mkdir -p rnd && for i in $(seq 1 12); do ./handout/worldgen random rnd/r$i.wrld >> rnd/seeds.txt; done
  python3 -I wstat.py handout/chal.wrld rnd/r*.wrld
  ```
- **Viewer has no flag logic:** its `main` (`0x400c00`, the `rdi` passed to `__libc_start_main`) only loads the world (`0x403c10`), opens the 1280x800 "Monolith" window, loads the embedded block atlas, and renders.
  Its world-compare routine `0x403e90` is never called.
- **No split at the input:** flipping any one of the 128 seed bits changes every component (`python3 -I bitflip.py 0123456789abcdeffedcba9876543210`). The weakness has to be after the seed is mixed.

## 3. The weakness

```bash
objdump -d --no-show-raw-insn -M intel handout/worldgen > worldgen.asm
objdump -s -j .rodata handout/worldgen      # feature table at 0x405700
```

- `0x402280`: SipHash-2-d-128 (`v1 ^= 0xee` variant). The finalisation round count `d` is an argument.
- `0x402530(k0, k1, m, mode)`: derives a 128-bit start state. Rounds = `(mode & 3) * 4`. **When `mode & 3 == 0`, no hash runs at all.** The result is `((k1 << 64) | (k0 ^ m)) mod p`, with `p = 2^128 - 159` (via `__umodti3` at `0x404df0`).
- `0x4025a0`: 128-bit LCG `x <- a*x + c mod p`, with
  `a = 0x2d358dccaa6c78a5_9b6e5d1f3a7c4b21` and `c = 0x14057b7ef767814f_5851f42d4c957f2d`.
- `0x402230` loops over 5 feature entries (`0x28` bytes each, at `0x405700`) and calls `0x401ae0` for each.
  Entry layout: `salt u64, mode, flags, attempts, max, hmin, hmax, radius, type`.

| Entry | salt | mode | flags | attempts / max | type |
|---|---|---|---|---|---|
| 0 | `3f82a1c4d90e7b13` | 2 (SipHash) | 9 | 81 / 81 | 0x10 |
| 1 | `c1e74a9205b83f6d` | 3 (SipHash) | 0xa | 180 / 48 | 0x11 |
| 2 | `4a19d83b7c2e6055` | 1 (SipHash) | 2 | 220 / 80 | 7 |
| **3** | **`9b4c2e17a083d5f1`** | **4 -> 4&3 = 0, no hash** | **9** | **81 / 44** | **0x12** |
| 4 | `8d04f621e3a91c77` | 2 (SipHash) | 4 | 360 / 32 | 0xd |

Entry 3 chains three weaknesses:

1. Its LCG starts at `x0 = (seed_hi:seed_lo ^ 0x9b4c2e17a083d5f1) mod p`, which is linear in the seed.
2. `flags & 1`: each attempt `i` takes one **raw** LCG step (`0x401e80`). The position comes from a seed-independent counter hash
   (`lowbias32(0x72a4d63b - i*0x61c88647)`, 9x9 grid of 56-cell blocks, offset `+12 + (h & 31)` / `+12 + ((h>>8) & 31)`).
3. `flags & 8`: the structure's param is `p = x_{i+1} & 0xf`, the low 4 bits of the raw state (`0x401f08`).

The type-0x12 builder (`0x4033f4`) draws `p` straight into the world as a cairn. With `h = max(height, 42)`:

- a 3x3 stone base, with one arm of the cross carved to air at `y = h+2`; the arm's direction is `p & 3`
  (row offsets `[-1,0,1,0]` at `0x4057f0`, column offsets `[0,1,0,-1]` at `0x405800`);
- a stone column with the Cairn cap (16) at `y = h + 5 + ((p >> 2) & 3)`.

So each accepted attempt leaks 4 bits of `x_{i+1}`. The chal world has 44 such cairns: 176 known bits against 128 unknown.

## 4. Extract the leak

`cairns.py` computes the 81 candidate cells, finds a cap at each one, and reads the cap height and the carved arm.

```bash
./handout/worldgen 0123456789abcdeffedcba9876543210 known.wrld
python3 -I cairns.py known.wrld 0123456789abcdeffedcba9876543210
# samples 44 ... model check vs seed: 44/44 match
python3 -I cairns.py handout/chal.wrld
# samples 44 attempts [0, 1, 2, 3, 5, 9, ...]
# params 9a4adda8545ad347a308db63aeffb56846e0f6c083f4
```

## 5. Lattice

Write `x_j = A_j*x0 + B_j (mod p)` and `x_j = 16*y_j + l_j`, with `0 <= y_j < 2^124`.
Eliminate `x0` using the first sample. That gives `y_j = C_j*y_0 + D_j (mod p)`.
Centre each unknown on `2^123`, add a Kannan embedding (weight `2^123`), and run BKZ-30. The row ending in `±2^123` gives `y_0`, hence `x0`.
`x0` is accepted only if it reproduces all 44 params.

fplll is unpacked from the Ubuntu .deb files; no root is needed:

```bash
mkdir -p ~/monolith/fplll && cd ~/monolith/fplll
apt-get download fplll-tools libfplll9
for d in *.deb; do dpkg-deb -x "$d" root; done
```

```bash
cd ~/monolith
python3 -I solve.py known.wrld        # sanity: recovers 0123456789abcdeffedcba9876543210
python3 -I solve.py handout/chal.wrld
# samples 44
# x0 = 2ba87cda024ebde74d502ef3a273d771  ->  seed hi=2ba87cda024ebde7 lo=d61c00e402f00280
#      worldgen arg: 2ba87cda024ebde7d61c00e402f00280
```

`seed_lo = x0_lo ^ salt3`; `seed_hi = x0_hi`. The other preimage, `x0 + p`, is at least `2^128` here, so it is not a valid seed.

## 6. Verify

```bash
./handout/worldgen 2ba87cda024ebde7d61c00e402f00280 regen.wrld
python3 -I -c "import zlib;f=lambda p:zlib.decompress(open(p,'rb').read()[4:]);print(f('handout/chal.wrld')==f('regen.wrld'))"
# True   (909592 bytes, sha256 prefix 8ff0bec1f4a79d62)
```

The compressed `.wrld` files differ from byte 17 on, only because the local zlib build differs. The decompressed world is identical.

## Notes

- Seed order: the argument is parsed as `hi||lo`, and `random` prints `[rsp+0x18]` (hi) and then `[rsp+0x10]` (lo), the same order.
  Checked by feeding a printed seed back in: `./handout/worldgen $(head -1 rnd/seeds.txt | sed 's/seed: 0x//') rt.wrld`. It reproduces `rnd/r1.wrld` exactly after decompression.
- Entries 0 and 1 also use raw LCG params, but their LCGs start from SipHash outputs. Recovering those states (same lattice) does not lead back to the seed.
