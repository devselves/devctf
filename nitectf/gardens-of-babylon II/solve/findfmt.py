#!/usr/bin/env python3
"""Find word width / bit layout from the known banner 'N26-Z READY\\nKEY? ' printed at the start."""
import sys

S = b'N26-Z READY\nKEY? '

def bits_of(hexs):
    return ''.join(f'{int(c, 16):04b}' for c in hexs.strip())

def search(b, maxw=40):
    hits = []
    for w in range(9, maxw + 1):
        for start in range(0, 2 * w):          # program may start a bit later (header?)
            words = [b[start + i * w: start + (i + 1) * w] for i in range(len(S))]
            if len(words[-1]) < w: continue
            for p in range(0, w - 7):           # 8-bit char field at bit p (msb-first within word)
                for rev in (False, True):
                    ok = True
                    for wd, ch in zip(words, S):
                        f = wd[p:p + 8]
                        if rev: f = f[::-1]
                        if int(f, 2) != ch: ok = False; break
                    if ok:
                        rest = {wd[:p] + '|' + wd[p + 8:] for wd in words}
                        hits.append((w, start, p, rev, sorted(rest)))
    return hits

if __name__ == '__main__':
    for path in sys.argv[1:]:
        b = bits_of(open(path).read())
        h = search(b)
        print(path, 'nbits', len(b), '->', [(w, s, p, r, rest) for w, s, p, r, rest in h][:3] if h else 'NO HIT')
