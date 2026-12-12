# nitecoin — beginner walkthrough

**Goal:** empty the Vault. It holds 10 ETH. Make its balance 0.

## The characters

- **Vault** — holds the ETH. It releases ETH to a "liquidator" when told to by the Bridge.
- **Bridge** — a messenger that tells the Vault to release collateral. It remembers one
  pending message and can **retry** it.
- **LendingPool** — lets you `liquidate` a borrower (pay their debt, trigger the release)
  and offers a **flash loan** (borrow tokens with no collateral if you pay them back in the
  same transaction).
- **BORROWER** (`0xdeadbeef`) — has a 10,000 NITE debt backed by 5 ETH of collateral.

## The setup oddity

The Vault was funded with **10 ETH**, but its internal ledger (`locked[BORROWER]`) only
records **5 ETH**. So there's 5 ETH of "extra" ETH sitting in the Vault that the accounting
doesn't track. We want all 10.

## Two mistakes that combine

1. **The Vault pays before it updates its books.** When it releases 5 ETH it does:
   *send the ETH first, then subtract 5 from the ledger.* While the ETH is being sent, the
   ledger still says 5 — so a second release started right then also sees "5 available" and
   is allowed.
2. **Anyone can press "retry" on the Bridge.** The Bridge keeps the pending release until a
   delivery fully succeeds. If you re-enter during the first payout, the pending release is
   still there, so you can retry it and get paid **again**.

## The attack

1. Flash-loan 10,000 NITE from the pool (free, repaid at the end).
2. Call `liquidate(BORROWER)`. This pays the debt (with the flash-loaned NITE) and tells the
   Bridge to release 5 ETH to you.
3. The Vault sends you 5 ETH. **In the moment you receive it**, your contract calls the
   Bridge's `retryDelivery()` — which releases **another** 5 ETH, because the ledger hasn't
   been decremented yet.
4. Now you've received 10 ETH; the Vault is empty. The flash loan's NITE is back in the
   pool, so it's happy. Done — `isSolved()` is true.

## Verify

```bash
cd exploit
forge install foundry-rs/forge-std
forge test -vvv      # vault drained to 0, isSolved() == true
```

## The lesson

Two classics stacked:
- **Checks-Effects-Interactions violated:** never send money before updating your state, or
  the receiver can call back in and double-spend the stale state (reentrancy).
- **A permissionless "retry" over mutable pending state** lets an attacker replay an action.
  Together they turn one 5-ETH payout into two.
