#!/usr/bin/env python3
"""Find self-verifying anchors in the dense region:
   LDI  code|rY|imm64  followed by  op(3..6)|rX|rY   (constant consumed immediately)
   LOAD code|r|addr8 with addr in the stored-slot set
usage: anchors.py fw cb.json start end"""
import json, sys
from collections import Counter
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of

b = bits_of(open(sys.argv[1]).read()); cb = json.load(open(sys.argv[2])); s, e = int(sys.argv[3]), int(sys.argv[4])
name = {v[0]: k for k, v in cb.items()}
ldi, load, store = name['LDI'], name.get('LOAD'), name['STORE']
stored = set()
# stored slots from the read phase + any STOREs we can see
anchors = []
for p in range(s, e):
    if b.startswith(ldi, p):
        ry = b[p + len(ldi): p + len(ldi) + 3]; q = p + len(ldi) + 67
        for L in range(3, 7):
            if b[q + L + 3: q + L + 6] == ry:
                anchors.append((p, 'LDI', f'r{int(ry, 2)}', q, b[q:q + L], b[q + L:q + L + 3]))
    if load and b.startswith(load, p):
        anchors.append((p, 'LOAD', f'r{int(b[p+len(load):p+len(load)+3],2)}', int(b[p + len(load) + 3: p + len(load) + 11], 2)))
for a in anchors: print(a)
c = Counter(a[4] for a in anchors if a[1] == 'LDI')
print('consumer codes after LDI:', c.most_common(12))
