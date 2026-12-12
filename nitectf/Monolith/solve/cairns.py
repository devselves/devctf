"""Extract entry-3 (type 0x12) cairn params from a .wrld and, optionally, check them against a known seed."""
import sys, zlib, struct, collections
P = (1 << 128) - 159
A_MUL = (0x2d358dccaa6c78a5 << 64) | 0x9b6e5d1f3a7c4b21
C_ADD = (0x14057b7ef767814f << 64) | 0x5851f42d4c957f2d
SALT3 = 0x9b4c2e17a083d5f1
DROW = [-1, 0, 1, 0]; DCOL = [0, 1, 0, -1]          # rodata 0x4057f0 / 0x405800

def lowbias32(x):
    x &= 0xffffffff
    x ^= x >> 16; x = (x * 0x7feb352d) & 0xffffffff
    x ^= x >> 15; x = (x * 0x846ca68b) & 0xffffffff
    x ^= x >> 16; return x

def e3_candidates(attempts=81):
    out = []
    for i in range(attempts):
        ctr = (0x72a4d63b - i * 0x61c88647) & 0xffffffff
        h = lowbias32(ctr)
        col = (i % 9) * 56 + (h & 0x1f) + 12
        row = (i // 9) * 56 + ((h >> 8) & 0x1f) + 12
        out.append((row, col))
    return out

def load(path):
    d = open(path, 'rb').read(); raw = zlib.decompress(d[4:])
    A = raw[:0x40000]
    n = struct.unpack_from('<I', raw, 0x80000)[0]
    blk = {}
    for i in range(n):
        k, v = struct.unpack_from('<IB', raw, 0x80004 + 5 * i); blk[k] = v
    return A, blk

def key(row, col, y): return (row * 512 + col) * 96 + y

def extract(A, blk):
    samples = {}
    for i, (row, col) in enumerate(e3_candidates()):
        h = max(A[row * 512 + col], 42)
        caps = [y for y in range(96) if blk.get(key(row, col, y)) == 16]
        if not caps: continue
        q = caps[0] - h - 5
        dirs = [d for d in range(4) if blk.get(key(row + DROW[d], col + DCOL[d], h + 2)) == 0]
        if not (0 <= q <= 3) or len(dirs) != 1:
            print(f'  attempt {i:2d} at r{row} c{col}: odd cairn caps={caps} h={h} q={q} dirs={dirs}', file=sys.stderr); continue
        samples[i] = (q << 2) | dirs[0]
    return samples

def lcg_outputs(seed_hi, seed_lo, n=81):
    x = (((seed_hi << 64) | (seed_lo ^ SALT3)) % P) or 1
    outs = []
    for _ in range(n):
        x = (A_MUL * x + C_ADD) % P; outs.append(x)
    return outs

if __name__ == '__main__':
    A, blk = load(sys.argv[1]); s = extract(A, blk)
    print('samples', len(s), 'attempts', sorted(s))
    print('params', ''.join('%x' % s[i] for i in sorted(s)))
    if len(sys.argv) > 2:
        seed = int(sys.argv[2], 16); hi, lo = seed >> 64, seed & ((1 << 64) - 1)
        outs = lcg_outputs(hi, lo)
        ok = sum((outs[i] & 15) == v for i, v in s.items())
        print(f'model check vs seed: {ok}/{len(s)} match')
