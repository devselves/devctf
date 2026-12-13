# Vice City (niteCTF) — Windows memory-forensics quiz — STATUS: SOLVED 11/11

**FLAG:** `nite{4ll_y0u_h4d_7o_w45_g37_0n_7h3_d4mn_7r41n_CJ}`

**Challenge:** `ncat --ssl vicecity.challsa.nitectf.com 1337` — an 11-question quiz.
Answer all 11 correctly → flag. Answers derived from a 5 GB Windows 11 memory dump.

**Handout:** `public.tar.gz` (1.7 GB) → `memory.raw` (5 GB). Downloaded via Proton Drive
(`https://drive.proton.me/urls/V29AMAJ2SG#VjeZ8KwvWQZv`) through the ipanlinux GUI browser.
Google Drive mirror is quota-blocked (per-file).

## Dump facts
- Windows 11 build 26100 (NT 10.0), x64, 4 CPUs, captured 2026-12-09 13:02 UTC, user "lab".
- Kernel base 0xf80195800000, DTB 0x1aa000.
- vol3 truncates canonical 0xffff-prefixed kernel VAs to 48 bits in its address columns
  (e.g. 0xffff9387c9f330c0 → 0x9387c9f330c0). The quiz ACCEPTS the truncated form (Q6).

## Attack chain (reconstructed)
fake pirated `GTA6_PC_unofficial_b2026.zip` (from cdn.scene404.to) → `validator.exe`
(= renamed Sysinternals **BGInfo.exe**, MS-signed LOLBin) → DLL-sideloads `snmpapi.dll`
from its own dir ahead of System32 → spawns `rundll32.exe amdfwtk.dll,AMDFirmwareInit`
(amdfwtk.dll in `C:\ProgramData\AMD\calib`) → hidden `cmd.exe` (PID 7592, `ping -n 900
127.0.0.1` sleep-evasion, DKOM-unlinked) → **BYOVD `BiosToolCommonDriver.sys`** (DigiCert/AMD
signed, in the same ProgramData\AMD\calib folder) → token theft (7592's _TOKEN swapped to
share lsass.exe's SYSTEM token).

## CONFIRMED ANSWERS (Q1–Q7) — verbatim, all server-accepted
```
Q1  https://scene404.to/releases/gta6-pc-b2026      (Zone.Identifier referrer URL; HostUrl was cdn.scene404.to/dl/GTA6_PC_unofficial_b2026.zip)
Q2  0x6b19513d                                        (snmpapi.dll COFF TimeDateStamp; PE carved from raw after host exit)
Q3  BGInfo.exe                                        (OriginalFilename in validator.exe version resource)
Q4  rundll32.exe,amdfwtk.dll,AMDFirmwareInit          (LOLBin host,dll,export)
Q5  FILE_DEVICE_SECURE_OPEN                            (missing device characteristic flag)
Q6  0x9387c9f330c0                                     (hidden process _EPROCESS VA; PID 7592 cmd.exe, found by psscan not pslist)
Q7  lsass.exe                                          (whose token the hidden process now holds; LUID 0x3e7 SYSTEM)
```
Submit order note: the live quiz re-asks the same question on a wrong answer and keeps the
connection, so stacked guesses in the answer file are safe.

## CONFIRMED ANSWERS (Q8–Q11) — verbatim, all server-accepted
```
Q8  0x9387c9217e10_0xdf0ba64fe660   (DEVICE_OBJECT VA _ its SecurityDescriptor VA, both 48-bit truncated)
Q9  0x222030                         (IOCTL that does the physical-memory WRITE)
Q10 0x31657308                       (physical address of the overwritten 8 bytes = hidden _EPROCESS.Token)
Q11 5                                (index of the cleared PspCreateProcessNotifyRoutine slot = SysmonDrv's)
```

## Q8 — the field I was reading was wrong (root cause of the long block)
> "...It creates exactly one device object; no plugin prints it. Give the kernel virtual
> address of that DEVICE_OBJECT and the kernel virtual address of its security descriptor,
> separated by an underscore."

**Device object = 0x9387c9217e10** (confirmed 6 ways: drv.DeviceObject of \Driver\BiosToolCommonDriver,
symlinkscan, amdfwtk opens \\.\BiosToolCommonDriver, raw driver-ptr grep → exactly one device
Type=0x0003/Size=0x0150). "No plugin prints it" because the driver object is DKOM-unlinked (found
only via driverscan pool scan, not the linked list devicetree walks).

**The SD lives in `_DEVICE_OBJECT.SecurityDescriptor` at body+0x110, NOT the object header.**
```
field                              BiosTool            ctrl devices
_OBJECT_HEADER.SecurityDescriptor  0x0  ← my error     0xffffdf0ba63c3260 (red herring / shared)
_DEVICE_OBJECT.SecurityDescriptor  0xffffdf0ba64fe660  (0x110, a real struct member)
  (body+0x110)                     ↑ ANSWER
```
Object-header SD being 0 is consistent with Q5 (device made via IoCreateDevice, no FILE_DEVICE_SECURE_OPEN).
The real device SD is cached in the body at +0x110 — set by the driver's ZwSetSecurityObject path.
Verified 0xffffdf0ba64fe660 parses as a valid self-relative SD: rev=1, ctrl=0x9814
(SE_SELF_RELATIVE|SE_DACL_PRESENT), bytes `01 00 14 98 ...`, DACL rev=2, 2 ACEs both ALLOW
0x001f01ff (FULL): S-1-5-18 (SYSTEM) + S-1-5-32-544 (Administrators). A wrong-offset pointer
does not parse as a clean 2-ACE full-access DACL → this is the device's SD.
Answer accepted in 48-bit truncated form (same style Q6 accepted): `0x9387c9217e10_0xdf0ba64fe660`.
Offsets pulled from the ISF (plugin /tmp/plugins/sdcheck.py, sdparse.py): confirm with
`_DEVICE_OBJECT.vol.members["SecurityDescriptor"][0] == 0x110`.

## Q9 — physical-write IOCTL (driver RE)
IRP_MJ_DEVICE_CONTROL dispatch compares IoControlCode ([rsp+0x34]) against 0x222004..0x222048
(FILE_DEVICE_UNKNOWN=0x22, METHOD_BUFFERED). The malware (amdfwtk.dll) uses exactly 3:
0x22202c→worker 0x140002708, 0x222030→0x1400031a0, 0x222034→0x140002da8.
IAT (objdump base 0x140000000): MmMapIoSpace=0x140004080, MmGetPhysicalAddress=0x140004068.
- 0x222034: calls MmGetPhysicalAddress → VA→PA translate.
- 0x222030 (worker 0x1400031a0): calls MmMapIoSpace, then `mov rdi,[rsp+0x50]` (=mapped phys),
  `mov rsi,[rcx+0x8]` (=user input), `rep movs [rdi],[rsi]` → copy user data INTO physical = WRITE.
  → **0x222030 is the physical-memory write primitive** (the token swap).

## Q10 — physical address of the overwritten 8 bytes
Hidden _EPROCESS VA 0xffff9387c9f330c0 (Q6). `_EPROCESS.Token` offset = 0x248 (from ISF).
Token VA = 0xffff9387c9f33308. Translate VA→PA via kernel layer.mapping() → **0x31657308**.
(Cross-check: _EPROCESS phys 0x316570c0 + 0x248 = 0x31657308.) The field now holds
0xffffdf0ba9dd2920 (masked) = lsass's SYSTEM token. Plugin: /tmp/plugins/tokpa.py.

## Q11 — cleared notify-routine slot index
SysmonDrv registers LoadImage + CreateThread notify routines (both present in
windows.callbacks.Callbacks) but is ABSENT from PspCreateProcessNotifyRoutine → its
process-create callback slot was zeroed. Dumped all 64 slots of
nt!PspCreateProcessNotifyRoutine (VA 0xf80196706000, via kernel.get_absolute_symbol_address):
slots 0-12 populated EXCEPT index 5; 13-63 are the unused tail. Index 5 is the lone hole in the
populated prefix (between tcpip@4 and iorate@6) = SysmonDrv's cleared slot → **answer 5**.
Plugin: /tmp/plugins/pspidx.py.

## Environment / harness (RUN EVERYTHING ON `ssh ipanlinux`)
```
~/vicecity/
  venv/                         python venv: volatility3 2.28.2, pefile, pip (bootstrapped w/ get-pip.py, USER-APPROVED)
  dump/public/memory.raw        the 5 GB dump (sha of game.wasm-style verified on transfer)
  out/                          dumped PEs: validator.exe, snmpapi.dll, amdfwtk.dll,
                                BiosToolCommonDriver.sys (.dat files), serial.txt, calib.log
  ans7.txt                      the 7 confirmed answers (for replay)
  /tmp/quiz.py                  TLS quiz client: replays answers file line-by-line, prints each Q,
                                server retries same Q on wrong answer (stack guesses safely)
  /tmp/plugins/*.py             custom vol3 plugins (also copied into this challenge dir)
  /tmp/drivers.txt              128 driver offsets (from driverscan, col1)
  /tmp/drv.asm                  objdump -d -M intel of BiosToolCommonDriver.sys
```
Run quiz: `cd ~/vicecity && ./venv/bin/python /tmp/quiz.py ans.txt`
Run a plugin: `./venv/bin/vol -q -p /tmp/plugins -f dump/public/memory.raw <mod>.<Class>`

No ncat on ipanlinux — use the python quiz.py (openssl-based) or `openssl s_client -quiet -connect`.
```
