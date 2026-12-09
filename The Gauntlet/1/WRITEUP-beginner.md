# The Gauntlet — Beginner's Explanation

A plain-language companion to `WRITEUP.md`. Same solve, fewer assumptions. If you've
never touched RSA or lattices, start here.

**Flag:** `picoCTF{d741543f172970457e6a9aaa890935b8}`

---

## 1. The 60-second RSA refresher

RSA is a public-key crypto system. It's built from two big secret prime numbers, usually
called **p** and **q**.

- Multiply them together: `n = p × q`. This `n` is public — everyone can see it.
- There's a public exponent `e` (almost always `65537`).
- Together `(n, e)` is the **public key**. Anyone can use it to *encrypt* a message:
  `ciphertext = message^e mod n`.
- To *decrypt*, you need a secret number `d` (the **private key**). `d` is computed from
  `p` and `q`.

The whole security rests on one fact: **given only `n`, nobody can find `p` and `q`.**
Multiplying two 512-bit primes is easy; splitting a 1024-bit `n` back into them
("factoring") is believed to be practically impossible. If you ever learn `p`, the game
is over — you compute `q = n / p`, then `d`, then you can decrypt everything.

## 2. What a private key file actually contains

A `.pem` private key isn't just `d`. To make decryption fast, it stores a whole bundle:

```
n       the public modulus
e       the public exponent (65537)
d       the private exponent      ← the secret
p, q    the two secret primes     ← the REAL secret
dp, dq, qinv   speed-up values derived from p and q
```

So the file is full of redundant copies of the secret. That redundancy is what saves us.

## 3. What "corrupted" means in this challenge

We decoded the key file and looked at each field. Almost everything secret had been
**overwritten with zeros**:

```
n     fine
e     fine
d     all zeros   (gone)
q     all zeros   (gone)
dp, dq, qinv   all zeros   (gone)
p     ← HALF of it survived: the top 256 bits are intact,
        the bottom 256 bits are zeros
```

So you **cannot** "repair" this file by fixing bytes — the secret genuinely isn't in
there anymore. But one clue leaked: **the top half of the digits of prime `p`.**

Think of `p` as a 155-digit number. We know the first ~77 digits. We don't know the
last ~77. The question becomes: *can half of a prime be enough to find the whole thing?*

## 4. The key idea: half of a prime is enough

Here's the surprising math result (due to Don Coppersmith, 1996):

> If you know **roughly half the high-order bits of a prime factor** of `n`,
> you can recover the rest and factor `n` — efficiently.

Why does half work? Intuition:

- `p` divides `n` exactly (`n = p × q`). That's a very strong constraint.
- We know `p` looks like `p = (known top half) + (unknown bottom half)`.
- The unknown bottom half is "small" compared to `p` itself (it's only half the size).
- Coppersmith's method turns "find a *small* unknown that makes this divide `n`" into a
  geometry problem and solves it.

## 5. What the lattice / LLL actually does (no equations)

The tool is called **LLL** (a famous algorithm). Here's the honest-but-gentle version:

- We build a grid of specially chosen numbers — a **lattice** — designed so that one
  particular "short" point in the grid *encodes* the missing bottom half of `p`.
- LLL's job is to find short vectors in that grid. When it hands back the shortest one,
  we read the missing bits of `p` straight off it.
- Then `p` is complete → `q = n/p` → `d` → decrypt. Done.

You don't have to understand *why* the grid works to use it — think of LLL as a black box:
"feed it the known half of `p` and `n`, it spits out the missing half." The full
construction is in `WRITEUP.md` §2 if you want the real thing.

## 6. The one annoying catch (and the fix)

Coppersmith's trick has a size limit: the unknown part must be a *little* smaller than a
certain threshold. In this challenge the unknown is **exactly at** that threshold — right
on the edge, no breathing room. So a single run of LLL just barely fails.

The fix is dumb and effective: **guess the first few unknown bits by brute force.** Each
guess you make shrinks the "unknown part" a little, which pushes it safely under the
threshold. We guessed the top **9** unknown bits — that's `2^9 = 512` possibilities — and
ran the LLL black box once per guess. One of those 512 guesses is correct; when we hit it,
LLL succeeds and out pops `p`.

```
for each of 512 guesses:
      assume these 9 bits of p
      run LLL
      did it give a real factor of n?  → yes → DONE
```

Because the 512 guesses are independent, we ran them across 10 CPU cores at once.
The correct one turned out to be guess #388; total time ~20 minutes.

## 7. Getting the flag

Once `p` was recovered:

1. `q = n / p`  (and we checked `p × q == n` — it matched).
2. Compute `d` from `p` and `q`.
3. Decrypt: `message = ciphertext^d mod n`.
4. The decrypted bytes had some standard padding in front (`00 02 … 00`), which we
   stripped off. Behind it:

```
Here is your flag: picoCTF{d741543f172970457e6a9aaa890935b8}
```

## 8. The one-sentence takeaway

A private key that keeps the public modulus **and even half of one secret prime** is not
"corrupted" — it's crackable, because half the bits of a prime are mathematically enough
to rebuild the whole key.

---

### Mini-glossary

| term | plain meaning |
|------|---------------|
| modulus `n` | the public `p × q`; everyone sees it |
| factoring | splitting `n` back into `p` and `q` (normally infeasible) |
| `p`, `q` | the two secret primes the key is built from |
| `d` | the private exponent; what you need to decrypt |
| Coppersmith's attack | method to recover a value when you know *most* of it |
| lattice / LLL | a grid of numbers + an algorithm that finds short points in it |
| brute force | trying all possibilities for a small unknown (here, 9 bits) |
| PKCS#1 v1.5 padding | standard filler bytes wrapped around a message before encryption |
