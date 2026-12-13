#!/usr/bin/env python3
"""addop.py cb.json CODE NAME fmt,fmt  -> add an opcode to a codebook (refuses prefix conflicts)"""
import json, sys
cb = json.load(open(sys.argv[1])); code, name = sys.argv[2], sys.argv[3]
fmt = [f for f in (sys.argv[4].split(',') if len(sys.argv) > 4 and sys.argv[4] else [])]
for k in cb:
    if k.startswith(code) or code.startswith(k): sys.exit(f'prefix conflict with {k} ({cb[k][0]})')
cb[code] = [name, fmt]; json.dump(cb, open(sys.argv[1], 'w'))
print('ok', len(cb), 'ops; kraft =', sum(2 ** -len(k) for k in cb))
