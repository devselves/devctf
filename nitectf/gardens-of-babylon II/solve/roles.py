#!/usr/bin/env python3
"""Role statistics for the U-ops of every fully parsed seed (cb2/<s>.trace.txt + cb2/<s>.full.json)."""
import ast, glob, json, re
from collections import Counter, defaultdict


def load_trace(path):
    out = []
    for ln in open(path):
        m = re.match(r'\s*(\d+)\s+(\S+)\s+(\(.*\))', ln)
        if m: out.append((int(m[1]), m[2], ast.literal_eval(m[3])))
    return out


def features(tr, acc):
    feat = defaultdict(Counter)
    last_ldi = {}                          # reg -> constant (set by most recent LDI)
    mov_tmp = set()                        # regs that hold a fresh MOV-copy (temp)
    for i, (p, nm, ops) in enumerate(tr):
        if not nm.startswith('U'):
            if nm == 'LDI': last_ldi[ops[0]] = ops[1]; mov_tmp.discard(ops[0])
            elif nm == 'LOAD': last_ldi.pop(ops[0], None); mov_tmp.discard(ops[0])
            continue
        f = feat[nm]; f['n'] += 1
        if len(ops) == 2 and isinstance(ops[1], int):
            d, s = ops
            nxt = tr[i + 1] if i + 1 < len(tr) else None
            # is it an imm6 op? (we don't know format here, caller passes)
            f[f'arg1_max'] = max(f['arg1_max'], s)
            if d == acc: f['dst_acc'] += 1
            if s in last_ldi:
                f['src_const'] += 1
                if last_ldi[s] & 1: f['const_odd'] += 1
            if d in mov_tmp: f['dst_tmp'] += 1
            if s in mov_tmp: f['src_tmp'] += 1
            # MOV candidate: next insn modifies d with an imm6 op, then d is combined into s
            if nxt and nxt[1].startswith('U') and nxt[2][0] == d: f['next_same_dst'] += 1
        # update temp/const tracking (approximate)
        d = ops[0]
        last_ldi.pop(d, None)
    return feat


def main():
    rows = defaultdict(list)
    for tf in sorted(glob.glob('cb2/*.trace.txt')):
        s = tf.split('/')[-1].split('.')[0]
        cb = json.load(open(f'cb2/{s}.full.json'))
        tr = load_trace(tf)
        acc = next(ops[0] for p, nm, ops in tr if nm == 'LDI') if tr else None
        # acc = register OR'd into most at the end: take dst of last U-op
        acc = tr[-1][2][0]
        fmt = {v[0]: tuple(v[1]) for v in cb.values()}
        # MOV detection pass: op X such that 'X t,x ; Y t,k ; Z x,t' (Y has imm6 fmt)
        movs = Counter()
        for i in range(len(tr) - 2):
            a, b, c = tr[i], tr[i + 1], tr[i + 2]
            if a[1].startswith('U') and b[1].startswith('U') and c[1].startswith('U') and \
               fmt[b[1]] == ('r', 'i6') and fmt[a[1]] == ('r', 'r') and b[2][0] == a[2][0] and c[2] == (a[2][1], a[2][0]):
                movs[(a[1], b[1], c[1])] += 1
        feat = features(tr, acc)
        for nm, f in feat.items():
            rows[s].append((nm, fmt[nm], dict(f)))
        print(f'seed {s:>3} acc=r{acc} xorshift-templates {dict(movs)}')
        for nm, fm, f in sorted(rows[s], key=lambda r: r[0]):
            print(f'     {nm:4s} {",".join(fm):6s} {f}')


if __name__ == '__main__':
    main()
