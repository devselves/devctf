#!/usr/bin/env python3
"""Bits leading up to the single branch-to-DENIED that ends right before WELCOME."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search
from landmarks import find_run

for path in sys.argv[1:]:
    b = bits_of(open(path).read())
    w, s, p, rev, rest = search(b)[0]; op = rest[0].split('|')[0]
    wl = find_run(b, op, w, b'WELCOME\n'); de = find_run(b, op, w, b'DENIED\n', wl)
    t16 = b[wl - 16: wl]
    print(f'{path:10s} DENIED={de:5d}={format(de, "016b")} pre40={b[wl - 56: wl - 16]} | t16={t16} ok={int(t16, 2) == de}')
