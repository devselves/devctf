#!/usr/bin/env python3
"""tryops.py fw cb.json pos : try each (codelen 3..6, fmt) for the unknown op at pos; walk on; rank by decoded count."""
import json, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of
from walk import decode_at, W

FMTS = [[], ['r'], ['r', 'r'], ['r', 'i8'], ['r', 'i6'], ['r', 'i64'], ['i8'], ['t16'], ['r', 't16'], ['r', 'r', 'r'], ['r', 'i5'], ['r', 'i4']]

def walk(b, pos, cb, n=200):
    tr = []
    for _ in range(n):
        d = decode_at(b, pos, cb)
        if not d: break
        tr.append(f'{d[0]} {",".join(d[1])}'); pos = d[2]
    return pos, tr

b = bits_of(open(sys.argv[1]).read()); cb = {k: tuple(v) for k, v in json.load(open(sys.argv[2])).items()}; pos = int(sys.argv[3])
res = []
for L in range(3, 7):
    code = b[pos:pos + L]
    if any(k.startswith(code) or code.startswith(k) for k in cb): continue
    for f in FMTS:
        c2 = dict(cb); c2[code] = ('X', tuple(f))
        end, tr = walk(b, pos, c2)
        res.append((len(tr), end, code, f, tr))
res.sort(key=lambda r: -r[0])
for n, end, code, f, tr in res[:8]:
    print(f'{n:3d} end={end} {code}:{f}  ' + ' ; '.join(tr[:10]))
