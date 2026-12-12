#!/usr/bin/env python3
# Recover the BrokenRom flag with the VM-free closed-form cipher (cipher_closedform.py).
# Cipher: out[i]=out[i-1]^S_R[flag[i]], IV=0; S_R is a 64-entry time-keyed sbox over
# alphabet [A-Za-z0-9_{]; '}' and other bytes map to a default byte. masks m[i]=f(encflag[i]).
# Given the author's time seed T, invert the chain against the masks under the nite{...}
# wrapper and confirm with sha256.  (With no T, the closed-form lets you brute all 2^32.)
#
# Usage:  python3 -I 03_recover_flag.py <T> ../BrokenRom/flag.sha256
import sys, hashlib, importlib.util, os
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("cf", os.path.join(HERE, "cipher_closedform.py"))
cf = importlib.util.module_from_spec(spec); spec.loader.exec_module(cf)

T = int(sys.argv[1]); WANT = open(sys.argv[2]).read().split()[0]
# masks m[i] = f(encflag[i]) = broken_sectionB[i] ^ fixed_sectionB[i], i<17 (see step 01)
M = [0x02,0x10,0x64,0x70,0x80,0x8c,0x31,0x0d,0x51,0x54,0x31,0x0d,0xc2,0x62,0x61,0x01,0x70]
def f(b): return ((1 << ((2*b) & 6)) ^ (1 << ((b >> 2) & 7)) ^ (1 << ((b >> 5) & 7))) & 0xff

S, dflt = cf.sbox(cf.seed_from_time(T))
def Sv(c): return S.get(c, dflt)

printable = list(range(0x20, 0x7f))
FOUND = []
def dfs(i, prev, pfx):
    if i == 17:
        if hashlib.sha256(bytes(pfx)).hexdigest() == WANT: FOUND.append(bytes(pfx))
        return
    fixed = b"nite{"[i] if i < 5 else (ord("}") if i == 16 else None)
    for c in ([fixed] if fixed is not None else printable):
        out = prev ^ Sv(c)
        if f(out) == M[i]:
            dfs(i+1, out, pfx+[c])
            if FOUND: return
dfs(0, 0, [])
print("FLAG:", FOUND[0].decode() if FOUND else "NOT FOUND")
