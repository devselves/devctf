# The Gauntlet #2 — Beginner's Explanation

Plain-language companion to `WRITEUP.md`. Read challenge #1's beginner writeup first if
RSA is new to you — this one builds on it.

**Flag:** `picoCTF{1d68da1447328c3f11541d076c9c613957d86566}`

---

## 1. Quick recap of challenge #1

RSA security rests on two secret primes `p` and `q` with `n = p × q` public. If you ever
learn `p`, you win: `q = n/p`, then the private key `d`, then you decrypt everything.

In challenge #1 the key was corrupted but the **top half of `p`** survived in one solid
block. "Half the high bits of a prime" is exactly enough for **Coppersmith's attack** to
rebuild the rest. One unknown, one lattice, done.

## 2. What's different here

Same idea — most of `p` leaked — but this time the surviving bits are **not one clean
block**. The key kept about 78% of `p`'s bits, but the missing 22% is split into **three
separate holes** at fixed spots:

```
p = [ known ] [HOLE A] [ known ] [HOLE B] [ known ] [HOLE C] [ known ]
                40 bits           32 bits           40 bits
```

So instead of **one** unknown number to find, we have **three** unknown chunks. That
turns a one-variable puzzle into a **three-variable** one.

## 3. Why the easy tricks don't work

Two tempting shortcuts both fail:

- **"Just use the top block."** The biggest solid known block is only ~120 bits. Plain
  Coppersmith needs ~256 contiguous bits. Not enough on its own — you're forced to use
  *all* the scattered known bits together, which means three variables.

- **"Fill the holes bit by bit."** There's a classic method (branch-and-prune) that
  rebuilds `p` and `q` one bit at a time using `n = p × q`. It works great when the known
  bits are *sprinkled around*. Here each hole is a solid 32–40 bit run with nothing to
  check against inside it, so the guessing explodes to roughly a trillion possibilities
  per hole. Dead end.

## 4. The tool: multivariate Coppersmith (Herrmann–May)

There's a stronger version of Coppersmith's attack that handles **several unknown chunks
at once**. The intuition is the same as before — "the unknowns are small, and `p` divides
`n`, which is a very tight constraint" — but now the lattice (the special grid of numbers)
is built with **three** small unknowns instead of one.

The reassuring part: the total amount we don't know is only **112 bits**, while the method
can comfortably handle up to ~256. That's a huge safety margin, so the attack succeeds
easily once it's set up correctly.

Mentally, treat it as a black box again:

> feed it `n`, the known bits of `p`, and where the three holes are →
> it returns the three missing chunks.

## 5. The one tricky step (and the clean trick that saved it)

Multivariate Coppersmith has a notorious last step. After the lattice does its work, it
hands you a pile of big ugly equations in three variables, and the normal way to finish —
"solve the system of equations" (Groebner bases) — is so slow on these it effectively
hangs.

The shortcut that worked: the lattice here was *so* over-powered (112 bits unknown vs a
256-bit budget) that **almost every equation it produced was redundant** — 82 of 84 of
them. When you have that many consistent linear relations, you can skip the hard algebra
entirely and read the answer off with **basic linear algebra** (a null space + three
divisions). Fast and exact.

## 6. Getting the flag

The attack returned the three missing chunks:

```
hole A = 508722975783
hole B = 3705861630
hole C = 378000827011
```

Plug them back into the known bits → full prime `p`. Then:

1. `q = n / p`  (checked: `p × q == n`).
2. Compute `d` from `p` and `q`.
3. Decrypt `msg.enc`, strip the standard padding. Behind it:

```
Message successfully decrypted - your flag:
picoCTF{1d68da1447328c3f11541d076c9c613957d86566}
```

## 7. One-sentence takeaway

Spreading the damage across three holes instead of one doesn't save a broken key — as long
as the *total* missing amount is small, a three-variable version of the same lattice attack
rebuilds the prime and cracks it.

---

### Mini-glossary (additions to #1)

| term | plain meaning |
|------|---------------|
| multivariate | having several unknowns at once (here: 3 missing chunks) |
| Herrmann–May | the multi-unknown version of Coppersmith's attack |
| branch-and-prune | rebuild `p`,`q` bit by bit; only works if known bits are spread out |
| linearization | treat each piece as its own unknown and solve with plain linear algebra |
| null space | the set of solutions to a system of linear equations; used to read off the answer |
