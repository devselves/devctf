#!/usr/bin/env python3
"""
investigation_encoded_1 solver — canonical prefix-code (Huffman-style) decode.

The binary encodes flag.txt with a variable-length prefix code:
  - `secret` (.rodata @ 0x2020, 37 bytes = 296 bits) is a flat MSB-first bit pool.
  - `matrix` (.rodata @ 0x2060, 27 pairs of int32) = (length=col1, offset=col2);
    col2 is the cumulative sum of col1, so each symbol's codeword is the slice
    secret[offset : offset+length].
  - symbol index = char-'a'  (a..z -> 0..25);  space -> '{' -> 26.
Decoding `output` (the recovered bitstream, MSB-first) recovers the plaintext.

Reproduce the raw tables straight from the binary:
  objdump -s -j .rodata investigation-encoded-1-mystery   # bytes of secret + matrix
  od -An -tx1 investigation-encoded-1-output              # the bitstream to decode
"""
import sys, pathlib

HERE = pathlib.Path(__file__).parent
BIN  = HERE / "investigation-encoded-1-mystery"
OUT  = HERE / "investigation-encoded-1-output"

def read_rodata(path, vaddr, n, rodata_vaddr=0x2000, rodata_off=0x2000):
    """Read n bytes at virtual address `vaddr` from the ELF's .rodata."""
    data = pathlib.Path(path).read_bytes()
    off = rodata_off + (vaddr - rodata_vaddr)
    return data[off:off+n]

def bit(buf, i):            # MSB-first bit i (matches the binary's getValue/save)
    return (buf[i // 8] >> (7 - (i % 8))) & 1

def main():
    secret = read_rodata(BIN, 0x2020, 37)
    raw    = read_rodata(BIN, 0x2060, 27 * 8)
    matrix = [(int.from_bytes(raw[i*8:i*8+4], "little"),      # length (col1)
               int.from_bytes(raw[i*8+4:i*8+8], "little"))    # offset (col2)
              for i in range(27)]
    output = OUT.read_bytes()

    # sanity: col2 is the running sum of col1, and the whole table tiles secret
    assert sum(l for l, _ in matrix) == len(secret) * 8 == 296
    acc = 0
    for l, o in matrix:
        assert o == acc; acc += l

    # build codebook: index -> codeword bits ; char = 'a'+index, 26 -> space
    sym = lambda idx: ' ' if idx == 26 else chr(ord('a') + idx)
    codes = {}
    for idx, (ln, off) in enumerate(matrix):
        cw = ''.join(str(bit(secret, off + j)) for j in range(ln))
        codes[cw] = sym(idx)

    # prefix-free guarantees greedy shortest-match is unambiguous
    cws = list(codes)
    assert all(not (a != b and b.startswith(a)) for a in cws for b in cws), "not prefix-free"

    bits = ''.join(str(bit(output, i)) for i in range(len(output) * 8))
    out, cur = [], ''
    for b in bits:
        cur += b
        if cur in codes:
            out.append(codes[cur]); cur = ''
    flag = ''.join(out)
    print("FLAG:", repr(flag))
    if cur:
        print("leftover padding bits:", cur)

if __name__ == "__main__":
    sys.exit(main())
