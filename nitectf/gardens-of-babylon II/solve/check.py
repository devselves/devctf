#!/usr/bin/env python3
"""check.py seed key [seed key ...] -> server CHECK results"""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from collect import Conn
c = Conn(); c.until(b'Type HELP.')
args = sys.argv[1:]
for seed, key in zip(args[::2], args[1::2]):
    c.send(f'CHECK {seed} {key}')
    while True:
        ln = c.line().strip()
        if ln: print(seed, key, '->', ln); break
