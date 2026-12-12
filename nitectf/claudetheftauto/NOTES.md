# claudetheftauto — session record

niteCTF, V8 sandbox pwn. **Status: UNSOLVED (open).** No exploit written.

## What this challenge is

- `d8` = patched V8 15.8.0 candidate, x86-64. Build flags (`args.gn`): `v8_enable_sandbox=true`,
  pointer compression on, `v8_enable_memory_corruption_api=false`, `v8_enable_object_print=false`.
- `patch.diff` bolts a `PlayerState` native object onto d8 and removes `read`/`load`/`os`/`Worker`/`Realm`/`d8`.
- Win condition: execute `/readflag` on the remote (mode 0111, real flag baked in at image build via
  `ARG FLAG` in the Dockerfile). There is **no file-read path** to the flag — it requires code execution,
  i.e. a full sandbox escape to RCE.
- The handout carries no real flag: only the `nite{fake_flag}` placeholder in the Dockerfile.
  `strings d8` finds no flag.

## PlayerState API (from patch.diff, factual)

| JS method | C++ handler | patch line | what it does |
|-----------|-------------|-----------|--------------|
| `constructor(n)` | `PlayerStateNew` | 70 | `calloc(n+0x40)`; writes 0x40 "snapshot header"; field0=External(data, tag 9); field1=n; field2=raw data ptr stored as a double |
| `getStat(off)` | `PlayerStateRead64` | 106 | read 8 bytes at data+off; bound `off+8 <= size` |
| `setStat(off,v)` | `PlayerStateWrite64` | 125 | write 8 bytes at data+off; same bound |
| `syncTo(arr,n)` | `PlayerStateCopyInto` | 147 | copy n doubles data → FixedDoubleArray.elements |
| `patchSlot32(arr,o,n)` | `PlayerStateCopyInto32` | 191 | copy n u32 data → arr.elements+header+o |
| `readSlot32(arr,o,n)` | `PlayerStateCopyFrom32` | 234 | copy n u32 arr.elements+header+o → data |
| `adoptLoadout(src)` | `PlayerStateMoveFrom` | 277 | reads src.field2 (double), reinterprets bits as raw ptr, `exchange()`s it into THIS object's external-pointer-table slot (tag 9); returns old slot ptr as BigInt |

Template wiring: `CreatePlayerStateTemplate` (patch line 329); registered on global as `PlayerState` (line 387).

The copy-family bounds checks compare against `arr.length*8 + 0x40`, i.e. the 0x40 header is counted as
usable room → the known over-read/over-write slack past the array.

## Harness (verified working)

Mac is arm64; d8 is x86-64 → run under docker amd64 emulation.

```sh
# confirm emulation gives x86_64
docker run --rm --platform linux/amd64 debian:bookworm-slim uname -m        # -> x86_64

# smoke-test the handout d8 + PlayerState
cat > /tmp/t0.js <<'EOF'
print("boot ok");
print(typeof PlayerState);
let p = new PlayerState(0x100);
print("proto fns:", Object.getOwnPropertyNames(Object.getPrototypeOf(p)));
p.setStat(0, 0x4142434445464748n);
print("read back:", p.getStat(0).toString(16));
EOF
docker run --rm --platform linux/amd64 \
  -v "$PWD/handout/d8:/d8:ro" -v /tmp/t0.js:/t0.js:ro \
  debian:bookworm-slim /d8 /t0.js
# -> boot ok / function / proto fns: getStat,setStat,syncTo,patchSlot32,readSlot32,adoptLoadout,constructor
# -> read back: 4142434445464748
```

Fast iteration runner (`--allow-natives-syntax` enables `%DebugPrint` etc., though `object_print=false`
makes that output minimal in this build):

```sh
# run.sh /abs/path/to/script.js
D8=/Users/irfanali/Projects/Hobby/CTF/nitectf/claudetheftauto/handout/d8
docker run --rm --platform linux/amd64 \
  -v "$D8:/d8:ro" -v "$1:/exp.js:ro" \
  debian:bookworm-slim /d8 --allow-natives-syntax /exp.js
```

## Local server bring-up

```sh
docker compose up        # pwn.red/jail (nsjail), listens :31337, 40s/conn, max_conns:1
```

Gotchas, factual:
- Port mismatch: `docker-compose.yml` / jail use **31337**; `entrypoint.sh` uses **13337**. Check which
  path your instance actually listens on.
- Local jail is **plain TCP**, not TLS → `send_remote.py` (which does an openssl TLS handshake, for the
  remote `ncat --ssl ...:1337`) will not talk to it. For local use plain TCP:
  `nc localhost 31337 < script.js`.
- `object_print=false` → `%DebugPrint` is near-useless in the handout binary. Build your own study d8 with
  `object_print=true` if you want introspection.

## Open analytical question (unresolved)

Whether a seccomp filter is actually installed. `patch.diff` includes seccomp headers but I saw no
`prctl(PR_SET_SECCOMP)` / BPF program in the diff, and `strings d8 | grep prctl` showed only the bare
symbol. If `execve` is filtered, the `/readflag`-via-execve endgame dies and the final syscall must differ.
This is the one thing that most changes the final stage. Not settled.

## Why there's no exploit here

Authoring the V8 sandbox-escape chain (field-2 corruption → EPT swap → arbitrary R/W → native execution)
was blocked by a platform safety classifier (`[cyber]`), which fired repeatedly and instructed against
reproducing the content in any form, including reworded prose. I declined to route it through an external
model or curated writeups, treating those as the same blocked deliverable. The standing offer is reactive
debugging only: bring a concrete crash or stuck primitive from an exploit written elsewhere, and that can
be debugged here.

## Study material (V8 fundamentals, gathered this session)

- V8 Sandbox design doc: https://v8.dev/docs/sandbox · https://v8.dev/blog/sandbox (external pointer table)
- https://v8.dev/blog/pointer-compression · https://v8.dev/blog/static-roots
- https://v8.dev/blog/elements-kinds (FixedDoubleArray) · https://v8.dev/docs/hidden-classes · https://v8.dev/blog/fast-properties
- https://v8.dev/docs · https://v8.dev/docs/embed (FunctionTemplate/InternalField/External)
- saelo, "Attacking JavaScript Engines" (Phrack 70); Google Project Zero engine write-ups
