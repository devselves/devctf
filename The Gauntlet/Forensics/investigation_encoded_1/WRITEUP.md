# The Gauntlet — investigation_encoded_1 (prefix-code reverse engineering)

**Category:** Forensics / Reverse Engineering · **Technique:** reconstruct a
variable-length **prefix (Huffman-style) code** from two `.rodata` tables in an
unstripped ELF, then decode a recovered bitstream.
**Origin:** CyLab Academy — *investigation_encoded_1*
**Given:** `investigation-encoded-1-mystery` (the encoder binary) and
`investigation-encoded-1-output` (the encoded bitstream).
**Flag:** `encodedkngiflfpdd` (non-`academy{...}` format, as warned; the encoder
also emits a trailing space).
**Status:** **SOLVED** offline — decode verified by re-encoding back to the exact
output bytes.

## 0. Recon — what are we holding?

```bash
cd "The Gauntlet/Forensics/investigation_encoded_1"
file investigation-encoded-1-mystery
#  ELF 64-bit LSB pie executable, x86-64, ... not stripped
od -An -tx1 investigation-encoded-1-output      # 22 bytes = the bitstream
#  8e 8e ba 3b b8 ea 23 a8 eb 8e 8e e8 a2 ba 2e a2 ba 2e e8 ea 3a 80
```

Not stripped — the symbol table hands us the whole design:

```bash
nm investigation-encoded-1-mystery | grep -E ' [TtRrBb] '
#  ... T encode  T getValue  T isValid  T lower  T save  T main
#  0000000000002020 r secret      <- flat byte block
#  0000000000002060 r matrix      <- table of int pairs
#  ... B flag  B output  B remain  B buffChar
```

## 1. The alphabet (how big is it?)

`isValid` accepts the characters the encoder will take:

```bash
objdump -d -M intel --no-show-raw-insn investigation-encoded-1-mystery \
  --start-address=0x1291 --stop-address=0x12d8        # isValid
```

It returns 1 for `a–z` (0x61–0x7a), `A–Z` (0x41–0x5a), and **space** (0x20).
After lowercasing that is **26 letters + space = 27 symbols** — which must match
the size of one of the constant tables.

## 2. The two tables

```bash
objdump -s -j .rodata investigation-encoded-1-mystery
```

- **`secret` @ 0x2020** — 37 bytes ending in `0x80`:
  `b8 ea 8e ba 3a 88 ae 8e e8 aa 28 bb … e3 ae e3 ba 80`. A flat bit pool;
  37 × 8 = **296 bits**.
- **`matrix` @ 0x2060** — 27 pairs of little-endian int32 `(col1, col2)`:
  `(8,0) (12,8) (14,20) (10,34) (4,44) (12,48) …(14,278) (4,292)`.

Read the two columns against each other: **col2 is the running sum of col1**
(0, 0+8, 8+12, 20+14, …). So col1 = a slice **length**, col2 = that slice's
**bit-offset** into `secret`, and the slices tile `secret` end-to-end. Total bits
the pool must supply = Σcol1 = **296** — exactly `secret`'s size. That is the
"how many bits is the first array expected to supply" check.

## 3. How a character becomes bits (`encode`)

```bash
objdump -d -M intel --no-show-raw-insn investigation-encoded-1-mystery \
  --start-address=0x13b6 --stop-address=0x14ea        # encode
objdump -d -M intel --no-show-raw-insn investigation-encoded-1-mystery \
  --start-address=0x12d8 --stop-address=0x133a        # getValue (bit fetch)
```

The logic:

```c
c = lower(c);
if (c == ' ') c = '{';            // space is folded to '{' = 0x7b
idx     = c - 'a';                // a..z -> 0..25 ; '{' -> 26
off     = matrix[idx].col2;       // bit offset into secret
len     = matrix[idx].col1;       // number of bits
for (i = off; i < off + len; i++)
    save( getValue(i) );          // emit secret's bits, MSB-first
```

- `getValue(i)` returns bit `i` of `secret`, **MSB-first**:
  `(secret[i/8] >> (7 - i%8)) & 1`.
- `save(bit)` packs bits **MSB-first** and flushes a byte to `output` every 8 bits.

So each symbol's codeword is literally `secret[off : off+len]`, and the stream is
MSB-first both in and out.

## 4. Decode

Because the slices have different lengths with nothing between them, the code must
be **prefix-free** (no codeword a prefix of another) or it is ambiguous. Check that,
then greedily take the shortest matching slice at each step — no backtracking.

Run the solver (reads both tables straight out of the binary — nothing hardcoded):

```bash
python3 -I solve.py
#  FLAG: 'encodedkngiflfpdd '
```

### Proof it's right — round-trip

Re-encoding the decoded text reproduces the output **byte-for-byte**:

```bash
python3 -I - <<'PY'
import pathlib
d = pathlib.Path("investigation-encoded-1-mystery").read_bytes()
secret = d[0x2020:0x2045]
raw    = d[0x2060:0x2060+27*8]
mat = [(int.from_bytes(raw[i*8:i*8+4],'little'),
        int.from_bytes(raw[i*8+4:i*8+8],'little')) for i in range(27)]
bit = lambda b,i:(b[i//8]>>(7-i%8))&1
def enc(ch):
    idx = 26 if ch==' ' else ord(ch)-97
    l,o = mat[idx]
    return ''.join(str(bit(secret,o+j)) for j in range(l))
bits=''.join(enc(c) for c in "encodedkngiflfpdd ")
while len(bits)%8: bits+='0'
rt=bytes(int(bits[i:i+8],2) for i in range(0,len(bits),8))
print("roundtrip:", rt.hex())
print("output   :", pathlib.Path("investigation-encoded-1-output").read_bytes().hex())
PY
#  roundtrip: 8e8eba3bb8ea23a8eb8e8ee8a2ba2ea2ba2ee8ea3a80
#  output   : 8e8eba3bb8ea23a8eb8e8ee8a2ba2ea2ba2ee8ea3a80   <- identical
```

## Collected techniques

1. **Unstripped-ELF table recovery** — `nm` + `objdump -s -j .rodata` to lift
   constant arrays without a decompiler.
2. **Prefix-code reconstruction from (length, offset) pairs** — recognising a
   cumulative-offset column, slicing a flat bit pool into codewords, and verifying
   prefix-freeness before a backtrack-free greedy decode.
3. **MSB-first bit packing** — matching `getValue`/`save` bit order exactly, then
   round-tripping to prove the decode.
