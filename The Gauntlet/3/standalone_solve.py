#!/usr/bin/env python3
"""
Self-contained solver for the Clouds/Nimbus challenge (xebec.cylabacademy.net:38831).
Furman's differential attack. Run on a machine that can reach the server:

    python3 standalone_solve.py

No third-party packages required (pure stdlib). Prints the recovered key and flag.
"""
import socket, re, time, random

HOST, PORT = 'xebec.cylabacademy.net', 42948
MASK  = (1 << 64) - 1
DELTA = (1 << 63) - 2          # 0x7FFFFFFFFFFFFFFE : palindrome, even
M     = (1 << 62) - 1          # DELTA = 2*M, M odd, M^2 == 1 (mod 2^63)
MOD63 = 1 << 63

# ---------- cipher primitives ----------
def g(i):                       # 64-bit reversal (the challenge's g)
    return int(format(i & MASK, '064b')[::-1], 2)
def R_enc(x, k):
    return (g((x ^ k) & MASK) * (k | 1)) & MASK
def enc(x, keys):
    for k in keys: x = R_enc(x, k)
    return x
def peel(C, k):                 # invert one round given its key
    return g((C * pow(k | 1, -1, 1 << 64)) & MASK) ^ k
def dec_block(c, keys):
    for k in reversed(keys): c = peel(c, k)
    return c

# ---------- attack ----------
from collections import Counter
def vote(pairs):
    v = Counter()
    for C1, C2 in pairs:
        if (C1 & 1) == 0 and (C2 & 1) == 0 and ((C1 ^ C2) & 3) == 2:
            s = (C1 + C2) & MASK
            v[(M * (s >> 1)) % MOD63] += 1
    return v
def kcands(pairs, topn=2):
    out = []
    for Kmod, cnt in vote(pairs).most_common(topn):
        for hib in (0, MOD63):
            for lob in (0, 1):
                out.append(((Kmod | hib) ^ lob, cnt))
    return out
def crack(pairs, nrounds, known, acc):
    if nrounds == 0:
        keys = list(reversed(acc))
        return keys if all(enc(p, keys) == c for p, c in known) else None
    for k, cnt in kcands(pairs):
        if cnt < max(3, 2 ** (5 - nrounds)):
            continue
        peeled = [(peel(a, k), peel(b, k)) for a, b in pairs]
        r = crack(peeled, nrounds - 1, known, acc + [k])
        if r is not None:
            return r
    return None

# ---------- server I/O ----------
def ru(s, tok):
    b = b''
    while tok not in b:
        d = s.recv(65536)
        if not d: raise EOFError("eof tail=" + repr(b[-150:]))
        b += d
    return b
def store(s, hx):
    s.sendall(b'1\n'); ru(s, b':'); s.sendall(hx.encode() + b'\n'); ru(s, b'Selection?')
def retr(s, i):
    s.sendall(b'2\n'); ru(s, b'?'); s.sendall(str(i).encode() + b'\n')
    t = ru(s, b'Selection?').decode('latin1')
    m = re.findall(r'[0-9a-fA-F]{16,}', t)
    return m[0] if m else ''
def blocks(h):
    return [int(h[i:i+16], 16) for i in range(0, len(h) - len(h) % 16, 16)]

def gather(npairs=500, chunk_pairs=30):
    s = socket.create_connection((HOST, PORT), timeout=20); s.settimeout(20)
    ru(s, b'Selection?')
    flag_ct = retr(s, 0)                       # notes[0] = encrypted flag
    pairs = []; idx = 1; rng = random.Random(time.time())
    while len(pairs) < npairs:
        plains = []
        for _ in range(chunk_pairs):
            p = rng.getrandbits(64); plains += [p, p ^ DELTA]
        store(s, ''.join(f'{x:016x}' for x in plains))
        cb = blocks(retr(s, idx)); idx += 1
        if len(cb) > len(plains): cb = cb[:len(plains)]   # strip padding block
        for i in range(0, len(cb) - 1, 2):
            pairs.append((cb[i], cb[i + 1]))
        print(f"  gathered {len(pairs)} pairs", flush=True)
    known = []
    for _ in range(4):
        p = rng.getrandbits(64); store(s, f'{p:016x}')
        known.append((p, blocks(retr(s, idx))[0])); idx += 1
    s.close()
    return pairs, known, flag_ct

def main():
    for attempt in range(8):
        print(f"[attempt {attempt}] gathering...", flush=True)
        try:
            pairs, known, flag_ct = gather(500)
        except Exception as e:
            print("  connection problem:", repr(e), "- retrying in 20s", flush=True)
            time.sleep(20); continue
        print(f"  flag_ct = {flag_ct}; cracking...", flush=True)
        keys = crack(pairs, 5, known, [])
        if not keys:
            print("  statistical miss, fresh pairs...", flush=True); continue
        print("KEY =", [hex(k) for k in keys])
        fcb = blocks(flag_ct)
        once = b''.join(dec_block(c, keys).to_bytes(8, 'big') for c in fcb)
        print("FLAG (decrypt x1):", once)
        # in case the flag was double-encrypted
        twice = b''.join(dec_block(int.from_bytes(once[i:i+8], 'big'), keys).to_bytes(8, 'big')
                         for i in range(0, len(once), 8))
        print("FLAG (decrypt x2):", twice)
        return
    print("exhausted attempts (server unreachable or rate-limited)")

if __name__ == "__main__":
    main()
