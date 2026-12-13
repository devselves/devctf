#!/usr/bin/env python3
"""bench.py lo hi : fetch PRACTICE seeds lo..hi-1, solve each, verify with CHECK on the same connection."""
import sys, time
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from collect import Conn
import n26

lo, hi = int(sys.argv[1]), int(sys.argv[2])
c = Conn(); c.until(b'Type HELP.')
ok = fail = 0; worst = 0.0; fails = []
for seed in range(lo, hi):
    c.send(f'PRACTICE {seed}')
    while True:
        ln = c.line()
        if ln.startswith('FW '): hx = ln[3:].strip(); break
    t = time.time()
    try: key = n26.solve_hex(hx)
    except Exception as e: key = None
    dt = time.time() - t; worst = max(worst, dt)
    if key is None:
        fail += 1; fails.append((seed, 'unsolved')); continue
    c.send(f'CHECK {seed} {key.decode()}')
    while True:
        r = c.line().strip()
        if r: break
    if r == 'OK': ok += 1
    else: fail += 1; fails.append((seed, r, key))
print(f'seeds {lo}..{hi - 1}: OK {ok}  FAIL {fail}  worst solve {worst:.2f}s')
print('fails:', fails[:20])
