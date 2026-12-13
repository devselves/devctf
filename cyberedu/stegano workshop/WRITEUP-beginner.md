# stegano workshop — the beginner's walk-through

**Goal:** we are given one picture made of coloured squares. Turn the squares back
into text.

**Plaintext:** `CTFBM90AWNPBMC` (not yet submitted; the flag wrapper is unknown)

Every command below is copy-pasteable. `cd` into the challenge folder first. The
Python commands need the Pillow library.

```bash
cd "cyberedu/stegano workshop"
```

## Step 1 — look at what we have

```bash
file chall.png
# chall.png: PNG image data, 651 x 68, 8-bit/color RGBA, non-interlaced
```

Open the picture. It is a long strip, three squares tall, in six bright colours with
a small black, white and grey patch in the middle. There is no hidden text in the
file's metadata and nothing glued on after the end of the image, so the message is
the squares themselves.

## Step 2 — recognise the code

This is a known colour alphabet called **Hexahue**. The rules:

- One character = a small grid, **2 squares wide and 3 squares tall**.
- A **letter** uses six colours, each exactly once: red, green, blue, yellow, cyan,
  magenta. Which colour sits where tells you the letter.
- A **digit** uses black, white and grey, two squares of each.

Our strip is 3 squares tall and 28 squares wide. 28 / 2 = **14 characters**.

Think of it like flag semaphore: the same six colours every time, and only the
arrangement changes.

## Step 3 — turn the picture into a grid of colour names

A program reads the middle of each square (the edges are slightly blurred) and names
the colour:

```bash
python3 -I solve.py chall.png --grid
# R G B C R G R M Y B k w k g M R C M Y B Y B R M Y B R G
# M Y M R Y B G Y G C g w w k G Y B R C G C M G Y G C M Y
# B C Y G C M B C M R k g g w B C G Y M R R G B C M R B C
# CTFBM90AWNPBMC
```

`R G B Y C M` = red, green, blue, yellow, cyan, magenta. `k w g` = black, white, grey.

## Step 4 — read it two columns at a time

Take the first two columns. Top to bottom they read `RG`, `MY`, `BC`. Look that
pattern up in the Hexahue table and it is the letter **C**. The next two columns are
`BC`, `MR`, `YG` = **T**, then `RG`, `YB`, `CM` = **F**. Carry on to the end:

```
C T F B M 9 0 A W N P B M C
```

The 6th and 7th characters are the black, white and grey ones, so they are digits:
`9` and `0`.

## Step 5 — make sure we didn't fool ourselves

Two checks.

First, is the lookup table right? A wrong table still gives letters, just the wrong
ones. So download the official pictures of every letter and digit and compare:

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
    if solve.TABLE.get("".join(solve.read_grid(f))) != ch:
        bad += 1; print("MISMATCH", ch)
print(len(glob.glob("ref/*.png")), "reference glyphs,", bad, "mismatches")
PY
# 36 reference glyphs, 0 mismatches
```

Second, turn our answer back into squares and compare with the picture:

```bash
python3 -I solve.py chall.png --verify
# roundtrip: identical
```

## Step 6 — is anything else hidden?

The colours are not perfectly flat: a "255" is sometimes "254". Hidden data is often
tucked into exactly that last bit, so it is worth checking. Here it is a false lead:

- The speckle repeats in a small 8-pixel tile. Real hidden data would not repeat.
- Channels that are 0 stay 0, which normal bit-hiding would not respect.
- Reading the bits out gives no readable text.

It is leftover noise from how the image was saved.

## What to remember

- **Coloured squares in a 2x3 pattern with six hues = Hexahue.** Black, white and grey
  squares are digits.
- **Sample the middle of a block**, not the edge, and round to the nearest known colour.
- **Check a lookup table against a real reference.** A table typed from memory can be
  subtly wrong and still look like it works.
- **Noise in the lowest bit is not automatically a secret.** If it repeats in a tile,
  it is an artefact.
- **No description means no flag format.** Report what you decoded and say what you
  could not confirm.
