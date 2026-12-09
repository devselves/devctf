# The Gauntlet #3 — Clouds (the Nimbus cipher)

**Category:** Crypto · **Technique:** Differential cryptanalysis (Furman's attack on Nimbus)
**Origin:** picoCTF 2021 — *Clouds*
**Flag:** `19d12c1185055ae2`  (raw token — this challenge has no `academy{}`/`picoCTF{}` wrapper)

## Files

| file | role |
|------|------|
| `clouds.py` / `clouds3.py` / `clouds4.py` | the cipher + a remote notes service (chosen-plaintext oracle) — **byte-identical to each other** |
| remote | rotating ports: `chatelaine:18549`, `chatelaine:15339`, `xebec:38831`, `xebec:42948` |

> **One challenge, many doors.** Every handout version is the same source and every endpoint
> serves the same `./key` and `./flag` (all return ciphertext `aed8ab…4637` for note 0). So
> these are the *same* challenge behind rotating ports, not distinct ones — the key recovered
> once decrypts them all. The flag is **single-**encrypted (`notes = [encrypt(flag)]`), so one
> decryption pass gives the plaintext. The service also caps a note at `MAX_NOTE_LEN = 512`
> **bytes**, which is why pairs are gathered in ≤30-pair (≤480-byte) `Store` calls.

## TL;DR

A custom 5-round, 64-bit block cipher. Each round does three things in a fixed order:
**XOR a round key, reverse all 64 bits, multiply by an odd constant mod 2^64.** The
40-byte key is sliced into five independent 8-byte round keys. This is the **Nimbus**
cipher, and it falls to **Furman's differential attack** (CRYPTO 2002).

The whole attack rides on one magic input difference:

```
Δ = 2^63 − 2 = 0x7FFFFFFFFFFFFFFE
```

`Δ` is a **binary palindrome** (so bit-reversal leaves it unchanged) and its low bits are
`…10`. For values whose LSB is 0, `A ⊕ B = Δ  ⟺  A + B = Δ`. That turns the multiply
step — normally the hard, non-linear part — into a *linear* equation in the round's
multiplier, which you divide out mod 2^64. Peel the last round, repeat, recover all five
keys, decrypt the flag.

---

## 1. The round function

```python
ROUNDS=5; BLOCK_LEN=8
def g(i):                       # reverse the 64-bit word
    b = bin(i).lstrip("0b").rstrip("L").rjust(64,"0")
    return int(b[::-1], 2)

def encrypt_block(b):
    k = open("./key","rb").read()          # 40 bytes
    r = int(hexlify(b),16)
    for i in range(5):
        key = int(hexlify(k[i*8:(i+1)*8]),16)
        r ^= key                            # 1) XOR key
        r  = g(r)                           # 2) reverse bits
        r  = (r * (key|1)) % (1<<64)        # 3) multiply by odd (key|1)
    return r
```

Two of those three steps move an XOR difference **predictably**:

```
XOR key      : difference unchanged      (constant cancels)
reverse g    : difference is permuted    (bit i ↔ bit 63−i)   ← LINEAR
multiply ×K  : difference NOT preserved  (carries)            ← the only non-linear step
```

So the multiply is the whole security of the cipher. Beat it and the rounds are linear.

The service wraps the cipher: **Store** encrypts your hex (block by block, ECB, no extra
pad block observed) and keeps the ciphertext as a note; **Retrieve** prints a note. Note
`0` is the encrypted flag. That is a textbook **chosen-plaintext oracle**.

## 2. Why Δ = 2^63 − 2

Two independent requirements pin it down uniquely:

**Survive the reversal.** For a difference to pass through `g` unchanged it must be a
palindrome. `Δ = 0 1111…1110 2` — bit 0 and bit 63 clear, bits 1..62 set — is symmetric.

**Linearize the multiply (Furman).**
- *Lemma 1:* if `A` and `B` both have LSB 0, then `A ⊕ B = Δ ⟺ A + B = Δ`
  (`Δ` is even, so no carry crosses bit 0).
- *Claim 1:* a pair with XOR `Δ` still has XOR `Δ` after `× (odd K)` about **half** the
  time. That gives a **one-round iterative characteristic** `Δ → Δ` with p ≈ 1/2.

(This is exactly the step I got wrong at first: I assumed no difference survives the
multiply. The palindrome-with-LSB-0 structure is the loophole.)

## 3. The extraction — division mod 2^64

Attack the **last** round, whose multiply output is the ciphertext. Let `P1, P2` be the
pre-multiplication values (after XOR-key and reversal). If the round **input** difference
is `Δ`, then `P1 ⊕ P2 = g(Δ) = Δ`, and by Lemma 1 `P1 + P2 = Δ`. With `K = key|1` (odd):

```
C1 = P1·K,  C2 = P2·K   (mod 2^64)
C1 + C2 ≡ (P1+P2)·K ≡ Δ·K      (mod 2^64)
```

Write `Δ = 2m` with `m = 2^62 − 1` (odd). Then `C1+C2` is even and

```
(C1 + C2)/2 ≡ m·K        (mod 2^63)
m² ≡ 1 (mod 2^63)  ⇒  m⁻¹ ≡ m
⇒  K mod 2^63  ≡  m · ((C1 + C2)/2)   (mod 2^63)
```

So each qualifying pair yields a **candidate `K mod 2^63`**. Filter to pairs with
`(C1⊕C2) & 3 == 2` and both `C1, C2` even (the ones Lemma 1 applies to), compute the
candidate from each, and take the **majority vote** — right pairs agree, noise scatters.

**Two undetermined bits per round:**
- bit 63 of `K` — the formula only fixes `K mod 2^63` (the halving loses the top bit);
- bit 0 of `key` — the cipher uses `key|1`, discarding the real LSB (it still affects the
  XOR step).

So each round ends in a 4-way enumeration `{k, k⊕1, k⊕2^63, k⊕2^63⊕1}`.

## 4. Peel and recurse

`peel(C, k) = g(C · (k|1)^{-1} mod 2^64) ⊕ k` inverts one round. Having recovered the last
round key, peel it off every ciphertext → you now hold the outputs of a **4-round** cipher.
Repeat the extraction on it, down to round 1.

Key subtlety I hit: **do not pre-filter pairs to "survived with XOR Δ" before voting** —
those surviving pairs are the *odd* ones, but the vote needs *even* pairs. Instead peel
*all* pairs each round and vote on all of them. This also means the attack gets **easier**
inward: round-r input has difference `Δ` with probability `2^−r`, so round 0 (plaintext)
is certain and the earliest rounds give the strongest votes.

DFS the 4 candidates per round; at the leaf, **verify the full 5-key guess against known
(plaintext, ciphertext) pairs** from the oracle. Only an exact match is accepted — a near
miss can still decode to something flag-shaped, so exact re-encryption is the only honest
check.

## 5. Statistics

The characteristic is probabilistic, so a given sample of pairs sometimes doesn't carry
enough right pairs and the solve comes up empty — resample fresh pairs and rerun.
Measured success ≈ **85–90 %** per run at **500 plaintext pairs** (`p`, `p⊕Δ`); recovery
runs in **< 3 s** once the pairs are in hand. The 512-byte note cap means pairs are
gathered in multi-block **Store** calls of ≤30 pairs (≤480 bytes) each — a 40-pair
(640-byte) store is silently rejected and returns an empty note (the original "0 pairs" bug).

## 6. Recovering the flag

```
round keys (k0..k4):
  747ca051c936ae5d  6d4d88097ee0da2b  d0bcfb256becdf2c
  6d4e47522fb44bd1  205bb4c07188a9ac

flag ciphertext : aed8ab4639466d3a71966e2e770e4637   (2 blocks)
decrypt (peel 4→0 each block):
  → b"19d12c1185055ae2"
verify: encrypt("19d12c1185055ae2", keys) == aed8ab4639466d3a71966e2e770e4637  ✓
        keys also satisfy 80 independent (pt,ct) pairs                          ✓
```

**Flag:** `19d12c1185055ae2`  (raw — no wrapper)

## 7. Dead ends (candid)

- **SAT/SMT (z3, CaDiCaL, CryptoMiniSat):** can't even do 2 of the 5 rounds in 300 s —
  the nested 64-bit variable×variable multiplies are factoring-hard. Confirmed dead,
  including on complementary (all-ones) pairs.
- **All-ones difference:** my first guess. It survives XOR+reverse but dies at the first
  multiply (confirmed 0/20000 reaching the last round). Wrong palindrome — it has LSB 1,
  so Lemma 1 doesn't apply. `Δ = 2^63−2` is the one with LSB 0.
- **Plain differential/linear:** full diffusion after 2 rounds for a *single* difference;
  only the special `Δ` has a usable one-round characteristic.

## Files produced

| file | contents |
|------|----------|
| `standalone_solve.py` | dependency-free end-to-end solver (gather → crack → decrypt) |
| `solution.json` | keys, flag ciphertext/plaintext, verification note |
