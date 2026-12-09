# The Gauntlet — Corrupted RSA Key

**Category:** Crypto · **Technique:** Coppersmith known-high-bits factorization (RSA)
**Origin:** picoCTF — *Dachshund Attacks* (partial-key / high-bits RSA)
**Flag:** `picoCTF{d741543f172970457e6a9aaa890935b8}`

## Files

| file | role |
|------|------|
| `private.key` | a *corrupted* RSA private key (PEM) |
| `msg.enc` | 128-byte RSA ciphertext (raw `c = m^e mod n`) |
| `plan.txt` | scratch note: "How to fix corrupted key???" |

## TL;DR

The private key isn't recoverable by patching bytes — `d`, `q`, and the low half of
`p` are zeroed and genuinely gone. But the **top 256 bits of the 512-bit prime `p`
survived**. Half of a prime's bits is exactly the threshold for **Coppersmith's
known-high-bits attack**: build a lattice, LLL-reduce it, recover the low bits of `p`,
refactor `n`, rebuild `d`, decrypt.

---

## 1. Recon — what's actually in the key

Base64-decode the PEM body and walk the DER (`RSAPrivateKey ::= SEQUENCE { version, n, e, d, p, q, dp, dq, qinv }`):

```
field   len   state
-----   ---   ------------------------------------
version  1    00
n       129   intact        (1024-bit modulus, high bit set)
e         3   010001
d       128   ALL ZERO
p        65   top 32 bytes intact, low 32 bytes ZERO   <-- the leak
q        65   ALL ZERO
dp      65   ALL ZERO
dq      64   ALL ZERO
qinv    64   ALL ZERO
```

So "fixing" the file is a dead end — the private material is destroyed. What matters is
the one survivor: the **high 256 bits of `p`** (a 512-bit prime).

```
p = p_high · 2^256 + x        with  x  unknown,  0 ≤ x < 2^256
p_high = 0xe700568ff506bd5892af92592125e06cbe9bd45dfeafe931a333c13463023d4f
```

## 2. The vulnerability

Knowing **half the high bits of a factor** of `n` is the textbook condition for
Coppersmith / Howgrave-Graham. Define

```
f(x) = p_high·2^256 + x        f(x0) ≡ 0 (mod p),   p | n,   p ≈ n^(1/2)
```

`x0` (the missing low 256 bits of `p`) is a *small root* of `f` modulo the unknown
divisor `p`. Coppersmith finds small roots modulo an unknown divisor `b ≥ n^β` up to

```
|x0| < n^(β²)       here β = 1/2  →  |x0| < n^(1/4)
```

The method: pick an integer `m` and build the lattice spanned by the polynomials

```
n^(m-i) · f(x)^i     for i = 0..m          (these vanish mod p^m at x0)
x^j   · f(x)^m       for j = 1..t
```

scaled `x → X·x` (`X` = bound on the root). LLL-reduce; the shortest vector is a
polynomial `g` small enough that `g(x0) = 0` **over the integers**, not just mod `p`.
Factor `g`, read off the integer root `x0`, and you have `p`.

## 3. The gotcha — sitting on the boundary

Here `n` is a 1024-bit number but `n ≈ 2^1023.85`, so

```
n^(1/4) ≈ 2^255.96   while the unknown x0 can be up to 2^256
```

The unknown is *exactly* at (slightly above) the recoverable bound. A single lattice
will **not** converge — Coppersmith reaches `n^(1/4)` only asymptotically, and for any
finite `m` there's a deficit of a few bits.

Measured deficit (how many bits below `2^255.96` a given lattice actually reaches),
on synthetic 1024-bit instances:

```
m = 16   →  deficit ≈ 7 bits
m = 24   →  deficit ≈ 5 bits
```

(Far better than the naive `256/m` worst-case estimate — empirically ~`120/m`.)

**Fix:** brute-force the top few unknown bits of `p` to buy margin, and run one lattice
per guess. With `m = 24` the deficit is ~5 bits, so brute-forcing `b = 8–9` top bits
clears it with room to spare: at most `2^b` LLL reductions, one of which hits the real
`p`. Embarrassingly parallel across cores.

## 4. Decrypt

Once `p` is known:

```
q = n / p
d = e^(-1) mod (p-1)(q-1)
m = c^d mod n            # c = int(msg.enc)
```

Strip PKCS#1 v1.5 padding (`00 02 <random> 00 <message>`) to get the flag.

Verify the rebuilt key before trusting it:

```
$ openssl rsa -in recovered.pem -check -noout
RSA key ok
```

and `p * q == n` holds.

---

## 5. Solve script

Dependencies (macOS): `pip install pycryptodome sympy python-flint`, plus `fpylll`
(optional, needs `brew install fplll` then build against it). The script below uses
`python-flint` for both LLL and integer-polynomial root-finding.

```python
import time
from multiprocessing import Pool
from flint import fmpz_mat, fmpz_poly

n = int("00b8cb1cca99b6ac41876c18845732a5cbfc875df346ee9002ce608508b5fcf6"
        "b60a5ac7722a2d64ef74e1443a338e70a73e63a303f3ac9adf198595699f6e9f"
        "30c009d219c7d98c4ec84203610834029c79567efc08f66b4bc3f564bfb57154"
        "6a06b7e48fb35bb9ccea9a2cd44349f829242078dfa64d525927bfd55d099c024f", 16)
e = 0x10001
p_high = int("e700568ff506bd5892af92592125e06cbe9bd45dfeafe931a333c13463023d4f", 16)
P_HI = p_high << 256
m = t = 24
b = 9
unknown = 256 - b

def polymul(a, b):
    r = [0]*(len(a)+len(b)-1)
    for i, ai in enumerate(a):
        for j, bj in enumerate(b): r[i+j] += ai*bj
    return r
def polypow(f, k):
    r = [1]
    for _ in range(k): r = polymul(r, f)
    return r

def coppersmith(n, p_approx, X, m, t):
    f = [p_approx, 1]; dim = m + 1 + t; polys = []
    for i in range(m+1):
        polys.append([c*(n**(m-i)) for c in polypow(f, i)])
    for j in range(1, t+1):
        polys.append([0]*j + polypow(f, m))
    M = [[0]*dim for _ in range(dim)]
    for r, g in enumerate(polys):
        for k, c in enumerate(g):
            if k < dim: M[r][k] = c*(X**k)
    red = fmpz_mat(M).lll()
    for row in range(min(dim, 4)):
        coeffs = [int(red[row, k])//(X**k) for k in range(dim)]
        while coeffs and coeffs[-1] == 0: coeffs.pop()
        if len(coeffs) < 2: continue
        try: rts = fmpz_poly(coeffs).roots()
        except Exception: continue
        for rr, _ in rts:
            r0 = int(rr)
            if 0 <= r0 <= X and p_approx+r0 > 1 and n % (p_approx+r0) == 0:
                return p_approx + r0
    return None

def check(g):
    p = coppersmith(n, P_HI | (g << unknown), 1 << unknown, m, t)
    return (g, p) if p else None

if __name__ == "__main__":
    found = None
    with Pool(10) as pool:
        for res in pool.imap_unordered(check, range(1 << b), chunksize=1):
            if res:
                _, found = res; pool.terminate(); break
    p = found; q = n // p
    d = pow(e, -1, (p-1)*(q-1))
    c = int.from_bytes(open("msg.enc", "rb").read(), "big")
    pt = pow(c, d, n).to_bytes(128, "big")
    print("p =", hex(p))
    print(pt[pt.find(b"\x00", 2)+1:] if pt[:2] == b"\x00\x02" else pt)
```

The `Pool(10)` fans the ≤512 independent guesses across cores — this is embarrassingly
parallel, each guess is a self-contained LLL. Single-process works too, just ~10× slower.

### Faster alternatives

The exact-integer LLL on ~24k-bit entries is the bottleneck (~14s/lattice solo, slower
under core contention). To do this in ~2 min instead of ~20:

- **SageMath** — one shot, no hand-rolled lattice:
  ```python
  P.<x> = PolynomialRing(Zmod(n))
  f = (p_high << 256) + x
  x0 = f.small_roots(X=2**256, beta=0.49, epsilon=1/30)[0]   # tune epsilon if empty
  p = int(f(x0)); assert n % p == 0
  ```
  Sage's `small_roots` uses an optimized fplll/BKZ and auto-picks `m,t`. On the exact-half
  boundary you still tune `epsilon` down (bigger lattice) or wrap it in the same top-bits
  brute-force.
- **Lower `m`** — `m=16` has deficit ~7 bits (needs `b≈8`), cheaper per lattice; trades a
  slightly larger brute-force for much faster LLL.

---

## 6. Result

Hit on brute-force guess **388** of 512 (`m=24, t=24, b=9`), ~20 min across 10 cores.
`p·q == n` and `openssl rsa -check` confirm the rebuilt key (`recovered.pem`) is valid.

```
p = 0xe700568ff506bd5892af92592125e06cbe9bd45dfeafe931a333c13463023d4f
    c25c71b1e8c70d8c28c10fe025474ea96f90887e707f76205565e9e241d571bb
q = 0xcccaa14bc484c5a1247fff344c581a7035c1edfe5e0753199aede5006530ba71
    4b09314cdb71e825222475791e820fbef50a7909b192a617cf54c5b39f2dce7d

msg.enc decrypts (PKCS#1 v1.5) to:
    "Here is your flag: picoCTF{d741543f172970457e6a9aaa890935b8}"
```

### FLAG

```
picoCTF{d741543f172970457e6a9aaa890935b8}
```

## Takeaways

- A "corrupted" RSA key that keeps `n`, `e`, and **half of one prime** is not corrupted
  enough — half the high bits of `p` breaks it.
- The `n^(1/4)` bound is exact and asymptotic. On instances that sit on the boundary,
  combine Coppersmith with a small brute-force over the top unknown bits.
- Tooling matters: `python-flint`'s exact LLL + integer-polynomial `.roots()` is enough;
  `sympy.all_roots()` on a degree-~50 big-integer polynomial is unusably slow — use a
  real polynomial factorizer.
