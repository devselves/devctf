# Gas Mirage — niteCTF (author: Phoenix)

**Flag:** `nite{b0ul3vard_0f_br0k3n_0pc0de5}`

**Category:** EVM reversing / gas-metering puzzle
**Handout:** 283 bytes of raw EVM bytecode (`handout/bytecode.txt`), Osaka hardfork.

## TL;DR

The prompt sells a gas-metering maze: craft a single transaction (calldata + gas
limit) that routes a self-referential jump, tunes an inner gas-burn loop, and lands
the outer call's remaining gas inside a tight window so execution reaches `STOP` and
emits the flag in a `LOG0`.

**That whole maze only gates *reaching* the log. The log's *content* is a pure
function of one 16-bit value `K` taken from calldata bytes [2:4].** Brute-forcing
`K` over `0..65535` (instant) reconstructs the flag string with no EVM, no gas
solve, no Osaka fork. The flag does not depend on solving the puzzle.

## Reproduce

```bash
cd solve

# 1. disassemble the 283-byte machine
python3 -I disasm.py ../handout/bytecode.txt

# 2. recover the flag from the LOG0 content (pure keccak, no EVM)
PYTHONPATH=. python3 brute.py
# -> K=0x0fe4 (4068)  ->  nite{b0ul3vard_0f_br0k3n_0pc0de5}
```

`keccak.py` is a dependency-free Keccak-256 (Ethereum 0x01 padding). Self-test:

```bash
python3 -I keccak.py
# c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470   (keccak256(""))
# 4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45   (keccak256("abc"))
```

## The machine

Calldata is exactly 8 bytes: `b0 b1 b2 b3 b4 b5 b6 b7`.

| name | bytes      | role                                            |
|------|------------|-------------------------------------------------|
| `A`  | b0..b3     | 32-bit "selector"                               |
| `H`  | b0,b1      | outer remaining-gas lower bound                 |
| `K`  | b2,b3      | **flag selector — sets the log content**        |
| `C`  | b4..b7     | inner-call params                               |
| `N`  | b4         | inner gas-burn loop iteration count             |
| `T`  | b4,b5,b6   | inner equality target                           |
| `Q`  | b7         | inner mixing byte                               |

### Entry (0x0000)

```
CALLER ADDRESS EQ  PUSH2 0x00cb  JUMPI
```

`CALLER == ADDRESS` → jump to the **inner** routine (0x00cb). A self-`CALL` satisfies
this; the outer transaction from an EOA falls through.

### Outer routing trick (0x0007–0x0037) — the "mirage"

Requires `CALLDATASIZE == 8`, then computes a jump target from a **gas delta**:

```
GAS ... MSTORE(off = (A & 0x3ff)*32, ...) ... GAS SUB   -> delta
target = (A XOR delta XOR 0x1ce0) & 0xffff
JUMP
```

`delta` is the gas consumed across an `MSTORE` whose **memory-expansion cost depends
on the offset** `(A & 0x3ff)*32`. So the jump destination is a function of `A` *and*
the metered expansion cost. The only useful landing is `0x0048` (the real outer
routine); every other nearby `JUMPDEST` (0x38/0x3c/0x40/0x44) is `REVERT`. This is
the "meter never lies... or does it" — you steer control flow with gas accounting.

### Outer routine (0x0048)

1. `CALLDATACOPY` 8 bytes to memory, then `CALL(self, 8 bytes calldata, value 0, all gas)`
   — the **inner call** (enters at 0x00cb because `CALLER == ADDRESS`).
2. Require inner success.
3. Gas window check: `H < gas_remaining <= H + 15` (`H = b0b1`). Two comparisons at
   0x0069 and 0x007c bound it on both sides.
4. Compute and emit the flag:
   ```
   h1   = keccak256(K padded to 32 bytes)          ; K = A & 0xffff = b2b3
   flag[0:32] = h1 XOR 0xf6670fd5...ef445e63
   flag[32]   = (keccak256(h1)[0]) XOR 0xcd
   LOG0(mem[0:33])
   STOP
   ```

**Only `K` feeds the log.** Everything else is plumbing to reach line 4.

### Inner routine (0x00cb)

- Re-asserts `CALLER == ADDRESS`.
- Constraint: `(A ^ (A>>8) ^ (b7 * 0x010101)) & 0xffffff == b4b5b6` (`S == T`).
- Burns a loop `N = b4` times (tunable gas), then `RETURN` (empty, success).

The inner loop count and the memory-expansion offset are the two gas knobs the
"intended" solver tunes to pass the routing trick and the outer window.

## Why brute-forcing K wins

The author fixed the flag, picked `K`, and set
`CONST = keccak256(K) XOR flag[0:32]`. Inverting is trivial: for each of the 65 536
possible `K`, compute `keccak256(K) XOR CONST` and test for the `nite{` prefix.
Exactly one `K` (`0x0fe4`) produces printable `nite{...}`. The 33rd byte check
(`keccak256(h1)[0] ^ 0xcd == '}'`) confirms it.

```
K = 0x0fe4  ->  nite{b0ul3vard_0f_br0k3n_0pc0de5}
```

## The full-transaction solve (not required for the flag)

If the scoring wanted the actual transaction rather than the string, you'd still need:

```
calldata = b0 b1 | 0f e4 | b4 b5 b6 b7
 routing : (A ^ gasDelta ^ 0x1ce0) & 0xffff == 0x0048
 inner   : (A ^ (A>>8) ^ (b7*0x010101)) & 0xffffff == b4b5b6
 window  : H=b0b1 < gas_after_inner <= H+15   (inner burns ~b4 iters)
 gaslimit: tuned so outer remaining lands in that window
```

That requires a local Osaka EVM (`evm`/`geth`) to measure real gas costs. niteCTF
accepted the flag string, so this was left unsolved — noted here as the harder path.
