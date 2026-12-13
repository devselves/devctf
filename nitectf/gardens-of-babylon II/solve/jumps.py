#!/usr/bin/env python3
"""Search for the DENIED / WELCOME bit offsets written as an n-bit field anywhere in the stream."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search
from landmarks import find_run

for path in sys.argv[1:]:
    b = bits_of(open(path).read())
    w, s, p, rev, rest = search(b)[0]; op = rest[0].split('|')[0]
    wl = find_run(b, op, w, b'WELCOME\n'); de = find_run(b, op, w, b'DENIED\n', wl)
    print(f'== {path} nbits={len(b)} WELCOME@{wl} DENIED@{de} halt1@{wl + 8 * w}')
    for name, tgt in (('DENIED', de), ('WELCOME', wl), ('HALT1', wl + 8 * w)):
        for n in range(13, 17):
            pat = format(tgt, f'0{n}b')
            hits = [i for i in range(len(b) - n) if b[i:i + n] == pat]
            if hits: print(f'   {name:7s} as {n}-bit: {hits[:12]}{" ..." if len(hits) > 12 else ""} ({len(hits)})')
