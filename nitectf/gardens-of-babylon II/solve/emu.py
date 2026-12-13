#!/usr/bin/env python3
"""N26-Z lifter + inverter.

Given firmware bits and a full codebook (all opcodes named; U-ops given roles), lift the check to an
SSA graph over the four key words, then peel it backwards from the constraints (every value OR'd
into the accumulator must be 0) to recover the key words, then the 32 key bytes.
"""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])

M = (1 << 64) - 1
W = {'r': 3, 'i8': 8, 'i64': 64, 't16': 16, 'i6': 6}


def rol(x, k): k &= 63; return ((x << k) | (x >> (64 - k))) & M if k else x
def ror(x, k): return rol(x, 64 - (k & 63))


def decode_all(b, cb, start=0, stop=None):
    out, pos = [], start
    stop = len(b) if stop is None else stop
    while pos < stop:
        for code, (name, fmt) in cb.items():
            if b.startswith(code, pos):
                q = pos + len(code); ops = []
                for f in fmt:
                    ops.append(int(b[q:q + W[f]], 2)); q += W[f]
                out.append((pos, name, tuple(ops))); pos = q
                break
        else:
            raise ValueError(f'undecodable at {pos}')
        if out[-1][1] == 'BR': break
    return out


# ---------------------------------------------------------------- roles
def assign_roles(insns, cb):
    """name -> role for U-ops; returns (roles, ambiguous_pair)."""
    fmt = {v[0]: tuple(v[1]) for v in cb.values()}
    us = sorted({n for _, n, _ in insns if n.startswith('U')})
    br = next(ops for _, n, ops in insns if n == 'BR'); acc = br[0]
    roles = {}
    # OR: writes the accumulator
    for p, n, ops in insns:
        if n.startswith('U') and fmt[n] == ('r', 'r') and ops[0] == acc: roles[n] = 'OR'
    # templates  X t,x ; Y t,k ; Z x,t
    for i in range(len(insns) - 2):
        a, b_, c = insns[i], insns[i + 1], insns[i + 2]
        if all(x[1].startswith('U') for x in (a, b_, c)) and fmt[a[1]] == ('r', 'r') and fmt[b_[1]] == ('r', 'i6') \
           and fmt[c[1]] == ('r', 'r') and b_[2][0] == a[2][0] and c[2] == (a[2][1], a[2][0]):
            roles.setdefault(a[1], 'MOV'); roles.setdefault(b_[1], 'SHIFT'); roles.setdefault(c[1], 'XOR')
    imm6 = [u for u in us if fmt[u] == ('r', 'i6') and u not in roles]
    for u in imm6: roles[u] = 'ROT'
    # constant consumers: MUL = always-odd constants
    last_ldi, stats = {}, {}
    for p, n, ops in insns:
        if n == 'LDI': last_ldi[ops[0]] = ops[1]; continue
        if n.startswith('U') and fmt[n] == ('r', 'r') and n not in roles:
            s = stats.setdefault(n, [0, 0])
            if ops[1] in last_ldi:
                s[0] += 1; s[1] += last_ldi[ops[1]] & 1
        if n in ('LOAD',) or (n.startswith('U')): last_ldi.pop(ops[0], None)
    rest = [u for u in us if u not in roles]
    odd = [u for u in rest if stats.get(u, [0, 0])[0] >= 2 and stats[u][0] == stats[u][1]]
    if len(odd) == 1: roles[odd[0]] = 'MUL'
    rest = [u for u in us if u not in roles]
    return roles, rest, acc


# ---------------------------------------------------------------- SSA
class Node:
    __slots__ = ('op', 'a', 'b', 'k', 'val', 'id', 'users')
    _n = 0

    def __init__(self, op, a=None, b=None, k=None, val=None):
        self.op, self.a, self.b, self.k, self.val = op, a, b, k, val
        Node._n += 1; self.id = Node._n; self.users = []


def evaluate(n, sem):
    a = n.a.val if n.a else None; b = n.b.val if n.b else None
    o = n.op
    if o == 'XOR': return a ^ b
    if o == 'OR': return a | b
    if o == 'ADD': return (a + b) & M
    if o == 'SUB': return (a - b) & M
    if o == 'MUL': return (a * b) & M
    if o == 'SHL': return (a << n.k) & M
    if o == 'SHR': return a >> n.k
    if o == 'ROL': return rol(a, n.k)
    if o == 'ROR': return ror(a, n.k)
    raise ValueError(o)


def lift(insns, roles, sem, pack):
    """sem: role->concrete op (e.g. SHIFT->SHL, ROT->ROL, A1->ADD ...). Returns (word leaves, constraints)."""
    regs = [Node('const', val=0) for _ in range(8)]
    mem, words, blk_bytes = {}, [], []
    cur_bytes = []
    constraints = []
    for p, n, ops in insns:
        if n in ('PRINT', 'HALT'): continue
        if n == 'LDI':
            regs[ops[0]] = Node('const', val=ops[1]); continue
        if n == 'IN':
            nd = Node('byte', k=len(blk_bytes) * 8 + len(cur_bytes)); cur_bytes.append(nd); regs[ops[0]] = nd; continue
        if n == 'OP2':
            regs[ops[0]] = Node('pack', k=len(cur_bytes)); continue
        if n == 'STORE':
            v = regs[ops[0]]
            if v.op == 'pack' and len(cur_bytes) == 8:          # end of a read block: new key word
                w = Node('leaf', k=len(words)); words.append(w); blk_bytes.append(cur_bytes); cur_bytes = []
                regs[ops[0]] = w; v = w
            mem[ops[1]] = v; continue
        if n == 'LOAD':
            regs[ops[0]] = mem[ops[1]]; continue
        if n == 'BR': break
        role = roles[n]
        d, s = ops
        if role == 'MOV':
            regs[d] = regs[s]; continue
        if role in ('SHIFT', 'ROT'):
            nd = Node(sem[role], a=regs[d], k=s)
        else:
            op = sem.get(role, role)
            nd = Node(op, a=regs[d], b=regs[s])
        if role == 'OR' and regs[d].op == 'const' and regs[d].val == 0:
            constraints.append(regs[s])                        # acc |= x  ->  x must be 0
        elif role == 'OR':
            constraints.append(regs[s])
        regs[d] = nd
    return words, constraints


def known(n):
    return n.val is not None


def forward(n):
    """compute n.val if all inputs known (recursively)."""
    if known(n): return True
    if n.op in ('leaf', 'byte', 'pack'): return False
    ok = all(forward(c) for c in (n.a, n.b) if c is not None)
    if ok: n.val = evaluate(n, None)
    return ok


def inv_xorshift(y, k, left):
    x = y
    for _ in range(64 // k + 1):
        x = y ^ (((x << k) & M) if left else (x >> k))
    return x


def solve_node(n, target):
    """make node n evaluate to target, assigning unknown leaves. Returns False if stuck."""
    if known(n): return n.val == target
    if n.op == 'leaf': n.val = target; return True
    a, b = n.a, n.b
    if b is not None: forward(b)
    if a is not None: forward(a)
    o = n.op
    # xorshift: XOR(x, SHx(x,k))
    if o == 'XOR' and b is not None and b.op in ('SHL', 'SHR') and b.a is a and not known(a):
        return solve_node(a, inv_xorshift(target, b.k, b.op == 'SHL'))
    if o == 'XOR' and a is not None and a.op in ('SHL', 'SHR') and a.a is b and not known(b):
        return solve_node(b, inv_xorshift(target, a.k, a.op == 'SHL'))
    if o in ('ROL', 'ROR'):
        return solve_node(a, ror(target, n.k) if o == 'ROL' else rol(target, n.k))
    if o in ('XOR', 'ADD', 'SUB', 'MUL'):
        if known(b) and not known(a):
            if o == 'XOR': t = target ^ b.val
            elif o == 'ADD': t = (target - b.val) & M
            elif o == 'SUB': t = (target + b.val) & M
            else:
                if not b.val & 1: return False
                t = (target * pow(b.val, -1, 1 << 64)) & M
            return solve_node(a, t)
        if known(a) and not known(b):
            if o == 'XOR': t = target ^ a.val
            elif o == 'ADD': t = (target - a.val) & M
            elif o == 'SUB': t = (a.val - target) & M
            else:
                if not a.val & 1: return False
                t = (target * pow(a.val, -1, 1 << 64)) & M
            return solve_node(b, t)
        return False
    return False


def invert(words, constraints, max_rounds=400):
    """whole-graph fixpoint: forward evaluation + backward inversion of invertible nodes."""
    nodes, seen = [], set()
    stack = list(constraints)
    while stack:
        n = stack.pop()
        if n is None or n.id in seen: continue
        seen.add(n.id); nodes.append(n); stack += [n.a, n.b]
    for c in constraints:
        if c.val is not None and c.val != 0: return None
        c.val = 0

    def setv(n, v):
        if n.val is None: n.val = v & M; return True
        return False if n.val == v & M else None      # None -> conflict

    for _ in range(max_rounds):
        changed = False
        for n in nodes:
            o, a, b = n.op, n.a, n.b
            if o in ('const', 'leaf', 'byte', 'pack'): continue
            ka = a is not None and a.val is not None; kb = b is not None and b.val is not None
            # forward
            if n.val is None and ka and (b is None or kb):
                n.val = evaluate(n, None); changed = True; continue
            if n.val is None: continue
            t = n.val
            if o == 'XOR' and b is not None and b.op in ('SHL', 'SHR') and b.a is a and not ka:
                r = setv(a, inv_xorshift(t, b.k, b.op == 'SHL'))
            elif o == 'XOR' and a is not None and a.op in ('SHL', 'SHR') and a.a is b and not kb:
                r = setv(b, inv_xorshift(t, a.k, a.op == 'SHL'))
            elif o == 'ROL' and not ka: r = setv(a, ror(t, n.k))
            elif o == 'ROR' and not ka: r = setv(a, rol(t, n.k))
            elif o in ('XOR', 'ADD', 'SUB', 'MUL') and kb and not ka:
                if o == 'XOR': r = setv(a, t ^ b.val)
                elif o == 'ADD': r = setv(a, t - b.val)
                elif o == 'SUB': r = setv(a, t + b.val)
                else: r = setv(a, t * pow(b.val, -1, 1 << 64)) if b.val & 1 else False
            elif o in ('XOR', 'ADD', 'SUB', 'MUL') and ka and not kb:
                if o == 'XOR': r = setv(b, t ^ a.val)
                elif o == 'ADD': r = setv(b, t - a.val)
                elif o == 'SUB': r = setv(b, a.val - t)
                else: r = setv(b, t * pow(a.val, -1, 1 << 64)) if a.val & 1 else False
            else:
                r = False
            if r is None: return None
            if r: changed = True
        if not changed: break
    # consistency: every computable node must agree
    for n in nodes:
        if n.op in ('const', 'leaf', 'byte', 'pack') or n.val is None: continue
        if n.a is not None and n.a.val is not None and (n.b is None or n.b.val is not None):
            if evaluate(n, None) != n.val: return None
    if not all(w.val is not None for w in words): return None
    return [w.val for w in words]


def key_from_words(ws, pack):
    out = b''
    for w in ws:
        out += w.to_bytes(8, 'big') if pack == 'BE' else w.to_bytes(8, 'little')
    return out


def verify(insns, roles, sem, pack, key):
    """concrete forward run of the whole program on key; True if BR not taken."""
    regs = [0] * 8; mem = {}; it = iter(key)
    for p, n, ops in insns:
        if n in ('PRINT', 'HALT'): continue
        if n == 'LDI': regs[ops[0]] = ops[1]
        elif n == 'IN': regs[ops[0]] = next(it)
        elif n == 'OP2':
            d, s = ops
            regs[d] = ((regs[d] << 8) | regs[s]) & M if pack == 'BE' else (regs[d] >> 8) | (regs[s] << 56)
        elif n == 'STORE': mem[ops[1]] = regs[ops[0]]
        elif n == 'LOAD': regs[ops[0]] = mem.get(ops[1], 0)
        elif n == 'BR': return regs[ops[0]] == 0
        else:
            role = roles[n]; d, s = ops; op = sem.get(role, role)
            if role == 'MOV': regs[d] = regs[s]
            elif role in ('SHIFT', 'ROT'):
                x = regs[d]
                regs[d] = {'SHL': (x << s) & M, 'SHR': x >> s, 'ROL': rol(x, s), 'ROR': ror(x, s)}[op]
            else:
                a, b = regs[d], regs[s]
                regs[d] = {'XOR': a ^ b, 'OR': a | b, 'ADD': (a + b) & M, 'SUB': (a - b) & M, 'MUL': (a * b) & M}[op]
    return False


def solve_all(insns, roles, rest):
    """enumerate global/semantic ambiguities; yield (sem, pack, key) that verify."""
    import itertools
    sols = []
    pairs = list(itertools.permutations(['ADD', 'SUB'], len(rest))) if len(rest) <= 2 else []
    for sh in ('SHL', 'SHR'):
        for rt in ('ROL', 'ROR'):
            for pack in ('BE', 'LE'):
                for asg in pairs or [()]:
                    sem = {'SHIFT': sh, 'ROT': rt, 'XOR': 'XOR', 'OR': 'OR', 'MUL': 'MUL'}
                    r2 = dict(roles)
                    for u, op in zip(rest, asg): r2[u] = op; sem[op] = op
                    words, cons = lift(insns, r2, sem, pack)
                    ws = invert(words, cons)
                    if ws is None: continue
                    key = key_from_words(ws, pack)
                    if verify(insns, r2, sem, pack, key):
                        sols.append(((sh, rt, pack, tuple(zip(rest, asg))), key))
    return sols


if __name__ == '__main__':
    import json
    from findfmt import bits_of
    b = bits_of(open(sys.argv[1]).read())
    cb = {k: (v[0], tuple(v[1])) for k, v in json.load(open(sys.argv[2])).items()}
    insns = decode_all(b, cb)
    roles, rest, acc = assign_roles(insns, cb)
    print('roles', roles, 'unassigned', rest, 'acc', acc)
    for sem, key in solve_all(insns, roles, rest):
        pr = all(32 <= c < 127 for c in key)
        print(('PRINTABLE ' if pr else 'binary    '), sem, key)
