# cyberedu — stegano workshop (Hexahue colour-block cipher)

**Category:** Steganography · **Technique:** recognise and decode the **Hexahue**
colour alphabet (2x3 colour blocks per character), then rule out an LSB layer.
**Origin:** CyberEDU — *stegano workshop*
**Given:** `chall.png` (651x68 RGBA strip of colour blocks). No description was saved
with the handout (`plan.txt` is empty).
**Plaintext:** `CTFBM90AWNPBMC`
**Status:** **DECODED, not submitted.** The decode is verified against reference
glyphs; the flag wrapper the portal expects (raw, lower case, `CTF{...}`) is unknown.

Commands below were run on a Linux box with Pillow, from the challenge folder.

## 0. Recon — what are we holding?

```bash
cd "cyberedu/stegano workshop"
file chall.png
#  chall.png: PNG image data, 651 x 68, 8-bit/color RGBA, non-interlaced
```

Chunk walk (no text chunks, nothing after `IEND`):

```bash
python3 -I - chall.png <<'PY'
import sys, struct
d = open(sys.argv[1], 'rb').read(); p = 8
while p < len(d):
    n, t = struct.unpack('>I4s', d[p:p+8]); print(t.decode(), n); p += 12 + n
print('trailing bytes:', len(d) - p)
PY
#  IHDR 13 / sRGB 1 / gAMA 4 / pHYs 9 / IDAT 12326 / IEND 0
#  trailing bytes: 0
```

So the message is in the pixels. The picture is three rows of flat colour blocks:
six hues (red, green, blue, yellow, cyan, magenta) plus a black/white/grey patch in
the middle.

## 1. Recognise the cipher

Three rows of blocks, six hues that each appear once in every 2-wide slice, and a
black/white/grey group: that is **Hexahue**. Each character is a 2-wide x 3-high
grid of blocks.

- Letters use the six hues, each exactly once.
- Digits use black, white and grey, two blocks of each.

68 px / 3 rows = ~22.7 px per block, and 651 / 22.7 = ~28 blocks across, so
**14 characters**.

## 2. Read the grid

Sample each block at its centre (the edges are anti-aliased) and snap to the nine
palette colours:

```bash
python3 -I solve.py chall.png --grid
#  R G B C R G R M Y B k w k g M R C M Y B Y B R M Y B R G
#  M Y M R Y B G Y G C g w w k G Y B R C G C M G Y G C M Y
#  B C Y G C M B C M R k g g w B C G Y M R R G B C M R B C
#  CTFBM90AWNPBMC
```

`R G B Y C M` are the hues, `k w g` are black, white, grey.

## 3. Decode

Take the columns two at a time and read each 2x3 glyph row by row:

| # | glyph | char | # | glyph | char |
|---|---|---|---|---|---|
| 1 | RG/MY/BC | C | 8 | MR/GY/BC | A |
| 2 | BC/MR/YG | T | 9 | CM/BR/GY | W |
| 3 | RG/YB/CM | F | 10 | YB/CG/MR | N |
| 4 | RM/GY/BC | B | 11 | YB/CM/RG | P |
| 5 | YB/GC/MR | M | 12 | RM/GY/BC | B |
| 6 | kw/gw/kg | 9 | 13 | YB/GC/MR | M |
| 7 | kg/wk/gw | 0 | 14 | RG/MY/BC | C |

The letter table has a simple shape: start at `A = MR/GY/BC` and swap one adjacent
pair per letter, cycling through the five positions. `solve.py` generates it that way.

### Proof the table is right — compare against reference glyphs

A wrong table still produces plausible letters, so check it against published glyph
images rather than trusting memory:

```bash
mkdir -p ref
for c in a b c d e f g h i j k l m n o p q r s t u v w x y z 0 1 2 3 4 5 6 7 8 9; do
  curl -sf -A "Mozilla/5.0" -o ref/$c.png "https://www.geocachingtoolbox.com/pages/hexahue/$c.png"
done
python3 -I - <<'PY'
import glob, os, sys
sys.path.insert(0, ".")
import solve
bad = 0
for f in sorted(glob.glob("ref/*.png")):
    ch = os.path.basename(f)[:-4].upper()
    key = "".join(solve.read_grid(f))
    if solve.TABLE.get(key) != ch:
        bad += 1; print("MISMATCH", ch, key)
print(len(glob.glob("ref/*.png")), "reference glyphs,", bad, "mismatches")
PY
#  36 reference glyphs, 0 mismatches
```

### Round-trip

Re-encoding the plaintext reproduces the block grid exactly:

```bash
python3 -I solve.py chall.png --verify
#  CTFBM90AWNPBMC
#  re-encoded: RGBCRGRMYBkwkgMRCMYBYBRMYBRG
#  image     : RGBCRGRMYBkwkgMRCMYBYBRMYBRG
#  ...
#  roundtrip: identical
```

This only shows encode and decode agree with each other; the reference check above
is what shows the table itself is correct.

## 4. The LSB noise is not a payload

The file is 12 KB for what should be a few hundred bytes of flat colour, and the image
has 229 distinct colours: lit channels flicker 255/254 and 102/101. That deserves a look
before it is dismissed.

- Zero-valued channels never become 1, so this is not ordinary LSB embedding.
- Inside a block the flicker is a tile repeating every 8 px (in the white block, rows
  22-29 reappear at 30-37 and 38-45). A payload would not repeat; dithering or a lossy
  re-encode does.
- The thin rectangle visible in every bit plane is the anti-aliased border between
  blocks, not a marker.
- Reading the bits in row order, per channel and combined, inverted and bit-reversed,
  gives no readable bytes.

## 5. Second cipher layer?

`BM90AWNPBMC` is not a word. Caesar shifts over A-Z and over A-Z0-9, and Atbash, give
nothing readable. With no description there is no hint of a key, so the Hexahue
plaintext is reported as is.

## Open

- The flag format is unknown. Try `CTFBM90AWNPBMC` first, then `CTF{BM90AWNPBMC}`.
- If neither is accepted, the challenge text is needed; it is the only place a second
  layer would be hinted.

## Collected techniques

1. **Hexahue recognition** — three rows of blocks, six hues once each per 2-wide slice,
   black/white/grey for digits.
2. **Block-centre sampling with palette snapping** — avoids anti-aliased edges and
   near-miss colours such as 254 for 255.
3. **Verify a cipher table against reference glyphs** — a swapped pair in a remembered
   table gives plausible garbage.
4. **Telling LSB payload from artefact** — periodic tiles and untouched zero channels
   point to dithering or re-encoding, not embedded data.
