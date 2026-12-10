# investigation_encoded_1 — the beginner's walk-through

**Goal:** a program turned some secret text into a short blob of bytes. We have the
program and the blob. Turn the blob back into text.

**Flag:** `encodedkngiflfpdd`

Every command below is copy-pasteable. `cd` into the challenge folder first:

```bash
cd "The Gauntlet/Forensics/investigation_encoded_1"
```

## Step 1 — look at what we have

```bash
file investigation-encoded-1-mystery     # a Linux program (not stripped = has names!)
od -An -tx1 investigation-encoded-1-output   # 22 bytes of "encoded" data
```

"Not stripped" is great news: the program kept its function and variable names, so
we can read its design without guessing.

```bash
nm investigation-encoded-1-mystery | grep ' [TtRr] '
```

You'll see functions `encode`, `isValid`, `lower`, `getValue`, `save`, and two
constants: **`secret`** and **`matrix`**. Those two are the whole puzzle.

## Step 2 — figure out the alphabet

The program only accepts some characters. Disassemble the checker:

```bash
objdump -d -M intel --no-show-raw-insn investigation-encoded-1-mystery \
  --start-address=0x1291 --stop-address=0x12d8
```

It accepts letters `a–z`, `A–Z`, and the space. After the program lowercases
everything, that's **26 letters + space = 27 things**. Remember that number.

## Step 3 — read the two constants

```bash
objdump -s -j .rodata investigation-encoded-1-mystery
```

- **`secret`** is 37 bytes of random-looking data. 37 bytes × 8 = **296 bits**.
- **`matrix`** is a list of **27 number pairs** (there's our 27!). Each pair is
  `(length, offset)`.

The trick: the "offset" of each pair is just the running total of all the
"lengths" before it. In other words, `matrix` chops the 296 bits of `secret` into
27 pieces, back to back — one piece per letter. Piece #0 is for `a`, #1 for `b`, …,
#25 for `z`, #26 for space.

Think of it like a codebook: **each letter = a specific run of bits taken out of
`secret`.**

## Step 4 — the one rule that makes decoding possible

The bit-pieces have different lengths and nothing marks where one ends. That only
works if **no piece is the beginning of another piece** (a "prefix-free" code). If
that holds, you can read the blob bit by bit and the moment the bits you've
collected match a codebook entry, that's your letter — no ambiguity.

## Step 5 — run the solver

```bash
python3 -I solve.py
# FLAG: 'encodedkngiflfpdd '
```

`solve.py` does exactly the above: pulls `secret` and `matrix` out of the binary,
rebuilds the 27 codewords, checks they're prefix-free, then walks the 22-byte blob
and spits out the text.

## Step 6 — make sure we didn't fool ourselves

The best proof: take our answer, **encode it again**, and check we get the exact
same blob back.

```bash
python3 -I - <<'PY'
import pathlib
d=pathlib.Path("investigation-encoded-1-mystery").read_bytes()
secret=d[0x2020:0x2045]; raw=d[0x2060:0x2060+27*8]
mat=[(int.from_bytes(raw[i*8:i*8+4],'little'),int.from_bytes(raw[i*8+4:i*8+8],'little')) for i in range(27)]
bit=lambda b,i:(b[i//8]>>(7-i%8))&1
def enc(c):
    idx=26 if c==' ' else ord(c)-97; l,o=mat[idx]
    return ''.join(str(bit(secret,o+j)) for j in range(l))
bits=''.join(enc(c) for c in "encodedkngiflfpdd ")
while len(bits)%8: bits+='0'
print(bytes(int(bits[i:i+8],2) for i in range(0,len(bits),8)).hex())
PY
# 8e8eba3bb8ea23a8eb8e8ee8a2ba2ea2ba2ee8ea3a80   <- same as `od` showed. 
```

Same bytes → our decode is correct.

## What to remember

- **Not-stripped binaries leak their design.** `nm` + `objdump` beat guessing.
- A **(length, offset)** table whose offsets are a running sum is a classic way to
  pack many variable-length codes into one flat blob.
- A variable-length code only decodes if it's **prefix-free**; then greedy
  "shortest match wins" reads it with no backtracking.
- When you think you've solved an encoder, **re-encode your answer** and compare —
  that turns "looks right" into "is right".
