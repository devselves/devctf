# Gas Mirage — beginner walkthrough

**Flag:** `nite{b0ul3vard_0f_br0k3n_0pc0de5}`

You get 283 bytes of EVM bytecode. The story says: craft one transaction (its
calldata and gas limit) so a little machine runs, calls itself, reaches `STOP`, and
prints a flag in a log. It sounds like you must master EVM gas accounting. You don't.

## What EVM bytecode is

The EVM (Ethereum Virtual Machine) runs a stack machine. Each byte is an opcode:
`PUSH1 05` puts 5 on the stack, `ADD` pops two and pushes the sum, `CALLDATALOAD`
reads your input, `KECCAK256` hashes memory, `LOG0` emits a log event. A contract is
just a list of these.

## Step 1 — disassemble

Turn the hex back into readable opcodes:

```bash
cd solve
python3 -I disasm.py ../handout/bytecode.txt
```

You'll see the machine checks `CALLER == ADDRESS` (is it calling itself?), checks
your calldata is 8 bytes, does some gas math to pick where to jump, calls itself,
checks the leftover gas is in a narrow range, then builds a flag and `LOG0`s it.

## Step 2 — spot the shortcut

Read the part right before `LOG0` (around offset 0x8c–0xc6). It does, in plain terms:

```
K   = two bytes of your calldata (bytes 2 and 3)
h1  = keccak256(K)                       # hash
flag_first_32_bytes = h1 XOR <a fixed 32-byte constant baked into the code>
flag_last_byte      = keccak256(h1)[0] XOR 0xcd
emit flag
```

The flag is just `keccak256(K) XOR CONST`. Everything else in the machine — the gas
tricks, the self-call, the narrow gas window — only decides *whether you reach* this
line. It does **not** change what the flag says. The flag depends on `K` alone.

## Step 3 — brute force K

`K` is only 16 bits: 0 to 65535. Try them all, keep the one whose result starts with
`nite{`:

```bash
PYTHONPATH=. python3 brute.py
# K=0x0fe4 (4068)  ->  nite{b0ul3vard_0f_br0k3n_0pc0de5}
```

One hit. Done. No Ethereum node, no gas tuning, no Osaka fork.

## Why this works

The author chose the flag first, picked a secret `K`, and stored
`CONST = keccak256(K) XOR flag` in the code. XOR is reversible:
`keccak256(K) XOR CONST = flag`. Because `K` is tiny (16 bits), you just undo it by
trying every `K`.

## The lesson

When a reversing challenge hides a value behind a hash + XOR and the hash input is
small (here 16 bits), brute force the input instead of solving the surrounding
machinery. Separate "what gates the output" from "what the output is" — they're often
independent, and only the second one holds the flag.

(The `keccak.py` here is a from-scratch Keccak-256 so you need no crypto library;
run `python3 -I keccak.py` to see it pass the standard test vectors.)
