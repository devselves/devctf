#!/usr/bin/env python3
"""Walk a firmware with a partial codebook; stop at the first unknown codeword and show context.
usage: walk.py fw.hex start codebook.json [maxinsn]"""
import json, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of

W = {'r': 3, 'i8': 8, 'i64': 64, 't16': 16, 'i6': 6, 'i4': 4, 'i5': 5, 'i16': 16, 'i32': 32}

def decode_at(b, pos, cb):
    for code, (name, fmt) in cb.items():
        if b.startswith(code, pos):
            q = pos + len(code); ops = []
            for f in fmt:
                v = int(b[q:q + W[f]], 2); q += W[f]
                ops.append(f'r{v}' if f == 'r' else hex(v) if f in ('i64', 'i32') else str(v))
            return name, ops, q
    return None

def main():
    b = bits_of(open(sys.argv[1]).read()); pos = int(sys.argv[2])
    cb = {k: tuple(v) for k, v in json.load(open(sys.argv[3])).items()}
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 400
    for _ in range(n):
        d = decode_at(b, pos, cb)
        if not d:
            print(f'{pos:5d}  ??? {b[pos:pos + 70]}'); return
        name, ops, q = d
        print(f'{pos:5d}  {name:6s} {", ".join(ops)}')
        pos = q
        if pos >= len(b): return

if __name__ == '__main__':
    main()
