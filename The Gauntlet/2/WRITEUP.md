# The Gauntlet #2 — Corrupted RSA Key (scattered gaps)

**Category:** Crypto · **Technique:** Herrmann–May multivariate Coppersmith (factoring with known bits)
**Origin:** picoCTF — *Dachshund Attacks* family, harder variant
**Flag:** `picoCTF{1d68da1447328c3f11541d076c9c613957d86566}`

## Files

| file | role |
|------|------|
| `private.key` | corrupted RSA private key (PEM) |
| `msg.enc` | 128-byte RSA ciphertext (raw `c = m^e mod n`) |
| `plan.txt` | "How to fix corrupted key???" |

## TL;DR

Same shape as challenge #1 — `n`, `e` intact, everything secret zeroed — **except** the
leak in `p` is not a clean top half. `p` keeps 400 of its 512 bits, with **three separate
zeroed chunks** (40 + 32 + 40 = 112 unknown bits) at fixed positions. That makes it a
**three-variable** problem, solved with **Herrmann–May
multivariate Coppersmith**. Branch-and-prune does *not* work here (the gaps are
contiguous, so it explodes). The lattice does, with huge margin.

---

## 1. Recon — the gap structure

Walk the DER. `n`, `e` survive; `d`, `q`, `dp`, `dq`, `qinv` are all zero. `p` is a
512-bit prime (64 bytes) with three zeroed runs:

```
byte  0 .............. 14   15..19   20........29   30..33   34..............56   57..61   62 63
      [ known 15 B   ]      [gap A]  [ known 10B ]  [gap B]  [  known 23 B    ]   [gap C]  [kn]
                            5 bytes            4 bytes                           5 bytes
```

As bit ranges in the 512-bit prime (LSB = bit 0):

```
gap A : bits [352, 391]   40 bits unknown
gap B : bits [240, 271]   32 bits unknown
gap C : bits [ 16,  55]   40 bits unknown
total : 112 bits unknown, 400 known
```

So:

```
p = K + x1·2^352 + x2·2^240 + x3·2^16
    x1 < 2^40 (X1),  x2 < 2^32 (X2),  x3 < 2^40 (X3)
    K  = the known bytes, with the three gaps set to zero
```

`K` is literally the corrupted `p` field read as an integer (the gaps are already 0).

## 2. Why this is multivariate

Univariate high-bits Coppersmith (challenge #1) needs ~half the bits in **one
contiguous** high block. Here the top contiguous known run is only 120 bits — nowhere
near the 256 needed — and the rest of the knowledge is scattered. You must use *all*
the known bits at once, which means one unknown per gap → three variables.

**Branch-and-prune (Heninger–Shacham) is the wrong tool:** it reconstructs `p`,`q` bit
by bit from the LSB using `n = pq`, pruning on known bits. It needs the known bits
*spread out*. Our unknowns are three *contiguous* runs of 32–40 bits; inside a 40-bit
run with nothing to prune against, the branch count blows up to ~2^40 before the next
known byte. Dead end.

## 3. Herrmann–May multivariate Coppersmith

Goal: find the small root `(x1,x2,x3)` of the **linear** polynomial

```
f(x1,x2,x3) = a0 + a1·x1 + a2·x2 + a3·x3   ≡ 0 (mod p)
a0 = K,  a1 = 2^352,  a2 = 2^240,  a3 = 2^16
```

where `p | n` and `p ≈ n^0.5` (so β = 0.5). Herrmann–May bound for a linear polynomial
in `k` variables: roughly `∏Xi < n^(β^((k+1)/k))`. Here `∏Xi = 2^112`, and even the
conservative budget is `~n^0.25 = 2^256` — **huge margin**, so a small lattice works.

Construction (f made monic in `x1` by multiplying by `a1^{-1} mod n`):

```
shift polynomials:  g = x2^{k2} · x3^{k3} · f^ℓ · n^{max(t-ℓ,0)}
                    for ℓ + k2 + k3 ≤ m
```

Each `g` vanishes mod `p^t` at the root. Scale each monomial `x1^a x2^b x3^c` by
`X1^a X2^b X3^c`, build the lattice, LLL-reduce. **`m = 6, t = 1`** is the smallest that
works for this gap layout (dimension `C(9,3) = 84`).

### Root extraction — the nice part

After LLL, **82 of the 84 reduced rows vanish** at the true root over the integers.
Instead of Groebner/resultants on degree-6 trivariate polynomials (which hang), treat
every monomial as an independent unknown — **linearization**:

- Each vanishing row is a linear constraint on the 84-dim monomial vector.
- The null space of the first 82 rows is 2-dimensional.
- In that null space the low-degree columns (`1, x1, x2, x3`) turn out **proportional**
  to the constant column, so **normalization alone pins the root**:

```
x_i = ( NS[ monomial_i ] / NS[ (0,0,0) ] ) · X_i
```

No polynomial solving at all — just `nullspace()` + three ratios. Then `p = K + Σ a_i x_i`,
confirm `n mod p == 0`.

## 4. Result

```
m = 6, t = 1, dim = 84, LLL ~24 s, extraction instant.
roots (x1,x2,x3) = (508722975783, 3705861630, 378000827011)

p = 0xfe8984407b0816cc28e5ccc6bb73797672409427ca3806dd2cfdfc8d616bdce2
    f5fe6109a4dbe3876b8d1b8adc9175dfba0e1ef318801648d658029ae283a05b
q = 0xc32acde7f7117c7848fd317448a7304afcc54fe3cf7648bfdb4cbc2df0602c22
    35c5df05d388a4270998b6ae78c46eb8297ceabee8dd6b2e7cb60bff8c92921b
```

`openssl rsa -check` → `RSA key ok`; `p·q == n`; `e·d ≡ 1 (mod φ)`. Decrypting `msg.enc`
(PKCS#1 v1.5) gives:

```
Message successfully decrypted - your flag:
picoCTF{1d68da1447328c3f11541d076c9c613957d86566}
```

### FLAG

```
picoCTF{1d68da1447328c3f11541d076c9c613957d86566}
```

## 5. Solve outline

Dependencies: `pycryptodome`, `sympy`, `python-flint`, `fpylll` (needs `brew install
fplll`, `cysignals`). Core steps:

1. Parse DER → `n, e`, and the corrupted `p` bytes → `K` and the three gap positions.
2. Build `f = K + 2^352·x1 + 2^240·x2 + 2^16·x3`, bounds `2^40, 2^32, 2^40`.
3. Herrmann–May lattice (`m=6, t=1`), LLL with fpylll.
4. `flint.fmpz_mat.nullspace()` of the first `dim-2` rows; read the root off by
   normalization; recover `p`.
5. `q = n/p`, `d = e^{-1} mod (p-1)(q-1)`, decrypt, strip PKCS#1 v1.5.

## Takeaways

- A key that leaks ~78% of one prime's bits — even in **scattered** chunks — is broken.
  Total unknown (112 bits) sits far under the `n^0.25` Coppersmith budget.
- Contiguous gaps ⇒ multivariate Coppersmith, **not** branch-and-prune.
- The practical trap is **root extraction**: Groebner on degree-6 trivariate polynomials
  is unusable. Because the over-determined lattice makes almost every reduced row vanish,
  linearization + a null space turns extraction into trivial linear algebra.
- No Sage required — `python-flint` + `fpylll` carry the whole attack.
