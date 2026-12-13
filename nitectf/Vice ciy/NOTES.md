# Vice City (niteCTF) — Windows memory-forensics quiz — STATUS: 7/11, Q8 blocked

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

## Q8 — BLOCKED (verbatim)
> "That driver is validly vendor-signed and is not on any blocklist, so where it lives is not
> evidence. It creates exactly one device object; no plugin prints it. Give the kernel virtual
> address of that DEVICE_OBJECT and the kernel virtual address of its security descriptor,
> separated by an underscore."

### Ground truth (confirmed 6 independent ways)
```
Device object (BiosToolCommonDriver): 0x9387c9217e10   (canonical 0xffff9387c9217e10)
  - drv.DeviceObject of \Driver\BiosToolCommonDriver (driver obj 0x9387c9826e20)
  - symlinkscan: \??\BiosToolCommonDriver -> \Device\BiosToolCommonDriver (symlink obj 0xdf0baddde670)
  - malware opens \\.\BiosToolCommonDriver (string in amdfwtk)
  - raw grep of driver pointer 0xffff9387c9826e20: exactly 3 hits, only ONE is a device
    (Type=0x0003 Size=0x0150), at phys 1038073360. NextDevice=0, AttachedDevice=0. One device.
Device OBJECT_HEADER = body-0x30 = 0x9387c9217de0 ; SecurityDescriptor field at header+0x28
  = 0x9387c9217e08  →  value 0x0  (null)   [verified vol3 kernel-layer read AND raw physical dd]
```
Validation of the SD-offset method: normal devices (0x9387c2741cf0, 0x9387c2752cf0) read
non-null SD 0xffffdf0ba63c3260 via the SAME code path — so the offset is right and BiosTool's 0 is real.
Most device objects system-wide have SD=0 (default); only some carry an explicit SD.

### Driver RE (BiosToolCommonDriver.sys, from out/)
- Imports incl. `IoCreateDevice`, `ObOpenObjectByPointer`, `ZwSetSecurityObject`,
  `RtlCreateSecurityDescriptor`, `RtlSetDaclSecurityDescriptor`, `RtlAddAccessAllowedAce`,
  `RtlAbsoluteToSelfRelativeSD`, `SeCaptureSecurityDescriptor`. PDB `BiosToolCommonDriver.pdb`,
  internal name "affdriver". `.data` holds a hand-built self-relative SD (`01 00 04 94 ...`
  Control 0x9404) with SIDs WD/BA/SY/IU/RC/AU/NU, at RVA 0x5010 → kernel VA 0xfffff801241a5010
  (module base 0xfffff801241a0000, from windows.modules).
- DriverEntry flow (disasm): `IoCreateDevice` (0x1400071d1) → subfn 0x140007230 which, GATED by
  `test al,0x2` on a flags struct, does `ObOpenObjectByPointer(device, IoDeviceObjectType)` →
  `ZwSetSecurityObject(handle, info, SD=[struct+8])` → `ZwClose`. I.e. the driver CAN set its
  DACL on the device object itself, conditionally. The live device SD is 0 → gate not taken for
  this device, or SD nulled post-creation by the exploit.

### Q8 attempts — ALL REJECTED (do NOT resubmit these)
```
0x9387c9217e10_0x0        0xffff9387c9217e10_0x0        0x9387c9217e10_0        9387c9217e10_0
0x9387c9217e10_0x9387c9217e08 (SD field addr)   0xffff9387c9217e10_0xffff9387c9217e08
0x9387c9217de0_0x0 (header as device)
0x9387c9217e10_0xffffdf0ba63c3260   0x9387c9217e10_0xdf0ba63c3260   (default device SD)
0x9387c9217e10_0xffffdf0ba62e1c60   0x9387c9217e10_0xdf0ba62e1c60   (symlink obj SD)
0xffffdf0baddde670_0xffffdf0ba62e1c60   0xdf0baddde670_0xdf0ba62e1c60  (symlink obj + its SD)
0x9387c9217e10_0xf801241a5010   0x9387c9217e10_0xfffff801241a5010  (driver .data SD template)
0xfffff801241a5010_0x9387c9217e10
```

### Best remaining hypothesis (untested)
A SECOND, truly-hidden device object (the "no plugin prints it" phrasing) created/unlinked by
the exploit, with a spoofed/null DriverObject (so the driver-pointer grep misses it), carrying
the non-null SD. Next step: scan the ENTIRE raw image for device-object signatures
(Type=0x0003, Size=0x0150, canonical kernel ptr at body+8), read each one's NAME_INFO + SD
header field, and find a BiosTool-named or anomalous device with a non-null SD.
Alternative risk: the expected SD representation is something I haven't modeled and scanning won't fix it.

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
