#!/usr/bin/env python3
# Recover the original sectionB (fix the rom) and the encflag/flag from brokenrom.nte,
# given the first 17 bytes of the ORIGINAL sectionB (from the vm's known rom prologue).
#
# Corruption (from reversing `corrupt`):
#   broken[i] = orig[i] ^ mask_i
#   i < 17 : mask_i = f(encflag[i])        (also fed into FNV-1a -> pcg seed)
#   i >=17 : mask_i = f(pcg64_byte_i)
#   f(b) = (1<<((2b)&6)) ^ (1<<((b>>2)&7)) ^ (1<<((b>>5)&7))   (8-bit)
#   seed = splitmix64(FNV1a(mask_0..16)) x4 -> pcg64 state/inc
import sys, hashlib

MASK64 = (1<<64)-1
def f(b):
    return ((1 << ((2*b) & 6)) ^ (1 << ((b >> 2) & 7)) ^ (1 << ((b >> 5) & 7)) ) & 0xff

# inverse table: value -> list of printable-ASCII preimages (then any preimage)
FINV = {}
for b in range(256):
    FINV.setdefault(f(b), []).append(b)

def fnv1a(mask_bytes):
    h = 0xcbf29ce484222325
    for m in mask_bytes:
        h = ((h ^ m) * 0x100000001b3) & MASK64
    return h

def splitmix64(state):
    state = (state + 0x9e3779b97f4a7c15) & MASK64
    z = state
    z = ((z ^ (z >> 30)) * 0xbf58476d1ce4e5b9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & MASK64
    z = z ^ (z >> 31)
    return state, z

PCG_MUL = 0x2360ed051fc65da44385df649fccf645
def ror64(x, r):
    r &= 63
    return ((x >> r) | (x << (64-r))) & MASK64

def pcg_stream(seed_h, count):
    # 4 splitmix outputs from state=seed_h
    st = seed_h
    outs = []
    for _ in range(4):
        st, z = splitmix64(st)
        outs.append(z)
    s1, s2, s3, s4 = outs
    # state low=s2, high=s1 ; inc low=s4|1, high=s3   (from asm mapping)
    state_lo, state_hi = s2, s1
    inc_lo, inc_hi = (s4 | 1) & MASK64, s3
    state = (state_hi << 64) | state_lo
    inc = (inc_hi << 64) | inc_lo
    res = []
    for _ in range(count):
        lo = state & MASK64
        hi = (state >> 64) & MASK64
        xorshifted = lo ^ hi
        rot = hi >> 58
        out64 = ror64(xorshifted, rot)
        byte = (out64 >> 32) & 0xff
        res.append(byte)
        state = (state * PCG_MUL + inc) & ((1<<128)-1)
    return res

def recover(broken_sectionB, orig17, stored_digest):
    B = bytearray(broken_sectionB)
    N1 = len(B)
    # direct masks from known orig[0:17]
    m = [B[i] ^ orig17[i] for i in range(17)]
    seed = fnv1a(m)
    pcg = pcg_stream(seed, N1 - 17)
    fixed = bytearray(N1)
    for i in range(17):
        fixed[i] = B[i] ^ m[i]            # == orig17[i]
    for j, i in enumerate(range(17, N1)):
        fixed[i] = B[i] ^ f(pcg[j])
    dig = hashlib.sha256(bytes(fixed)).hexdigest()
    ok = (dig == stored_digest)
    # invert f on the 17 direct masks -> encflag (printable preference)
    encflag = []
    for mi in m:
        pres = FINV.get(mi, [])
        printable = [p for p in pres if 32 <= p < 127]
        encflag.append(printable[0] if printable else (pres[0] if pres else -1))
    return ok, dig, bytes(fixed), m, seed, encflag

if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    N2 = (2*len(data) - 80)//6
    N1 = 2*N2
    stored_digest = data[4:36].hex()
    sectionB = data[40+N2 : 40+N2+N1]
    print("N1",N1,"N2",N2,"stored_digest",stored_digest)
    # orig17 supplied as hex on argv[2], or test with a guess
    if len(sys.argv) > 2:
        orig17 = bytes.fromhex(sys.argv[2])
        ok, dig, fixed, m, seed, encflag = recover(sectionB, orig17, stored_digest)
        print("masks", [hex(x) for x in m])
        print("seed", hex(seed))
        print("DIGEST MATCH:", ok, dig)
        print("encflag bytes:", bytes(e if e>=0 else 63 for e in encflag))
        try: print("encflag ascii:", bytes(encflag).decode())
        except: pass
        if ok:
            open("fixed_sectionB.bin","wb").write(fixed)
            print("wrote fixed_sectionB.bin")
    else:
        print("sectionB[:17]", sectionB[:17].hex())
        print("f() distinct values:", len(set(f(b) for b in range(256))))
