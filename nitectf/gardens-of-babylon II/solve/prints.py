#!/usr/bin/env python3
"""Locate every run of print-char instructions (opcode prefix found from the banner)."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search

for path in sys.argv[1:]:
    b = bits_of(open(path).read())
    w, s, p, rev, rest = search(b)[0]
    op = rest[0].split('|')[0]
    print(f'== {path} width={w} printop={op} nbits={len(b)}')
    i = 0
    while i < len(b) - w:
        j, out = i, ''
        while b[j:j + len(op)] == op and j + w <= len(b):
            c = int(b[j + len(op): j + w], 2)
            out += chr(c) if 32 <= c < 127 else f'\\x{c:02x}'
            j += w
        if len(out) >= 3:
            print(f'  bit {i:5d}..{j:5d}: {out!r}')
            i = j
        else:
            i += 1
