# ANT Farm — Dual_EC_DRBG backdoor → pairing-DH + biased-nonce ECDSA

**Category:** Crypto · **Technique:** recover the Dual_EC_DRBG backdoor scalar
(small `e` with `P = e·Q`), predict the generator's future outputs, then use
those outputs to (a) reconstruct a pairing Diffie-Hellman key and (b) break a
single ECDSA signature whose nonce leaks the private key's top bits.
**Origin:** niteCTF 2026 — *ANT Farm* ("ANT" = the NSA ANT catalog; the prompt
*"2 bytes of uncertainty was never enough to keep NSA out of everything that
follows"* is the 16-bit output truncation).
**Given:** `handout/server.py`, `handout/exchange.py`, and a live service
(`ncat --ssl antfarm-….challsa.nitectf.com 1337`).
**Flag:** `nite{y0ur_rn6_b3l0n65_70_7h3m}` ("your rng belongs to them").
**Status:** **SOLVED** — `solve.py` reproduces both halves from a captured
`session.json`.

---

## 0. What we're holding

The flag is split into two server secrets, each 15 bytes:

- `f1` — encrypted with AES-CTR under a key derived from a pairing-based key
  exchange with "Bob" (`exchange.session`). Served as `ct` by menu option 3.
- `f2` — **is** the ECDSA private key `d2 = int.from_bytes(f2,'big')` (~120 bits).
  Menu option 4 signs a chosen message with it.

Both halves are gated by the same random number generator, so the RNG is the
whole challenge.

## 1. The RNG is Dual_EC_DRBG, and it is backdoored

From `server.py`:

```python
def step(state, P, Q):
    T = state * P
    s_next = int(T.xy()[0])     # new state  = x(state·P)
    R = s_next * Q
    return s_next, int(R.xy()[0])   # output   = x(s_next·Q)
```

That is textbook **Dual_EC_DRBG**: state iterates on one point, output on another.
`P` is always the standard P-256 generator `G256` (menu option 1 prints it), `Q`
is produced fresh per tap by a secret `gen_line()`.

The famous backdoor: if you know `e` with `P = e·Q`, then from an output point
`R_k = s_k·Q` you get the **next state** for free:

```
e·R_k = e·s_k·Q = s_k·(e·Q) = s_k·P   →   x(e·R_k) = s_{k+1}
```

Normally `e = dlog_Q(P)` is infeasible on P-256. Here `gen_line` makes it
**small**, so BSGS finds it in seconds. (The hint's "2 bytes" is the separate
fact that each output is truncated by 16 bits — `leaked.append(o >> 16)` — which
we brute during state recovery.)

```bash
python3 - <<'PY'   # on the Q printed by option 1
from fastecdsa.curve import P256; from fastecdsa.point import Point
G,n=P256.G,P256.q
Q=Point(0xdf1e3ee5...,0x2a095385...,curve=P256)   # from the tap
# BSGS: smallest e with G == e*Q   → e = 721233   (per-tap, always small)
PY
```

`G = e·Q`, i.e. `P = G256 = e·Q`, so the backdoor is `e` (tapB: `e = 721233`).

## 2. Capture one coherent tap

Every tap re-randomizes `Q` (and `e`), so the leaks, the key exchange, and the
signatures must all come from the **same** `new_tap()`. `new_tap` runs five
steps internally: outputs 1–3 are leaked (option 2, ×3), outputs 4–5 feed the
key exchange; option 4 then consumes one further step per signature.

```bash
python3 session.py      # taps, reads 3 leaks, option 3 (G/B/ct), signs once
```

`session.py` writes `session.json`. **Budget warning:** `SIG_LIMIT = 2` and the
counter lives in a single server-side file, so an instance yields **at most two
signatures ever** — we only needed one.

## 3. March the generator from three truncated outputs

Anchor on the earliest leak and brute its 16 missing low bits; verify forward
against the other two leaks (a false match has probability ≈ `2^-474`), then keep
marching to get `o4, o5` (key exchange) and `oc1` (first signature's nonce
material):

```
R1 from leaked[0]  (try 2^16 low bits × 2 signs)
  s2 = x(e·R1); R2 = s2·Q;  check  x(R2)>>16 == leaked[1]
  s3 = x(e·R2); R3 = s3·Q;  check  x(R3)>>16 == leaked[2]      ← locks the chain
  R4 = x(e·R3)·Q → o4 ;  R5 = x(e·R4)·Q → o5 ;  R6 = x(e·R5)·Q → oc1
```

## 4. `f1` — pairing Diffie-Hellman *without* Bob's key

`exchange.py` builds a supersingular curve `E: y² = x³ + a·x` over `GF(FP²)`
(`FP ≡ 3 mod 4`, `FP+1 = 4·ORD`, so `ORD | FP²−1`). With predicted `o4, o5`:

```
a    = sha256(o4)·…  % FP          # anchor curve parameter
keph = sha256(o5)·…  % ORD         # ephemeral scalar
G    = anchor(a)                   # printed by option 3 (GF(FP)-rational)
B    = dB·G                        # printed by option 3 — Bob's public point
u    = G.tate_pairing(warp(G), ORD, 2)
shared = u^(dB·keph)               # server's secret
```

We never learn Bob's `dB`, but **bilinearity removes it**:

```
u^(dB·keph) = e(G, warp(G))^(dB·keph) = e(dB·G, warp(G))^keph = e(B, warp(G))^keph
```

so `shared = e(B, warp(G))^keph` from the **public** `B`. `warp(G) = (−Gx, i·Gy)`
is the distortion map; `G` and `B` are GF(FP)-rational (checked on-curve, which
also validates `o4`). Implemented as a hand-rolled Miller loop in `GF(FP²)`.

Two subtleties that decide the key:

- **Reduced-Tate exponent.** Sage's `tate_pairing(·, ORD, 2)` returns the value
  in `GF(FP²)`; the exponent that matches is `(FP²−1)/ORD`. (The naïve
  `(FP⁴−1)/ORD` squares the result because `FP²+1 ≡ 2 (mod ORD)` — a different,
  wrong key.)
- **Miller normalization is harmless here.** `(FP²−1)/ORD = 4(FP−1)`, and any
  `GF(FP)`-factor `c` satisfies `c^(FP−1)=1`, so sign/vertical-line conventions
  (all real, since `B,G` are rational) are killed by the final exponentiation.
  Only `warp(G)`'s imaginary part survives.

```
key = sha256( pack(shared) )[:16];  f1 = AES-CTR(key, nonce=0).decrypt(ct)
#   → b'nite{y0ur_rn6_b'
```

## 5. `f2` — biased-nonce ECDSA from **one** signature

Option 4 signs with the real key `d2`, but builds the nonce from the RNG and the
key itself (`ld=100, KW=20, CW=236`):

```
oc = next Dual_EC output;   ck = oc >> 20            # 236 bits, we predict it
d_top = d2 >> 100                                    # top 20 bits of the key
k = (d_top << 236) + ck                              # the nonce
r = x(k·G256) mod n;   s = k⁻¹·(h + d2·r) mod n
```

So the nonce's high bits **are** the key's high bits. With `ck` known from the
chain and `d2 = d_top·2¹⁰⁰ + d_low`:

```
s·(d_top·2²³⁶ + ck) ≡ h + (d_top·2¹⁰⁰ + d_low)·r   (mod n)
```

One signature, two unknowns — but `d_top` is only 20 bits. Brute all `2²⁰`
values, solve `d_low` from the linear equation, and keep the **unique** one with
`d_low < 2¹⁰⁰` (a wrong `d_top` gives `d_low` uniform in `[0,n)`, so
`P(d_low<2¹⁰⁰) ≈ 2⁻¹⁵⁶`). Verify by re-signing.

```
d2 = 0x336c306e36355f37305f3768336d7d  →  b'3l0n65_70_7h3m}'
```

(With both signatures available it's just a 2×2 linear system in `(d_top,d_low)`
mod `n`; the single-sig brute is the fallback that the spent budget forced, and
it is strictly stronger — it needs no second sample.)

## 6. Proof — reproduce end to end

```bash
pip install fastecdsa pycryptodome
python3 solve.py          # reads session.json
#  [+] backdoor e = 721233
#  [+] predicted o4/o5/oc1 from 3 leaked outputs
#  [+] f1 = b'nite{y0ur_rn6_b'
#  [+] f2 = b'3l0n65_70_7h3m}'
#  FLAG = nite{y0ur_rn6_b3l0n65_70_7h3m}

ctf flag ant     # nite{y0ur_rn6_b3l0n65_70_7h3m}
ctf solve ant    # the one-screen recipe
```

`f1 ++ f2 = nite{y0ur_rn6_b3l0n65_70_7h3m}`.

## Collected techniques

- **Dual_EC_DRBG backdoor** = `P = e·Q`; next state `= x(e·R_k)` from an output
  point. When `gen_line` makes `e` small, BSGS recovers it — you *are* the NSA.
- **Truncated-output recovery:** anchor on the earliest leak, brute the dropped
  low bits, verify forward against later leaks to lock the chain, then march.
- **Pairing DH without the private key:** `e(dB·G, X)^k = e(B, X)^k` — the public
  point plus bilinearity replaces the secret. Match the library's *exact*
  reduced-Tate exponent (`(q^k−1)/n`), and note that `GF(q)`-factors die in the
  final exponentiation so Miller sign conventions don't matter.
- **Nonce that leaks the key:** when nonce MSBs equal key MSBs and the shared
  part is small (20 bits here), a single signature suffices — brute the shared
  bits, solve the rest linearly, filter by the size constraint.
