#!/usr/bin/env python3
"""Show the read phase: for each sample split the bits after the banner into periodic runs."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search

def period_runs(b, start, end, minrep=4):
    """greedy: at each pos find smallest period P (8..40) repeating >= minrep times"""
    i, out = start, []
    while i < end:
        best = None
        for P in range(8, 41):
            k = 1
            while b[i + k * P: i + (k + 1) * P] == b[i: i + P] and i + (k + 1) * P <= end: k += 1
            if k >= minrep and (best is None or k * P > best[0] * best[1]): best = (k, P)
        if best:
            out.append(('REP', i, best[1], best[0], b[i:i + best[1]])); i += best[0] * best[1]
        else:
            if out and out[-1][0] == 'RAW': out[-1] = ('RAW', out[-1][1], out[-1][2] + b[i])
            else: out.append(('RAW', i, b[i]))
            i += 1
    return out

for path in sys.argv[1:]:
    b = bits_of(open(path).read())
    w = search(b)[0][0]
    print(f'== {path} w={w}')
    for r in period_runs(b, 17 * w, 17 * w + 1100):
        if r[0] == 'REP': print(f'   {r[1]:5d} REP P={r[2]} x{r[3]}  {r[4]}')
        else: print(f'   {r[1]:5d} RAW len={len(r[2])}  {r[2]}')
