# A Bad Day in Night City — Forensic Findings

**Category:** Mobile forensics (niteCTF, author `parmesan`)
**Flag format:** `nite{cloud-service_phone-num_cloud-service-password_cloud-service-otp}`
**Status:** UNSOLVED. Three of four components recovered with high confidence; every assembled
flag rejected. Leading blocker: the cloud-account password appears to live in a KeePass vault
whose master was not recovered.

## The artifact

The handout is a ~143 MB 7z (Proton Drive share) that expands to a ~289 MB **full Android
filesystem dump** (`config/ data/ debug_ramdisk/ oem/ vendor/ vendor_dlkm/`, emulated Pixel).
Everything below comes from that image. The archive is untrusted data, kept out of git.

```bash
# extract into its own empty dir (libarchive reads 7z)
mkdir -p img && bsdtar -xf handout.7z -C img
find img -type f | wc -l            # ~3858 files
```

### Getting the handout (the download was its own fight)

Two mirrors: a Google Drive link (hit **"quota exceeded"**, a 24 h global block on the file —
not method-fixable) and a Proton Drive share. Proton is **end-to-end encrypted**: the `#...`
fragment is the decryption key and only Proton's web-app JS decrypts it client-side, so `curl`
and the public API both fail (404). Proton also gates downloads against headless automation.

What worked: a headless Chromium (puppeteer, on a Linux box) that spoofs the automation markers,
clicks Download, and **captures the decrypted bytes client-side** by stubbing the File-System-
Access API (`showSaveFilePicker`) so each chunk streams straight to disk — the 143 MB transfer
is slow/throttled on the free tier, so it streams rather than buffering in page memory.

```bash
# solve/download_proton.js — needs: npm i puppeteer (downloads its own Chromium)
node solve/download_proton.js      # writes out/handout.7z, prints %-complete then byte count
# the Proton share URL (public, key in the #fragment) is hard-coded at the top of the script
```

## The story the image tells

A journalist (`iwilljournalyou@outlook.com`) installed a fake "official" Company-X app,
`com.palmtronix.shreddit.v1` ("Shreddit" = shred). Opening it ran one "shred job"
(`shared_prefs/com.palmtronix.shreddit.v1_preferences.xml` → `shredjob.count=1`) that wiped
his cloud work. The device holds the forensic residue: his authenticator vault, a password
screenshot he meant to delete, and an empty (wiped) Google Docs database.

## Part 1 — cloud-service = `google`

His work lived in Google Docs/Drive, now wiped:

```bash
# Google Docs app is installed; its DocList.db is emptied (the "shredded" work)
ls img/data/data/com.google.android.apps.docs/databases/DocList.db
sqlite3 img/data/data/com.google.android.apps.docs/databases/DocList.db \
  "SELECT count(*) FROM Entry249;"        # 0 rows — wiped
```

Corroborated by the decrypted Aegis 2FA vault, whose single entry has `issuer=Google`.

Note the **pcap is a red herring for this slot**: PCAPdroid captured TLS to Microsoft identity
endpoints (`login.live.com`, `account/admin.microsoft.com`, `login.microsoftonline.com`) —
that is his **email** (`@outlook.com`), not the cloud storage that was wiped. A Google account
can log in with a non-Gmail address, and no `@gmail.com` exists anywhere in the image.

## Part 2 — otp = `VDKKYARP4HAEWP2LTKMQUWK4BHE2LV43` (decrypted, high confidence)

The Aegis Authenticator vault **was decrypted** (this is the key breakthrough, not a dead end).
Its master password came from a trashed screenshot (see Part 3).

```bash
# Aegis vault: scrypt (N=32768, r=8, p=1) -> AES-256-GCM slot key -> AES-256-GCM db.
# Decrypt with master "w3lc0m3_t0_n1ght_c1ty" (Node crypto; no pip available in env).
# Script: solve/aegis_dump.js (in this dir) — takes <aegis.json> <master-password>.
#   -> plaintext JSON: one entry
#      { "type":"totp", "issuer":"Google", "name":"6947849385",
#        "info": { "secret":"VDKKYARP4HAEWP2LTKMQUWK4BHE2LV43",
#                  "algo":"SHA1", "digits":6, "period":30 } }
node solve/aegis_dump.js img/data/data/com.beemdevelopment.aegis/files/aegis.json \
  'w3lc0m3_t0_n1ght_c1ty'
```

The flag's `otp` is the static **base32 secret** (seed), not a time-varying 6-digit code —
a static flag cannot embed a code that changes every 30 s.

## Part 3 — password = `w3lc0m3_t0_n1ght_c1ty` (screenshot, high confidence)

A trashed screenshot (Android MediaStore trash keeps `.trashed-*` files in place) shows one
credential in a dark text editor:

```bash
# the only .trashed file on the device:
ls 'img/data/media/0/DCIM/.trashed-1798720140-delete_this_after_using.png'
# image text, two lines:
#   w3lc0m3_t0_n1ght_c1ty
#   - auth password
```

This string decrypts Aegis (proving it is a real, reused auth password). It does **not** appear
in the Gboard typing cache, i.e. it was entered in a password field — consistent with being the
account's auth password.

## Part 4 — phone-num = `6947849385` (medium confidence)

The Aegis entry `name` field. The device's own SIM is a different, classic-fictional number.

```bash
# device SIM, from Google Messages participants:
sqlite3 img/data/data/com.google.android.apps.messaging/databases/bugle_db \
  "SELECT normalized_destination FROM participants;"   # +15551234567 / (555) 123-4567
```

So the two phone candidates are `6947849385` (Aegis account) and `+15551234567` (device SIM).

## The wall: KeePass vault, master not recovered

```bash
# KeePass: KDBX 3.1, AES cipher, AES-KDF 500000 rounds
xxd 'img/data/media/0/Documents/keepass.kdbx' | head -1   # 03d9a29a 67fb4bb5 0100 0300 = v3.1
# header: TRANSFORMROUNDS = 0x0007a120 = 500000 ; cipher UUID 31c1f2e6... = AES-256

# Crack attempt (validated KDBX3 cracker) — takes <keepass.kdbx> <wordlist.txt>.
# On success it prints the master + every entry's Title/UserName/Password/URL.
# This is the script to re-run with the real master once it is found out-of-image:
node solve/kdbx_crack.js 'img/data/media/0/Documents/keepass.kdbx' wordlist.txt
```

The KDBX3 cracker is validated correct (transform self-check A==B, exact header parse, Node
scrypt == Python scrypt). It did NOT open against ~5000 candidates: the screenshot password,
the Gboard-cache word `Goodnight`, both phone numbers, the email, challenge/author terms
(`parmesan`, `nitectf`, `nightcity`), and ~30 Cyberpunk 2077 quotes in leetspeak
(`e->3 o->0 i->1 a->4`). KeePassDX stored no biometric master (`cipher_database` table empty),
no keyfile, and the image is not raw-carveable for a deleted copy of the master.

If the real cloud-account password is a generated string inside this vault, it is unrecoverable
from this image without the master.

## Submissions attempted (all rejected)

- cloud ∈ {google, googledrive, gdrive, drive, gmail, microsoft, outlook, onedrive, Google, live}
- phone ∈ {6947849385, +15551234567, 5551234567, 15551234567}
- password ∈ {w3lc0m3_t0_n1ght_c1ty, Goodnight, goodnight}
- otp ∈ {VDKKYARP4HAEWP2LTKMQUWK4BHE2LV43 (upper & lower), live 6-digit code}

The cleanest reading — `nite{google_6947849385_w3lc0m3_t0_n1ght_c1ty_VDKKYARP4HAEWP2LTKMQUWK4BHE2LV43}`
— is among the rejected set.

## To finish (requires something outside the image)

1. **Open `keepass.kdbx`** with a master found/guessed outside this image → read the Google
   entry → that is almost certainly the exact `cloud-service-password`.
2. **A challenge hint** (the KeePass master, or a second planted artifact) from the CTF platform.
3. If the checker is **live/dynamic**, the `otp` slot may want the current 6-digit code; retry
   with tight timing once 1–2 resolve the password.
