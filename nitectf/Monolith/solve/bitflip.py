import sys, os, subprocess, zlib, struct, collections
WG = os.path.expanduser('~/monolith/handout/worldgen')
def gen(seed, path):
    subprocess.run([WG, '%032x' % seed, path], check=True, stdout=subprocess.DEVNULL)
    d = open(path, 'rb').read(); return zlib.decompress(d[4:])
def comps(raw):
    A = raw[:0x40000]; B = raw[0x40000:0x80000]
    n = struct.unpack_from('<I', raw, 0x80000)[0]
    by = collections.defaultdict(list)
    for i in range(n):
        k, v = struct.unpack_from('<IB', raw, 0x80004 + 5*i); by[v].append(k)
    out = {'A': A, 'B': B}
    for v in (0, 2, 11, 12, 13, 14, 15, 16, 17, 18): out['r%d' % v] = tuple(by.get(v, ()))
    return out
base = int(sys.argv[1], 16)
b0 = comps(gen(base, '/tmp/mono_b.wrld'))
names = list(b0)
print('bit  ' + ' '.join('%4s' % n for n in names))
for bit in range(128):
    c = comps(gen(base ^ (1 << bit), '/tmp/mono_f.wrld'))
    row = []
    for n in names:
        if n in ('A', 'B'):
            d = sum(x != y for x, y in zip(b0[n], c[n])); row.append('%4s' % (d if d < 10000 else '%dk' % (d // 1000)) if d else '   .')
        else:
            row.append('   X' if b0[n] != c[n] else '   .')
    print('%3d  ' % bit + ' '.join(row), flush=True)
