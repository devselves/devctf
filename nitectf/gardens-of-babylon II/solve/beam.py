#!/usr/bin/env python3
"""Beam search for the missing part of a per-instance codebook.

Given a seed whose base codebook (PRINT, LDI, IN, OP2, STORE, HALT, LOAD) is known, parse the dense
region from its first instruction to the final branch, inventing new opcodes (codeword 3..6 bits,
format from FMTS) where the bits match nothing known.  States are scored by data-flow plausibility.
usage: beam.py fw.hex cb.json [beam_width]
"""
import json, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of
from landmarks import find_run

W = {'r': 3, 'i8': 8, 'i64': 64, 't16': 16, 'i6': 6, 'i4': 4, 'i5': 5, 'i16': 16, 'i32': 32}
FMTS = [('r',), ('r', 'r'), ('r', 'i6'), ('r', 'i8'), ('r', 'i64'), ('r', 'r', 'r'), ()]
DENSE_BAD = {'IN', 'PRINT', 'HALT'}


def decode(b, pos, cb):
    for code, (name, fmt) in cb.items():
        if b.startswith(code, pos):
            q = pos + len(code); ops = []
            for f in fmt:
                ops.append((f, int(b[q:q + W[f]], 2))); q += W[f]
            return code, name, fmt, ops, q
    return None


def prefix_free_with(code, cb):
    return not any(k.startswith(code) or code.startswith(k) for k in cb)


class St:
    __slots__ = ('pos', 'cb', 'new', 'defined', 'pending', 'stored', 'score', 'trace')

    def __init__(self, **kw):
        for k, v in kw.items(): setattr(self, k, v)

    def child(self):
        return St(pos=self.pos, cb=self.cb, new=self.new, defined=self.defined, pending=self.pending,
                  stored=self.stored, score=self.score, trace=self.trace)


def apply(st, code, name, fmt, ops, q):
    """update data-flow state; return False to reject."""
    if name in DENSE_BAD: return False
    regs = [v for f, v in ops if f == 'r']
    reads, writes = [], []
    if name == 'LDI':
        writes = regs[:1]
    elif name == 'LOAD':
        writes = regs[:1]
        addr = ops[1][1]
        if addr not in st.stored: st.score -= 4
    elif name == 'STORE':
        reads = regs[:1]; st.stored = st.stored | {ops[1][1]}
    elif name == 'BR':
        reads = regs[:1]
    else:                                   # generic ALU: first reg is dst+src, others are sources
        reads = regs; writes = regs[:1]
    for r in reads:
        if r not in st.defined: st.score -= 3
    if st.pending is not None:
        if st.pending not in reads: st.score -= 2
        st.pending = None
    if name == 'LDI': st.pending = regs[0]
    if writes: st.defined = st.defined | set(writes)
    st.trace = st.trace + ((st.pos, name, tuple(o[1] for o in ops)),)
    st.pos = q
    return True


def search(b, cb, start, defined, stored, end_br, br_codes, width=400, maxnew=14):
    init = St(pos=start, cb=dict(cb), new=0, defined=frozenset(defined), pending=None,
              stored=frozenset(stored), score=0.0, trace=())
    beam, done = [init], []
    while beam:
        nxt = []
        for st in beam:
            if st.pos > end_br: continue
            if st.pos == end_br:
                # the final branch: code + rAcc + t16, code must be new or already BR
                for bc in br_codes:
                    if bc in st.cb and st.cb[bc][0] != 'BR': continue
                    if bc not in st.cb and not prefix_free_with(bc, st.cb): continue
                    done.append((st.score, st.new, bc, st))
                continue
            d = decode(b, st.pos, st.cb)
            if d:
                c = st.child()
                if apply(c, *d): nxt.append(c)
                continue
            if st.new >= maxnew: continue
            for L in range(3, 7):
                code = b[st.pos:st.pos + L]
                if not prefix_free_with(code, st.cb): continue
                for fmt in FMTS:
                    c = st.child()
                    c.cb = dict(st.cb); c.cb[code] = (f'U{len(c.cb)}', fmt); c.new = st.new + 1; c.score -= 1.0
                    d2 = decode(b, st.pos, c.cb)
                    if apply(c, *d2): nxt.append(c)
        nxt.sort(key=lambda s: (-s.score, s.new))
        beam = nxt[:width]
    done.sort(key=lambda t: (-t[0], t[1]))
    return done


def main():
    b = bits_of(open(sys.argv[1]).read())
    cb = {k: (v[0], tuple(v[1])) for k, v in json.load(open(sys.argv[2])).items()}
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 400
    name = {v[0]: k for k, v in cb.items()}
    pr = name['PRINT']; w = len(pr) + 8
    wl = find_run(b, pr, w, b'WELCOME\n')
    # walk the known prefix: banner + read phase + LDI acc
    pos, defined, stored = 0, set(), set()
    while True:
        d = decode(b, pos, cb)
        if not d: break
        code, nm, fmt, ops, q = d
        regs = [v for f, v in ops if f == 'r']
        if nm in ('LDI', 'LOAD', 'IN', 'OP2'): defined.add(regs[0])
        if nm == 'IN': defined.add(regs[0])
        if nm == 'STORE': stored.add(ops[1][1])
        if nm == 'LDI' and len(stored) == 4: pos = q; break          # LDI acc right after 4th STORE
        pos = q
    acc = regs[0]
    best = None
    for Lb in range(3, 7):
        end_br = wl - 19 - Lb
        bc = b[end_br:end_br + Lb]
        if int(b[end_br + Lb:end_br + Lb + 3], 2) != acc: continue
        res = search(b, cb, pos, defined, stored, end_br, [bc], width)
        print(f'BR len {Lb} code {bc}: {len(res)} complete parses; best score {res[0][0] if res else None}')
        if res and (best is None or res[0][0] > best[0]): best = res[0]
    if not best: print('no parse'); return
    score, new, bc, st = best
    print('score', score, 'new ops', new, 'BR', bc)
    for k, v in sorted(st.cb.items(), key=lambda kv: kv[1][0]): print(f'  {k:7s} {v[0]:6s} {",".join(v[1])}')
    out = {k: [v[0], list(v[1])] for k, v in st.cb.items()}; out[bc] = ['BR', ['r', 't16']]
    json.dump(out, open(sys.argv[2].replace('.json', '.full.json'), 'w'))
    with open(sys.argv[2].replace('.json', '.trace.txt'), 'w') as f:
        for p, nm, ops in st.trace: f.write(f'{p:5d} {nm:6s} {ops}\n')
    print('trace ->', sys.argv[2].replace('.json', '.trace.txt'), len(st.trace), 'insns')


if __name__ == '__main__':
    main()
