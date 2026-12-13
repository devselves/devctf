#!/usr/bin/env python3
"""N26-Z per-instance solver: firmware hex -> 32-byte key.

ISA (fixed; only codewords / register allocation / constants are randomised per instance):
  PRINT i8 | HALT | LDI r,i64 | IN r | OP2 r,r (rA = rA>>8 | rT<<56) | STORE r,i8 | LOAD r,i8 | BR r,t16 (jnz)
  MOV XOR OR ADD SUB MUL : r,r      SHR ROL : r,i6
Codewords are a random prefix code, 3..6 bits each.
"""
import itertools, sys, time

M = (1 << 64) - 1
FW = {'r': 3, 'i8': 8, 'i64': 64, 't16': 16, 'i6': 6}
BANNER = b'N26-Z READY\nKEY? '


def bits_of(hexs):
    hexs = hexs.strip()
    return bin(int(hexs, 16))[2:].zfill(len(hexs) * 4)


def prefix_free(codes):
    cs = list(codes)
    if len(set(cs)) != len(cs): return False
    return not any(a != b and b.startswith(a) for a in cs for b in cs)


def compatible(code, cb):
    return not any(k.startswith(code) or code.startswith(k) for k in cb)


# ------------------------------------------------------------------ anchors
def find_print(b):
    for L in range(2, 8):
        w = L + 8; op = b[:L]
        if all(b[k * w:k * w + L] == op and int(b[k * w + L:(k + 1) * w], 2) == c for k, c in enumerate(BANNER)):
            return op, w
    raise ValueError('banner not found')


def find_run(b, op, w, text, frm=0):
    for i in range(frm, len(b) - w * len(text) + 1):
        if all(b[i + k * w:i + k * w + len(op)] == op and int(b[i + k * w + len(op):i + (k + 1) * w], 2) == c
               for k, c in enumerate(text)):
            return i
    return -1


def decode1(b, pos, cb):
    for code, (name, fmt) in cb.items():
        if b.startswith(code, pos):
            q = pos + len(code); ops = []
            for f in fmt:
                ops.append(int(b[q:q + FW[f]], 2)); q += FW[f]
            return name, tuple(ops), q
    return None


def read_phase_candidates(b, pos0, base):
    """yield (codebook, pos_after_LDI_acc, acc, stored_addrs, defined_regs)"""
    for Ll in range(3, 7):
        ldi = b[pos0:pos0 + Ll]
        if not compatible(ldi, base): continue
        if b[pos0 + Ll + 3:pos0 + Ll + 67] != '0' * 64: continue
        rA = b[pos0 + Ll:pos0 + Ll + 3]
        u = pos0 + Ll + 67
        for L in range(15, 22):
            U = b[u:u + L]
            if any(b[u + k * L:u + (k + 1) * L] != U for k in range(8)): continue
            if U[L - 6:L - 3] != rA: continue
            rT = U[L - 3:]
            for k in range(6, L - 8):
                if U[k - 3:k] != rT: continue
                op1, op2 = U[:k - 3], U[k:L - 6]
                if not (3 <= len(op1) <= 6 and 3 <= len(op2) <= 6): continue
                p = u + 8 * L
                for Ls in range(3, 7):
                    st = b[p:p + Ls]
                    cb = dict(base)
                    ok = True
                    for code, nm, fmt in ((ldi, 'LDI', ('r', 'i64')), (op1, 'IN', ('r',)), (op2, 'OP2', ('r', 'r')),
                                          (st, 'STORE', ('r', 'i8'))):
                        if not compatible(code, cb): ok = False; break
                        cb[code] = (nm, fmt)
                    if not ok: continue
                    r = verify_read(b, pos0, cb)
                    if r: yield (cb,) + r


def verify_read(b, pos, cb):
    """exact grammar: 4 x [LDI rA,0 ; 8x(IN rT ; OP2 rA,rT) ; STORE rA,a] ; LDI acc,0"""
    stored, defined = [], set()
    for blk in range(4):
        d = decode1(b, pos, cb)
        if not d or d[0] != 'LDI' or d[1][1] != 0: return None
        rA = d[1][0]; pos = d[2]; defined.add(rA)
        for i in range(8):
            d = decode1(b, pos, cb)
            if not d or d[0] != 'IN': return None
            rT = d[1][0]; pos = d[2]; defined.add(rT)
            d = decode1(b, pos, cb)
            if not d or d[0] != 'OP2' or d[1] != (rA, rT): return None
            pos = d[2]
        d = decode1(b, pos, cb)
        if not d or d[0] != 'STORE' or d[1][0] != rA: return None
        stored.append(d[1][1]); pos = d[2]
    d = decode1(b, pos, cb)
    if not d or d[0] != 'LDI' or d[1][1] != 0: return None
    if len(set(stored)) != 4: return None
    return d[2], d[1][0], frozenset(stored), frozenset(defined | {d[1][0]})


# ------------------------------------------------------------------ beam over the dense region
NEW_FMTS = (('RR', ('r', 'r')), ('RI6', ('r', 'i6')), ('LOAD', ('r', 'i8')))
QUOTA = {'RR': 6, 'RI6': 2, 'LOAD': 1}


class St:
    __slots__ = ('pos', 'cb', 'quota', 'defined', 'pending', 'stored', 'score', 'trace')


def step(st, name, ops, q):
    """apply data-flow scoring; returns new state or None."""
    if name in ('IN', 'PRINT', 'HALT', 'OP2', 'LDI0'): return None
    n = St(); n.pos = q; n.cb = st.cb; n.quota = st.quota; n.stored = st.stored; n.score = st.score
    n.defined = st.defined; n.pending = st.pending; n.trace = st.trace + ((st.pos, name, ops),)
    reads, writes = (), ()
    if name == 'LDI': writes = (ops[0],)
    elif name == 'LOAD':
        writes = (ops[0],)
        if ops[1] not in n.stored: n.score -= 4
    elif name == 'STORE':
        reads = (ops[0],); n.stored = n.stored | {ops[1]}
    else:
        reads = ops if name.startswith('UR') else (ops[0],)
        writes = (ops[0],)
    for r in reads:
        if r not in n.defined: n.score -= 3
    if n.pending is not None:
        if n.pending not in reads: n.score -= 2
        n.pending = None
    if name == 'LDI': n.pending = ops[0]
    if writes: n.defined = n.defined | set(writes)
    return n


def beam(b, cb0, start, defined, stored, br_ends, acc, width=200):
    s0 = St(); s0.pos = start; s0.cb = dict(cb0); s0.quota = dict(QUOTA); s0.defined = defined
    s0.pending = None; s0.stored = stored; s0.score = 0.0; s0.trace = ()
    beam_, done = [s0], []
    maxend = max(e for e, _ in br_ends)
    while beam_:
        nxt = []
        for st in beam_:
            if st.pos > maxend: continue
            hit = False
            for e, bc in br_ends:
                if st.pos == e:
                    if bc in st.cb or not compatible(bc, st.cb): continue
                    done.append(st); hit = True
            if hit: continue
            d = decode1(b, st.pos, st.cb)
            if d:
                n = step(st, *d)
                if n: nxt.append(n)
                continue
            for L in range(3, 7):
                code = b[st.pos:st.pos + L]
                if not compatible(code, st.cb): continue
                for kind, fmt in NEW_FMTS:
                    if st.quota[kind] <= 0: continue
                    name = 'LOAD' if kind == 'LOAD' else ('UR' if kind == 'RR' else 'UI') + str(len(st.cb))
                    if kind == 'LOAD':
                        a = int(b[st.pos + L + 3:st.pos + L + 11], 2)
                        if a not in st.stored: continue
                    cb = dict(st.cb); cb[code] = (name, fmt)
                    q = dict(st.quota); q[kind] -= 1
                    st2 = St()
                    st2.pos, st2.cb, st2.quota, st2.defined = st.pos, cb, q, st.defined
                    st2.pending, st2.stored, st2.score, st2.trace = st.pending, st.stored, st.score - 0.5, st.trace
                    d2 = decode1(b, st.pos, cb)
                    n = step(st2, *d2)
                    if n: nxt.append(n)
        nxt.sort(key=lambda s: -s.score)
        beam_ = nxt[:width]
    done.sort(key=lambda s: -s.score)
    return done


# ------------------------------------------------------------------ lift + invert
def rol(x, k): k &= 63; return ((x << k) | (x >> (64 - k))) & M if k else x
def ror(x, k): return rol(x, 64 - (k & 63))


def inv_xorshift_r(y, k):
    x = y
    for _ in range(64 // k + 1): x = y ^ (x >> k)
    return x


class N:
    __slots__ = ('op', 'a', 'b', 'k', 'val', 'id')
    c = 0

    def __init__(s, op, a=None, b=None, k=None, val=None):
        s.op, s.a, s.b, s.k, s.val = op, a, b, k, val; N.c += 1; s.id = N.c


def ev(n):
    a = n.a.val; o = n.op
    if o == 'SHR': return a >> n.k
    if o == 'ROL': return rol(a, n.k)
    b = n.b.val
    return {'XOR': a ^ b, 'OR': a | b, 'ADD': (a + b) & M, 'SUB': (a - b) & M, 'MUL': (a * b) & M}[o]


def lift(trace, sem, regs0):
    regs = dict(regs0); mem = {}; words = []; cons = []
    for p, name, ops in trace:
        if name == 'LDI': regs[ops[0]] = N('const', val=ops[1]); continue
        if name == 'LOAD': regs[ops[0]] = mem[ops[1]] if ops[1] in mem else None; continue
        if name == 'STORE': mem[ops[1]] = regs[ops[0]]; continue
        op = sem[name]; d, s = ops
        if op == 'MOV': regs[d] = regs[s]; continue
        if regs.get(d) is None: return None, None
        if op in ('SHR', 'ROL'): regs[d] = N(op, a=regs[d], k=s); continue
        if regs.get(s) is None: return None, None
        if op == 'OR': cons.append(regs[s])
        regs[d] = N(op, a=regs[d], b=regs[s])
    return mem, cons


def invert(words, cons):
    nodes, seen, stack = [], set(), list(cons)
    while stack:
        n = stack.pop()
        if n is None or n.id in seen: continue
        seen.add(n.id); nodes.append(n); stack += [n.a, n.b]
    for c in cons:
        if c.val is not None and c.val != 0: return None
        c.val = 0

    def setv(n, v):
        v &= M
        if n.val is None: n.val = v; return True
        return False if n.val == v else None

    for _ in range(500):
        ch = False
        for n in nodes:
            o, a, b = n.op, n.a, n.b
            if o in ('const', 'leaf'): continue
            ka = a.val is not None; kb = b is not None and b.val is not None
            if n.val is None:
                if ka and (b is None or kb): n.val = ev(n); ch = True
                continue
            t = n.val
            r = False
            if o == 'XOR' and b is not None and b.op == 'SHR' and b.a is a and not ka: r = setv(a, inv_xorshift_r(t, b.k))
            elif o == 'XOR' and a.op == 'SHR' and a.a is b and not kb: r = setv(b, inv_xorshift_r(t, a.k))
            elif o == 'ROL' and not ka: r = setv(a, ror(t, n.k))
            elif o in ('XOR', 'ADD', 'SUB', 'MUL') and kb and not ka:
                if o == 'MUL' and not b.val & 1: r = False
                else: r = setv(a, {'XOR': t ^ b.val, 'ADD': t - b.val, 'SUB': t + b.val,
                                   'MUL': t * pow(b.val, -1, 1 << 64) if b.val & 1 else 0}[o])
            elif o in ('XOR', 'ADD', 'SUB', 'MUL') and ka and not kb:
                if o == 'MUL' and not a.val & 1: r = False
                else: r = setv(b, {'XOR': t ^ a.val, 'ADD': t - a.val, 'SUB': a.val - t,
                                   'MUL': t * pow(a.val, -1, 1 << 64) if a.val & 1 else 0}[o])
            if r is None: return None
            ch = ch or r
        if not ch: break
    for n in nodes:
        if n.op in ('const', 'leaf') or n.val is None: continue
        if n.a.val is not None and (n.b is None or n.b.val is not None) and ev(n) != n.val: return None
    if any(w.val is None for w in words): return None
    return [w.val for w in words]


def run_concrete(trace, sem, regs_init, mem_init):
    regs = dict(regs_init); mem = dict(mem_init); acc_or = 0
    for p, name, ops in trace:
        if name == 'LDI': regs[ops[0]] = ops[1]
        elif name == 'LOAD': regs[ops[0]] = mem.get(ops[1], 0)
        elif name == 'STORE': mem[ops[1]] = regs.get(ops[0], 0)
        else:
            op = sem[name]; d, s = ops; x = regs.get(d, 0)
            if op == 'MOV': regs[d] = regs.get(s, 0)
            elif op == 'SHR': regs[d] = x >> s
            elif op == 'ROL': regs[d] = rol(x, s)
            else:
                y = regs.get(s, 0)
                regs[d] = {'XOR': x ^ y, 'OR': x | y, 'ADD': (x + y) & M, 'SUB': (x - y) & M, 'MUL': (x * y) & M}[op]
    return regs


def roles_heuristic(trace, cb, acc):
    fmt = {v[0]: v[1] for v in cb.values()}
    us = sorted({n for _, n, _ in trace if n.startswith('U')})
    roles = {}
    for p, n, ops in trace:
        if n.startswith('U') and fmt[n] == ('r', 'r') and ops[0] == acc: roles[n] = 'OR'
    for i in range(len(trace) - 2):
        a, b, c = trace[i], trace[i + 1], trace[i + 2]
        if all(x[1].startswith('U') for x in (a, b, c)) and fmt[a[1]] == ('r', 'r') and fmt[b[1]] == ('r', 'i6') \
           and fmt[c[1]] == ('r', 'r') and b[2][0] == a[2][0] and c[2] == (a[2][1], a[2][0]):
            roles.setdefault(a[1], 'MOV'); roles.setdefault(b[1], 'SHR'); roles.setdefault(c[1], 'XOR')
    for u in us:
        if fmt[u] == ('r', 'i6') and u not in roles: roles[u] = 'ROL'
    last, stats = {}, {}
    for p, n, ops in trace:
        if n == 'LDI': last[ops[0]] = ops[1]; continue
        if n.startswith('U') and fmt[n] == ('r', 'r') and n not in roles:
            s = stats.setdefault(n, [0, 0])
            if ops[1] in last: s[0] += 1; s[1] += last[ops[1]] & 1
        if n == 'LOAD' or n.startswith('U'): last.pop(ops[0], None)
    rest = [u for u in us if u not in roles]
    odd = [u for u in rest if stats.get(u, [0, 0])[0] >= 2 and stats[u][0] == stats[u][1]]
    if len(odd) == 1: roles[odd[0]] = 'MUL'
    return roles, [u for u in us if u not in roles]


def try_semantics(trace, sem, stored_order, regs_words, acc):
    """stored_order: slot addresses of key words 0..3. regs_words: reg -> word index at dense start."""
    N.c = 0
    leaves = [N('leaf') for _ in range(4)]
    regs = {r: N('const', val=0) for r in range(8)}
    regs.update({r: leaves[i] for r, i in regs_words.items()})
    mem = {a: leaves[i] for i, a in enumerate(stored_order)}
    # inline lift with initial memory
    cons = []
    for p, name, ops in trace:
        if name == 'LDI': regs[ops[0]] = N('const', val=ops[1]); continue
        if name == 'LOAD':
            if ops[1] not in mem: return None
            regs[ops[0]] = mem[ops[1]]; continue
        if name == 'STORE':
            if regs.get(ops[0]) is None: return None
            mem[ops[1]] = regs[ops[0]]; continue
        op = sem.get(name)
        if op is None: return None
        d, s = ops
        if op == 'MOV':
            if regs.get(s) is None: return None
            regs[d] = regs[s]; continue
        if regs.get(d) is None: return None
        if op in ('SHR', 'ROL'): regs[d] = N(op, a=regs[d], k=s); continue
        if regs.get(s) is None: return None
        if op == 'OR': cons.append(regs[s])
        regs[d] = N(op, a=regs[d], b=regs[s])
    if len(cons) != 4: return None
    ws = invert(leaves, cons)
    if ws is None: return None
    key = b''.join(w.to_bytes(8, 'little') for w in ws)
    # concrete verification
    rv = run_concrete(trace, sem, {r: ws[i] for r, i in regs_words.items()}, {a: ws[i] for i, a in enumerate(stored_order)})
    if rv.get(acc, 0) != 0: return None
    return key


def good_key(k):
    return k is not None and all(32 <= c < 127 for c in k)


def solve_semantics(trace, cb, acc, stored_order, regs_words, deadline):
    roles, rest = roles_heuristic(trace, cb, acc)
    cands = []
    if len(rest) == 2:
        for a1, a2 in (('ADD', 'SUB'), ('SUB', 'ADD')):
            sem = dict(roles); sem[rest[0]] = a1; sem[rest[1]] = a2
            cands.append(sem)
    for sem in cands:
        k = try_semantics(trace, sem, stored_order, regs_words, acc)
        if good_key(k): return k, sem
    # fallback: brute force role assignment
    fmt = {v[0]: v[1] for v in cb.values()}
    us = sorted({n for _, n, _ in trace if n.startswith('U')})
    rr = [u for u in us if fmt[u] == ('r', 'r')]; ri = [u for u in us if fmt[u] == ('r', 'i6')]
    orr = [u for u in rr if roles.get(u) == 'OR']
    rr_rest = [u for u in rr if u not in orr]
    for perm in itertools.permutations(['MOV', 'XOR', 'ADD', 'SUB', 'MUL'], len(rr_rest)):
        for p2 in itertools.permutations(['SHR', 'ROL'], len(ri)):
            if time.time() > deadline: return None, None
            sem = {u: 'OR' for u in orr}; sem.update(zip(rr_rest, perm)); sem.update(zip(ri, p2))
            k = try_semantics(trace, sem, stored_order, regs_words, acc)
            if good_key(k): return k, sem
    return None, None


# ------------------------------------------------------------------ top level
def solve_hex(hexs, budget=17.0, log=lambda *a: None):
    t0 = time.time(); deadline = t0 + budget
    b = bits_of(hexs)
    pr, w = find_print(b)
    wl = find_run(b, pr, w, b'WELCOME\n'); de = find_run(b, pr, w, b'DENIED\n', wl)
    halt = b[wl + 8 * w:de]
    base = {pr: ('PRINT', ('i8',)), halt: ('HALT', ())}
    pos0 = 17 * w
    for cb, start, acc, stored, defined in read_phase_candidates(b, pos0, base):
        # stored order & register->word map at dense start, from the read phase
        rp = []; p = pos0; regs_words = {}; order = []
        blk = -1
        while p < start:
            nm, ops, q = decode1(b, p, cb)
            if nm == 'LDI' and len(order) < 4 and ops[1] == 0 and p < start - 1:
                blk += 1; regs_words.pop(ops[0], None)
            if nm == 'IN': regs_words.pop(ops[0], None)
            if nm == 'STORE': order.append(ops[1]); regs_words[ops[0]] = blk
            p = q
        regs_words.pop(acc, None)
        br_ends = []
        for Lb in range(3, 7):
            e = wl - 19 - Lb
            if int(b[e + Lb:e + Lb + 3], 2) == acc and int(b[e + Lb + 3:wl], 2) == de:
                br_ends.append((e, b[e:e + Lb]))
        if not br_ends: continue
        done = beam(b, cb, start, defined, stored, br_ends, acc)
        log(f'candidate base ok; {len(done)} complete parses ({time.time() - t0:.1f}s)')
        for st in done[:6]:
            if time.time() > deadline: return None
            k, sem = solve_semantics(list(st.trace), st.cb, acc, order, regs_words, deadline)
            if k: log(f'solved in {time.time() - t0:.1f}s sem={sem}'); return k
    return None


if __name__ == '__main__':
    import glob
    paths = sys.argv[1:]
    ok = 0
    for path in paths:
        t = time.time()
        try:
            k = solve_hex(open(path).read())
        except Exception as e:
            k = None; print(path, 'EXC', repr(e))
        dt = time.time() - t
        ok += k is not None
        print(f'{path} {dt:5.1f}s {k}')
    print(f'{ok}/{len(paths)} solved')
