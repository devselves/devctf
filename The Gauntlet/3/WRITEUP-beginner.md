# The Gauntlet #3 — Clouds, explained from scratch

**Flag:** `19d12c1185055ae2`  (raw — no wrapper)

This one is different from challenges #1 and #2. Those were about a broken RSA *key file*.
This is about breaking a whole *encryption machine* by feeding it carefully chosen inputs
and watching what comes out. No prior crypto knowledge assumed — the real math is in
`WRITEUP.md`; here's the intuition.

## What we're up against

There's a server that encrypts messages for you ("Store") and lets you read back encrypted
notes ("Retrieve"). One stored note — note number 0 — is the **encrypted flag**. If we can
figure out the secret key, we can decrypt that note and read the flag.

(The challenge shows up under a few names — `clouds.py`, `clouds3.py`, `clouds4.py` — on
several server addresses, but they're all the *same* program with the *same* secret key and
flag. Crack it once and you've cracked them all.)

The cipher scrambles 8 bytes (64 bits) at a time by repeating a 3-step "round" five times.
Each round:

```
1. XOR with a round key   (flip some bits)
2. reverse all 64 bits    (bit 1 ↔ bit 64, bit 2 ↔ bit 63, …)
3. multiply by an odd number, keep the low 64 bits
```

There are five round keys (40 bytes of secret in total). Brute force is hopeless — 2^320
possibilities.

## The one idea that cracks it: differences

Instead of looking at single messages, look at **pairs** of messages and track the
*difference* between them as they go through the cipher. This is **differential
cryptanalysis**.

Why pairs? Because two of the three steps treat differences very predictably:

- **XOR with a key:** both messages get the same bits flipped, so their difference is
  *unchanged*. (The key cancels out.)
- **Reverse bits:** the difference just gets reversed too. Predictable.
- **Multiply:** this is the messy one. Multiplication causes "carries" (like when
  `7 + 5` carries into the tens place), and carries scramble differences unpredictably.

So the whole strength of the cipher is that one multiply step. If we can tame it, the rest
is easy.

## The magic difference

Here's the trick. Choose the difference between your two messages to be this exact number:

```
Δ = 0111111111…1110   (a 0, then 62 ones, then a 0)
```

Two things make it special:

1. **It's a palindrome** — it reads the same forwards and backwards. So the "reverse bits"
   step doesn't change it. It sails through untouched.

2. **It plays nicely with multiplication.** There's a small theorem (Furman's Lemma):
   when two numbers both end in a `0` bit and their XOR-difference is this `Δ`, then their
   *XOR* and their ordinary *sum* are the **same number**. That's the key that unlocks the
   multiply:

```
If the two values going into the multiply sum to Δ (a number we know),
then the two ciphertexts coming out sum to  Δ × (the secret multiplier).
```

Now it's just arithmetic: we see the two ciphertexts, we add them, and we **divide by Δ**
(a special kind of division that works on binary numbers) to get the secret multiplier of
that round. The non-linear step became a one-line equation.

## Peeling the onion

We can only pull this trick on the **last** round, because that's the round whose output we
actually see (the ciphertext). So:

1. Recover the last round's key with the division trick above.
2. "Undo" the last round on every ciphertext we have (we now know its key).
3. What's left is the *same cipher with one fewer round* — and now its last round is
   exposed. Recover that key. Undo it. Repeat.

Five peels, five keys. A nice bonus: it gets *easier* as we go inward, because our chosen
difference is more likely to survive the earlier rounds.

## Loose ends

- Each round's math leaves **2 bits** of the key undetermined, so we try all 4
  combinations and keep the one that works.
- The method is **statistical** — it needs enough "good" pairs, and occasionally a batch
  doesn't have enough. If a run fails, grab fresh pairs and try again. (~85% success with
  500 pairs.)
- At the very end we **double-check**: take the full set of recovered keys, re-encrypt a
  message we already know the answer to, and confirm it matches exactly. A key that's
  *almost* right can decrypt the flag into something that *looks* like a flag but isn't —
  so we never trust "it looks right," only "it matches exactly."

## Getting the flag

With all five keys recovered, we decrypt note 0:

```
encrypted flag :  aed8ab4639466d3a71966e2e770e4637
decrypts to     :  19d12c1185055ae2
```

Double-checked by re-encrypting it back to the exact same ciphertext. Done.

**Flag:** `19d12c1185055ae2`  (raw — no wrapper)

## Mini-glossary

- **Block cipher** — encrypts fixed-size chunks (here, 8 bytes) at a time.
- **Round** — one repetition of the scramble steps; ciphers stack several for safety.
- **Chosen-plaintext attack** — you get to pick what gets encrypted and study the outputs.
- **Difference / differential** — the XOR of two values; tracking it through the cipher is
  the whole technique.
- **Palindrome (in bits)** — a bit pattern that's the same reversed; survives the reversal
  step.
- **Nimbus** — the (little-known, now-broken) block cipher this challenge re-implements.
