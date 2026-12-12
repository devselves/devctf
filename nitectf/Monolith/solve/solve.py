"""Monolith: recover the 128-bit worldgen seed from entry-3 cairn params (low 4 bits of a mod-p LCG)."""
import sys, os, subprocess, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cairns import P, A_MUL, C_ADD, SALT3, load, extract, lcg_outputs

FPLLL = os.path.expanduser('~/monolith/fplll/root/usr/bin/fplll')
LIB = os.path.expanduser('~/monolith/fplll/root/usr/lib/x86_64-linux-gnu')

def affine(n):                       # x_{i} = A_i * x0 + B_i  (x_i = state after i+1 steps)
    A, B, out = 1, 0, []
    for _ in range(n):
        A, B = (A_MUL * A) % P, (A_MUL * B + C_ADD) % P; out.append((A, B))
    return out

def recover(samples):
    idx = sorted(samples); aff = affine(max(idx) + 1)
    j0 = idx[0]; A0, B0 = aff[j0]; l0 = samples[j0]
    inv16 = pow(16, -1, P); A0i = pow(A0, -1, P); M = 1 << 123
    C, D = [], []
    for j in idx[1:]:
        Aj, Bj = aff[j]; c = Aj * A0i % P
        d = (c * (l0 - B0) + Bj - samples[j]) * inv16 % P
        C.append(c); D.append((c * M + d - M) % P)
    n = len(idx); K = M
    rows = [[1] + C + [0]]
    for k in range(n - 1):
        r = [0] * (n + 1); r[k + 1] = P; rows.append(r)
    rows.append([0] + D + [K])
    lat = '[' + '\n'.join('[' + ' '.join(map(str, r)) + ']' for r in rows) + ']'
    env = dict(os.environ, LD_LIBRARY_PATH=LIB)
    out = subprocess.run([FPLLL, '-a', 'bkz', '-b', '30'], input=lat, capture_output=True, text=True, env=env, check=True).stdout
    for line in re.findall(r'\[([-\d ]+)\]', out):
        v = list(map(int, line.split()))
        if abs(v[-1]) != K: continue
        s = 1 if v[-1] == K else -1
        y0 = s * v[0] + M
        x_j0 = 16 * y0 + l0
        x0 = (x_j0 - B0) * A0i % P
        outs = lcg_outputs_from_x0(x0, max(idx) + 1)
        if all(outs[j] & 15 == samples[j] for j in idx): return x0
    return None

def lcg_outputs_from_x0(x0, n):
    x, o = x0, []
    for _ in range(n):
        x = (A_MUL * x + C_ADD) % P; o.append(x)
    return o

if __name__ == '__main__':
    A, blk = load(sys.argv[1]); samples = extract(A, blk)
    print('samples', len(samples))
    x0 = recover(samples)
    if x0 is None: sys.exit('lattice: no candidate verified')
    for s in (x0, x0 + P):
        if s >= 1 << 128: continue
        hi, lo = s >> 64, (s & ((1 << 64) - 1)) ^ SALT3
        print('x0 = %032x  ->  seed hi=%016x lo=%016x  worldgen arg: %016x%016x' % (x0, hi, lo, hi, lo))
