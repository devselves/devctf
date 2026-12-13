#!/usr/bin/env python3
"""Extend unique codebooks with LOAD (first unknown op reading a stored address) and BR (op before target16).
Then walk each seed to its first unknown opcode and dump context. Writes cb2/<seed>.json"""
import glob, json, os, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of
from walk import decode_at

def prefix_ok(codes):
    cs = list(codes)
    return len(set(cs)) == len(cs) and all(not (a != b and b.startswith(a)) for a in cs for b in cs)

def walk_until_unknown(b, cb, pos=0, limit=4000):
    trace = []
    while pos < len(b):
        d = decode_at(b, pos, cb)
        if not d: return pos, trace
        trace.append((pos,) + d[:2]); pos = d[2]
    return pos, trace

def main():
    os.makedirs('cb2', exist_ok=True)
    seeds = sorted({f.split('/')[-1].split('_')[0] for f in glob.glob('cb/*_0.json')}, key=int)
    for seed in seeds:
        if os.path.exists(f'cb/{seed}_1.json'): continue        # ambiguous: skip for now
        cb = {k: tuple(v) for k, v in json.load(open(f'cb/{seed}_0.json')).items()}
        b = bits_of(open(f'fw/{seed}.hex').read())
        pos, tr = walk_until_unknown(b, cb)
        stored = {int(o[1]) for p, n, o in tr if n == 'STORE'}
        load = None
        for L in range(3, 7):
            code = b[pos:pos + L]
            if not prefix_ok(list(cb) + [code]): continue
            a = int(b[pos + L + 3: pos + L + 11], 2)
            if a in stored: load = code; break
        if load: cb[load] = ('LOAD', ('r', 'i8'))
        # BR: the instruction ending right before WELCOME: code + r + t16
        wl = None
        pr = [k for k, v in cb.items() if v[0] == 'PRINT'][0]; w = len(pr) + 8
        for i in range(len(b) - 8 * w, 0, -1):
            if all(b[i + k * w: i + k * w + len(pr)] == pr and int(b[i + k * w + len(pr): i + (k + 1) * w], 2) == c for k, c in enumerate(b'WELCOME\n')):
                wl = i; break
        br = None
        for L in range(3, 7):
            code = b[wl - 19 - L: wl - 19]
            if prefix_ok(list(cb) + [code]):
                br = code if br is None else br   # take shortest valid; ambiguity noted below
        json.dump({k: list(v) for k, v in cb.items()}, open(f'cb2/{seed}.json', 'w'))
        pos2, tr2 = walk_until_unknown(b, cb)
        last = ' ; '.join(f'{n} {",".join(o)}' for p, n, o in tr2[-3:])
        print(f'{seed:>3} load={load} brcands={[b[wl-19-L:wl-19] for L in range(3,7) if prefix_ok(list(cb)+[b[wl-19-L:wl-19]])]} stop@{pos2} after[{last}] next={b[pos2:pos2+48]}')

if __name__ == '__main__':
    main()
