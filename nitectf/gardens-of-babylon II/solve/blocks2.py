#!/usr/bin/env python3
"""Read phase with learned LDI code: 4 x [LDI code|rA|imm64=0][unit x8][POST], unit = [IN rT][OP2 rA rT]."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search

def unit_at(b, u):
    for L in range(12, 30):
        U = b[u: u + L]
        if all(b[u + k * L: u + (k + 1) * L] == U for k in range(8)): return L
    return None

def first_block(b, pos):
    """head h: code + 3-bit reg; require unit reg structure rA == U[L-6:L-3]."""
    for h in range(5, 11):
        u = pos + h + 64
        if b[pos + h: u] != '0' * 64: continue
        L = unit_at(b, u)
        if L and b[u + L - 6: u + L - 3] == b[pos + h - 3: pos + h]:
            return h, L
    return None

def analyse(path):
    b = bits_of(open(path).read()); w = search(b)[0][0]
    pos = 17 * w
    fb = first_block(b, pos)
    if not fb: return None
    h, L = fb
    ldi = b[pos: pos + h - 3]
    blocks = []
    for k in range(4):
        # find next LDI code + reg + 64 zeros + unit
        q = pos
        while True:
            if b[q: q + len(ldi)] == ldi and b[q + len(ldi) + 3: q + len(ldi) + 67] == '0' * 64:
                u = q + len(ldi) + 67; Lk = unit_at(b, u)
                if Lk and b[u + Lk - 6: u + Lk - 3] == b[q + len(ldi): q + len(ldi) + 3]: break
            q += 1
            if q > pos + 200: return None
        gap = b[pos: q]                       # POST of previous block
        rA = b[q + len(ldi): q + len(ldi) + 3]
        U = b[u: u + Lk]
        blocks.append((gap, rA, U))
        pos = u + 8 * Lk
    tail = b[pos: pos + 60]
    return w, ldi, blocks, tail

if __name__ == '__main__':
    for path in sys.argv[1:]:
        r = analyse(path)
        if not r: print(path, 'FAIL'); continue
        w, ldi, blocks, tail = r
        print(f'{path:10s} LDI={ldi:6s} ' + ' '.join(f'[post:{g}] rA={a} U={U}' for g, a, U in blocks) + f' [post4..:{tail}]')
