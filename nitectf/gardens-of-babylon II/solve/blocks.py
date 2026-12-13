#!/usr/bin/env python3
"""Exact read-phase segmentation: 4 x [LDI-head | imm64=0 | unit x8 | post]."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search

def seg(b, w):
    pos = 17 * w; out = []
    for blk in range(4):
        found = None
        # unit start u: after a head (3..10 bits) + 64 zeros
        for head in range(3, 12):
            u = pos + head + 64
            if b[pos + head: u] != '0' * 64: continue
            for L in range(10, 40):
                U = b[u: u + L]
                if all(b[u + k * L: u + (k + 1) * L] == U for k in range(8)) and b[u + 8 * L: u + 9 * L] != U:
                    found = (head, L); break
            if found: break
        if not found: out.append(None); break
        head, L = found
        u = pos + head + 64
        out.append((b[pos: pos + head], b[u: u + L]))
        pos = u + 8 * L
        # post: bits up to next block head; we don't know length yet -> record 40 bits
        out[-1] = out[-1] + (pos,)
    return out

for path in sys.argv[1:]:
    b = bits_of(open(path).read()); w = search(b)[0][0]
    r = seg(b, w)
    print(f'{path:10s}', ' || '.join(f'{x[0]} {x[1]}' if x else 'FAIL' for x in r))
