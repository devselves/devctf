import sys, zlib, struct, collections, json
def load(p):
    d = open(p, 'rb').read(); raw = zlib.decompress(d[4:])
    A = raw[:0x40000]; B = raw[0x40000:0x80000]
    n = struct.unpack_from('<I', raw, 0x80000)[0]
    recs = [struct.unpack_from('<IB', raw, 0x80004 + 5*i) for i in range(n)]
    return raw, A, B, recs
def stats(p):
    raw, A, B, recs = load(p)
    cnt = collections.Counter(v for k, v in recs)
    cells = collections.defaultdict(set)
    for k, v in recs: cells[v].add(k // 96)
    return dict(n=len(recs), A=(min(A), max(A)), Bvals=sorted(collections.Counter(B).items()),
                recs={v: (cnt[v], len(cells[v])) for v in sorted(cnt)})
if __name__ == '__main__':
    for p in sys.argv[1:]:
        s = stats(p); print(p.split('/')[-1], 'n', s['n'], 'A', s['A'], 'recs', s['recs']); print('   B', s['Bvals'])
