# The Gardens of Babylon II (niteCTF 2026, rev)

**Status: solved.** Flag: `nite{1_r34d_4_t0ngu3_th4t_d13d_w1th_m3}`

> last year the dahaka devoured everyone who came after him, all but one. a kinder man would have let the dead lie.
> `ncat --ssl thegardensofbabylonii.challsa.nitectf.com 1337`

## The service

```
PRACTICE <seed>      firmware (hex) for a practice seed, unlimited
CHECK <seed> <key>   check a practice key -> OK / NO
RUN                  6 fresh instances, 20 s each; solve all for the flag
```

Each instance is firmware for the same "N26-Z" machine. The instruction encoding is re-randomised per instance.
The firmware prints `N26-Z READY\nKEY? `, reads 32 key bytes, and prints `WELCOME` or `DENIED`.

Part I (niteCTF 2025, `Cryptonite-MIT/nitectf-2025/rev/the_gardens_of_babylon`) is an unrelated x86 VM. It was no help.

## The machine

The firmware is a raw MSB-first bitstream, starting at bit 0 and zero-padded to a byte at the end.

- **Opcodes** are a random prefix-free code per instance, 3–6 bits per codeword.
- **Operand widths are fixed** per opcode: registers are 3 bits (8 registers), plus `imm8`, `imm6`, `imm64` or `t16`.
- **Per instance**, the codewords, register allocation, constants and key are all random. The ISA and the program's shape are fixed.

| Op | Operands | Semantics |
|---|---|---|
| PRINT | i8 | putchar |
| HALT | – | stop |
| LDI | r, i64 | r = imm |
| IN | r | r = getchar |
| OP2 | rA, rT | rA = (rA >> 8) \| (rT << 56), little-endian byte packing |
| STORE / LOAD | r, i8 | mem[i8] = r / r = mem[i8] |
| BR | r, t16 | if r != 0, jump to absolute bit offset t16 (DENIED) |
| MOV XOR OR ADD SUB MUL | r, r | rd = rd op rs |
| SHR ROL | r, i6 | rd = rd >> k / rotl(rd, k) |

Program shape:

```
17 x PRINT (banner)
4 x [ LDI rA,0 ; 8 x (IN rT ; OP2 rA,rT) ; STORE rA,[slot] ]     # 4 little-endian 64-bit key words
LDI acc,0
~150 insns: Feistel/ARX mixing of the 4 words through memory
            (x ^= x>>k via MOV/SHR/XOR, ROL, x op= C with ADD/SUB/XOR/MUL-odd, x ^= f(y))
4 x [ LDI t,C ; XOR x,t ; OR acc,x ]                              # each final word must equal C
BR acc, DENIED ; PRINT "WELCOME\n" ; HALT ; PRINT "DENIED\n" ; HALT
```

## How the encoding was recovered

1. **PRINT.** The banner is 17 consecutive PRINTs at bit 0, so `code + imm8` decodes the known text. This gives the PRINT codeword and its width (`findfmt.py`).
2. **WELCOME, DENIED and HALT.** These are PRINT runs at the end of the program. The 3–6 bits between them are HALT.
3. **The branch.** The DENIED bit offset appears exactly once, as a 16-bit field ending right where WELCOME starts. That is `BR acc, t16` (`branch.py`, 16 of 16 seeds).
4. **The read phase.** `LDI` code+reg is followed by 64 zero bits, then 8 identical units of `IN rT ; OP2 rA, rT`, then `STORE rA, imm8`.
   - The register inside the unit matching the LDI register pins the split.
   - Zero registers (`r0`) make the head length ambiguous. So every LDI-length × unit-split option is enumerated, and kept only if all 4 blocks plus `LDI acc` decode exactly (`n26.read_phase_candidates`).
5. **The dense region.** A beam search invents the missing codewords (`n26.beam`).
   - Exactly 6 `[r,r]` ops, 2 `[r,i6]` ops and 1 LOAD.
   - States are scored on data flow: registers defined before use, every LDI constant consumed by the next op, LOADs only from stored slots, no IN/PRINT/HALT mid-check.
   - The parse must land exactly on the BR.
   - The correct parse has zero penalty.
6. **Roles.** Assigned from structure (`n26.roles_heuristic`):
   - OR writes the accumulator.
   - The `t=x ; t>>=k ; x^=t` template gives MOV, SHR and XOR.
   - The other imm6 op is ROL.
   - The op whose constants are always odd is MUL.
   - The last two `[r,r]` ops are ADD and SUB, tried both ways.
   - The global choices (SHR not SHL, ROL not ROR, little-endian packing) were fixed once by printable keys plus `CHECK`.
7. **Solving.** The check is lifted to an SSA graph over the 4 key words and inverted by a whole-graph fixpoint:
   - forward evaluation, plus backward inversion of XOR/ADD/SUB/MUL-by-odd/ROL;
   - closed-form inverse of `x ^ (x >> k)`.
   - Constraints: every value OR'd into the accumulator must be 0.
   - The key is accepted only if it is printable and a concrete re-run leaves `acc == 0`.

## Results

- `bench.py`: 300/300 fresh practice seeds verified `OK` by the server's `CHECK`; worst solve time 0.33 s.
- `RUN`: 6/6 rounds `OK`, about 0.1 s each, then the flag (`solve/run_transcript.txt`).

## Reproduce

Everything runs on ipanlinux (plain Python 3; no z3 needed):

```bash
cd "nitectf/gardens-of-babylon II/solve"
ssh ipanlinux 'mkdir -p ~/gob2' && scp *.py ipanlinux:gob2/

# one practice instance end to end, checked by the server
ssh ipanlinux 'cd ~/gob2 && python3 -I collect.py 3 4 && python3 -I n26.py fw/3.hex'
ssh ipanlinux 'cd ~/gob2 && python3 -I check.py 3 "n26{_rshe44fwe0jbs10hccyv9r6pct}"'      # -> OK

# reliability: solve + CHECK a range of fresh seeds
ssh ipanlinux 'cd ~/gob2 && python3 -I bench.py 1000 1300'                                  # -> OK 300 FAIL 0

# the real thing
ssh ipanlinux 'cd ~/gob2 && python3 -I run.py'                                              # -> FLAG nite{...}
```

The exploration scripts are kept for reference: `walk.py`, `tryops.py`, `beam.py`, `roles.py`, `emu.py`, `blocks*.py` and `boot*.py`.
The final solver is `n26.py` alone.
