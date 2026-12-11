#!/usr/bin/env python3
"""
ANT Farm (niteCTF 2026) — full offline solver.

Reads session.json (captured by session.py from one live tap: P, Q, the three
leaked high-bit Dual_EC outputs, G/B/ct for the key exchange, and one ECDSA
signature) and recovers both flag halves:

  f1  : pairing Diffie-Hellman key -> AES-CTR decrypt
  f2  : biased-nonce ECDSA private key from a single signature

Deps:  pip install fastecdsa pycryptodome
Run :  python3 solve.py            # uses session.json next to this file
"""
import json, hashlib, os, sys
from fastecdsa.curve import P256
from fastecdsa.point import Point
from Crypto.Cipher import AES

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- curve params ----------------------------------------------------------
p, a, b, n, G = P256.p, P256.a, P256.b, P256.q, P256.G          # NIST P-256
FP  = 0xa3d516db5363b3fbdb6144df52a6a6e7b620f8f2c435bb782f4ca2b027474d8b
ORD = 0x28f545b6d4d8ecfef6d85137d4a9a9b9ed883e3cb10d6ede0bd328ac09d1d363
LD, KW, CW = 100, 20, 236          # ld / (120-ld) / (256-KW)  from server.py


def h2i(s): return int(s, 16)


# ---- baby-step giant-step for the (small) Dual_EC backdoor -----------------
def bsgs(base, target, bound=1 << 26):
    """smallest e>0 with e*base == target, assuming e < bound."""
    m = 1 << ((bound.bit_length() + 1) // 2)
    tbl, cur = {}, None
    for j in range(m):
        key = 'O' if cur is None else cur.x
        tbl.setdefault(key, j)
        cur = base if cur is None else cur + base
    mB, g = m * base, target
    for i in range(m + 1):
        key = 'O' if g is None else g.x
        if key in tbl:
            jj = tbl[key]
            for c in (i * m + jj, i * m - jj):
                if c % n and (c % n) * base == target:
                    return c % n
        g = g - mB
    raise ValueError("backdoor e not found below bound")


# ---- Dual_EC chain recovery ------------------------------------------------
def xsqrt(x):                       # p % 4 == 3
    rhs = (x * x * x + a * x + b) % p
    y = pow(rhs, (p + 1) // 4, p)
    return y if (y * y - rhs) % p == 0 else None


def recover_chain(Q, e, leaks):
    """From leaked[0] (o1 >> 16) brute the low 16 bits, verify forward against
    leaked[1],[2], then march to o4,o5 and the first signature output oc1.
    step relation with backdoor P=e*Q:  s_{k+1}=x(e*R_k), R_{k+1}=s_{k+1}*Q."""
    hi0 = leaks[0]
    for low in range(1 << 16):
        x = (hi0 << 16) | low
        if x >= p:
            continue
        y = xsqrt(x)
        if y is None:
            continue
        for yy in (y, p - y):
            R1 = Point(x, yy, curve=P256)
            R2 = ((e * R1).x) * Q
            if (R2.x >> 16) != leaks[1]:
                continue
            R3 = ((e * R2).x) * Q
            if (R3.x >> 16) != leaks[2]:
                continue
            # locked on. march forward.
            R4 = ((e * R3).x) * Q
            R5 = ((e * R4).x) * Q
            R6 = ((e * R5).x) * Q
            return dict(o4=R4.x, o5=R5.x, oc1=R6.x)
    raise ValueError("chain not recovered")


# ---- GF(FP^2) = GF(FP)[i]/(i^2+1)  (supersingular curve, for the Tate pairing)
# NOTE: FP is the pairing-curve prime, distinct from the P-256 prime `p` above.
def fmul(A, B):
    a0, a1 = A; b0, b1 = B
    return ((a0 * b0 - a1 * b1) % FP, (a0 * b1 + a1 * b0) % FP)
def finv(A):
    a0, a1 = A; ni = pow((a0 * a0 + a1 * a1) % FP, -1, FP)
    return ((a0 * ni) % FP, (-a1 * ni) % FP)
def fdiv(A, B): return fmul(A, finv(B))
def fsub(A, B): return ((A[0] - B[0]) % FP, (A[1] - B[1]) % FP)
def fadd(A, B): return ((A[0] + B[0]) % FP, (A[1] + B[1]) % FP)
def fpow(A, e):
    r = (1, 0)
    while e:
        if e & 1: r = fmul(r, A)
        A = fmul(A, A); e >>= 1
    return r
ONE, ZERO = (1, 0), (0, 0)
def F(x): return (x % FP, 0)


def pairing_decrypt(a_param, Gx, Gy, Bx, By, keph, ct):
    """shared = reduced-Tate(B, warp(G))^keph  (bilinearity removes Bob's dB).
    warp(G) = (-Gx, i*Gy) is the distortion map. reduced-Tate exponent is
    (p^2-1)/ORD so the value lands in GF(p^2); matches sage tate_pairing(.,ORD,2)."""
    A2 = F(a_param)

    def padd(P, Qp):
        if P is None: return Qp
        if Qp is None: return P
        X1, Y1 = P; X2, Y2 = Qp
        if X1 == X2 and fadd(Y1, Y2) == ZERO: return None
        if P == Qp:
            lam = fdiv(fadd(fmul(F(3), fmul(X1, X1)), A2), fmul(F(2), Y1))
        else:
            lam = fdiv(fsub(Y2, Y1), fsub(X2, X1))
        X3 = fsub(fsub(fmul(lam, lam), X1), X2)
        return (X3, fsub(fmul(lam, fsub(X1, X3)), Y1))

    def line_val(P, Qp, S):
        Sx, Sy = S; X1, Y1 = P; X2, Y2 = Qp
        if X1 == X2 and fadd(Y1, Y2) == ZERO:
            return fsub(Sx, X1)                       # vertical
        if P == Qp:
            lam = fdiv(fadd(fmul(F(3), fmul(X1, X1)), A2), fmul(F(2), Y1))
        else:
            lam = fdiv(fsub(Y2, Y1), fsub(X2, X1))
        ell = fsub(fsub(Sy, Y1), fmul(lam, fsub(Sx, X1)))
        Rp = padd(P, Qp)
        return ell if Rp is None else fdiv(ell, fsub(Sx, Rp[0]))

    def miller(P, S, m):
        f, T = ONE, P
        for bit in bin(m)[3:]:
            f = fmul(fmul(f, f), line_val(T, T, S)); T = padd(T, T)
            if bit == '1':
                f = fmul(f, line_val(T, P, S)); T = padd(T, P)
        return f

    Bpt  = (F(Bx), F(By))
    warpG = (F((-Gx) % FP), (0, Gy % FP))
    u = fpow(miller(Bpt, warpG, ORD), (FP * FP - 1) // ORD)    # reduced Tate
    assert fpow(u, ORD) == ONE and u != ONE, "degenerate pairing"
    shared = fpow(u, keph % ORD)
    L = (FP.bit_length() + 7) // 8
    buf = shared[0].to_bytes(L, 'big') + shared[1].to_bytes(L, 'big')
    key = hashlib.sha256(buf).digest()[:16]
    return AES.new(key, AES.MODE_CTR, nonce=b'\x00' * 8).decrypt(ct)


# ---- f2: biased-nonce ECDSA from one signature -----------------------------
def recover_d2(ck1, r1, s1, msg1):
    h1 = int.from_bytes(hashlib.sha256(msg1).digest(), 'big') % n
    inv_r = pow(r1, -1, n)
    two236, two100 = 1 << CW, 1 << LD
    for dt in range(1 << 20):                      # d_top = d2 >> 100 (20 bits)
        rhs = (s1 * ((dt * two236 + ck1) % n) - h1 - dt * two100 * r1) % n
        dlow = (rhs * inv_r) % n
        if dlow < two100:                          # d_low must be the low 100 bits
            d2 = dt * two100 + dlow
            k = (dt * two236 + ck1) % n
            if k and int((k * G).x) % n == r1:
                if (pow(k, -1, n) * (h1 + d2 * r1)) % n == s1:
                    return d2
    raise ValueError("d2 not found")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "session.json")
    d = json.load(open(path))

    ql = d['tapB'][2].split(); Q = Point(h2i(ql[1]), h2i(ql[2]), curve=P256)
    leaks = [h2i(l.split()[1]) for l in d['leaks']]
    gl = d['bob'][1].split(); Gx, Gy = h2i(gl[1]), h2i(gl[2])
    bl = d['bob'][2].split(); Bx, By = h2i(bl[1]), h2i(bl[2])
    ct = bytes.fromhex(d['bob'][3].split()[1])
    r1 = h2i(d['sign1'][3].split()[1]); s1 = h2i(d['sign1'][4].split()[1])
    msg1 = bytes.fromhex(d['sign1'][2].split()[1])

    e = bsgs(Q, G)                                 # G = e*Q  (small e)
    print(f"[+] backdoor e = {e}")
    ch = recover_chain(Q, e, leaks)
    print(f"[+] predicted o4/o5/oc1 from 3 leaked outputs")

    _a   = int.from_bytes(hashlib.sha256(ch['o4'].to_bytes(32, 'big')).digest(), 'big') % FP or 1
    keph = int.from_bytes(hashlib.sha256(ch['o5'].to_bytes(32, 'big')).digest(), 'big') % ORD or 1
    assert (Gy * Gy - (Gx**3 + _a * Gx)) % FP == 0, "o4 wrong (G not on curve _a)"

    f1 = pairing_decrypt(_a, Gx, Gy, Bx, By, keph, ct)
    print(f"[+] f1 = {f1!r}")

    ck1 = ch['oc1'] >> KW
    d2 = recover_d2(ck1, r1, s1, msg1)
    f2 = d2.to_bytes((d2.bit_length() + 7) // 8, 'big')
    print(f"[+] f2 = {f2!r}")

    flag = (f1 + f2).decode()
    print(f"\nFLAG = {flag}")


if __name__ == "__main__":
    main()
