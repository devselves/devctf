#!/usr/bin/env python3
"""Bootstrap a per-seed codebook from landmarks: PRINT, LDI, IN, OP2, STORE, HALT, LOAD, BR.
Prints the json codebook path(s) and the first unknown position after the read phase."""
import json, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search
from landmarks import find_run
from blocks2 import analyse

def prefix_ok(codes):
    cs = list(codes)
    return all(not (a != b and b.startswith(a)) for a in cs for b in cs) and len(set(cs)) == len(cs)

def boot(path):
    b = bits_of(open(path).read())
    w, s, p, rev, rest = search(b)[0]; pr = rest[0].split('|')[0]
    wl = find_run(b, pr, w, b'WELCOME\n'); de = find_run(b, pr, w, b'DENIED\n', wl)
    halt = b[wl + 8 * w: de]
    r = analyse(path)
    if not r: return None
    _, ldi, blocks, tail = r
    post = blocks[1][0]; store = post[:-11]
    U = blocks[0][2]; L = len(U); rT = U[-3:]
    outs = []
    for k in range(6, L - 9 + 1):           # I1 = U[:k], k-3 = len(op1); op2 = U[k:L-6]
        if U[k - 3:k] != rT: continue
        op1, op2 = U[:k - 3], U[k:L - 6]
        if not (3 <= len(op1) <= 6 and 3 <= len(op2) <= 6): continue
        cb = {pr: ['PRINT', ['i8']], ldi: ['LDI', ['r', 'i64']], op1: ['IN', ['r']], op2: ['OP2', ['r', 'r']],
              store: ['STORE', ['r', 'i8']], halt: ['HALT', []]}
        if len(cb) == 6 and prefix_ok(cb): outs.append(cb)
    return b, wl, de, outs

if __name__ == '__main__':
    for path in sys.argv[1:]:
        r = boot(path)
        if not r: print(path, 'FAIL'); continue
        b, wl, de, outs = r
        print(path, 'candidates', len(outs), [{v[0]: k for k, v in cb.items()} for cb in outs])
        seed = path.split('/')[-1].split('.')[0]
        for i, cb in enumerate(outs):
            json.dump(cb, open(f'cb/{seed}_{i}.json', 'w'))
