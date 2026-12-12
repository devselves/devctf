# Hook's Exchange Services — beginner walkthrough

**Goal:** make the vault hold less than 1 WETH. It starts with 100 WETH (and 100000
NITE, a cheap token). You have no money to start with.

## The pieces

- **Vault**: a mini Uniswap. You can `swap` one token for the other. Its price comes from
  a "constant product" pool: 100 WETH paired with 100000 NITE, so 1 WETH ≈ 1000 NITE.
- **Flash accounting**: instead of paying up front, the vault tracks a running tab
  (`deltas`) for you during one `unlock()` call. Positive = the vault owes you; negative =
  you owe the vault. At the end of `unlock()`, **every tab must be back to zero** or the
  whole thing is cancelled. You pull what you're owed with `take`, pay what you owe with
  `settle`.
- **RewardHook**: a "loyalty" bonus that runs on each swap and hands you a small rebate.

## The mistake

The hook calculates your rebate from the **amount you put in**, but pays it in the
**token you take out**:

```
rebate = (amount_in) * 0.3% / 2 = 0.15% of amount_in
```

If you put in NITE (cheap) and take out WETH (expensive), the rebate is "0.15% of a big
NITE number" but handed to you **as WETH**. Because NITE is ~1000× cheaper than WETH, that
rebate is worth ~1000× what it should be. The vault just mints you free WETH.

## The plan (no money needed)

Because of flash accounting you can run a tab, so you need nothing to start:

1. **Swap 66,430 NITE → WETH.** The honest output is ~40 WETH, but the buggy rebate adds
   **~99.6 WETH** on top. Your tab: +139 WETH, −66,430 NITE.
2. **Swap ~40 WETH → NITE** to earn back the 66,430 NITE you owe. Now your NITE tab is
   back to ~0, and you still have ~99.4 WETH of credit.
3. **Take ~99.4 WETH** out of the vault. It had 100, so it's left with ~0.6 WETH — under
   the 1 WETH target. Take the tiny leftover NITE too so every tab is zero, and `unlock()`
   succeeds.

Done — vault WETH ≈ 0.6 < 1.

## Check the math without a blockchain

The exact integer math is simulated in Python:

```bash
cd exploit/sim
python3 -I solve_search.py
# RESULT: vault WETH = 0.595135935 ether  (<1 ? True)   NZ_COUNT=0 (valid unlock? True)
```

Then run it for real with Foundry:

```bash
cd exploit
forge install foundry-rs/forge-std
forge test -vv
```

## The lesson

A value is two things: *how much* and *which token*. If code measures "how much" in one
token but pays in another, and the two tokens have very different prices, that gap is free
money. Here the reward used the input token's size to pay an output-token bonus — swap the
cheap token for the expensive one and the bonus explodes.
