# Brick by Brick — Findings

**Category:** OSINT / geolocation (niteCTF 2026, `https://osint.nitectf.com`)
**Status:** UNSOLVED. Two guesses submitted, both missed. Current lead is Calle (Jirón) José Olaya,
block 4, Palpa, Ica, Peru. The lead came from the user and has **not** been confirmed against
Street View; the pin placed on it missed.

## How the challenge works

The site is a GeoGuessr-style page: a 360° panorama rendered with pannellum, a Leaflet map with
OpenFreeMap tiles for the guess, and a "Submit Guess" button. It needs a CTFd access token to log in.

`challs.json` (served only to a logged-in session, copied from DevTools) lists four challenges.
This one's entry:

```json
"Brick by Brick": {
    "id": "brick-by-brick",
    "panoType": "equirectangular",
    "pano": "../challs/chall2.jpg",
    "radius": 250
}
```

- `radius: 250` is presumably the pass distance, probably 250 m, which needs street-level accuracy.
  The unit is unconfirmed because `chall.js` hasn't been read.
- There is **no `northOffset`** (Cloud Atlas has one, `202`). pannellum therefore treats the image
  centre as north, so the in-page compass carries no real heading information.
- `chall2.jpg` is the only JPEG; the other three panoramas are PNGs.

The guess goes to `POST /brick-by-brick/submit` (sent from `chall.js:245`):

| Part | Value |
|---|---|
| Request body | JSON, 38 bytes (the coordinates; the exact body was not captured) |
| `X-Token` header | base64 of `nite-<float>`, e.g. `nite-14570.84…`; looks like an anti-bot value (probably ms since page load) |
| Response | `200`, `text/html`, **37 bytes** |
| Miss message | `Uh oh! That's not the right location.` (exactly 37 characters) |

Since the miss text is exactly 37 bytes, a 37-byte response means a miss.

## Access: how the files were obtained

Automated access was abandoned. `curl` with a plain User-Agent gets `Automated tools go away!`. A
scripted CTFd-token login was also blocked, and the user said not to log in. Everything
past the public pages was taken by hand from the user's logged-in browser:

1. DevTools → Network → `challs.json` → Response tab (body above).
2. Opened `https://osint.nitectf.com/challs/chall2.jpg`, used Save Image As, and saved it as
   `chall2.jpg` in this folder. It has to be saved as a file, not screenshotted, to keep any metadata.

Public recon that did work, without login:

```bash
SITE=https://osint.nitectf.com
curl -sS -D - -o /dev/null "$SITE/"                    # 200, Vercel, strict CSP (pannellum, openfreemap)
curl -sS "$SITE/js/main.js?v=20261210-1" | head -40     # login flow: POST /api/session {token}, GET /challs.json
curl -sS -i "$SITE/challs.json" | head -3               # 302 -> /   (needs a session)
```

## Step 1 — panorama forensics (dead end: metadata stripped)

```bash
bash analyze.sh        # steps 1-2 below; also writes crops/ and views/
```

Key output:

```
chall2.jpg: JPEG image data, JFIF standard 1.01, ..., progressive, precision 8, 8192x4096, components 3
[JFIF]          JFIFVersion                     : 1.01
[Composite]     ImageSize                       : 8192x4096
size=4275993 last_EOI=4275991 trailing_bytes=0
APPn/COM markers in header: ['0xe0']
```

- There is no EXIF, no GPS, no XMP and no comment; only the JFIF segment remains, and there are no
  bytes after the end-of-image marker. The file was re-encoded on purpose.
- 8192×4096 matches a Google Street View panorama stitched at zoom level 4.

## Step 2 — reading the image

`analyze.sh` step 3 crops the regions that carry text out of the full-resolution pano into
`crops/`. Step 4 renders flat perspective views into `views/` with
`ffmpeg -vf v360=input=e:output=flat:...`.

| Crop | Read | Meaning |
|---|---|---|
| `crops/meter_beige.png`, `crops/grayhouse.png` | `© 2020 Google` (faint) ×2 | **Google Street View imagery**, so the spot exists on Google Maps. The year is only legible when upscaled; at native size (`crops/wm_native.png`) it can't be read. |
| `crops/num480.png`, `crops/meter_orange.png` | `480` on the orange house and on its meter box | House number |
| `crops/meter_beige.png`, `crops/rightplate.png` | `481` (the plate first looked like `461`) | House number across the street |
| `crops/truck.png` | Blue pickup lettered `SARITA`, Peru flag behind | Peru confirmed. `SARITA` is a common truck name, so it only helps confirm a candidate. |
| `crops/tower.png` | Red/white lattice telecom tower ahead, pole tagged `144` | Confirmation detail |
| `crops/farleft.png`, `crops/back_end.png` | Behind: vacant lot, white house with arched openings and a small figure on its roof, high bare ridge | Confirmation detail |
| `views/house480.jpg` | `BIENVENIDO` doormat | Spanish-speaking |

Geometry: `480` and `481` face each other across the street the camera stands on (their facades sit
at ±90° of yaw), so the camera is on the 4th block (`4xx`) of that street. The scene is arid coastal
desert: bare hills, old adobe next to new brick, a flat grey sky.

The electricity meter supply numbers are household accounts and were not looked up.

## Step 3 — the location lead and the pin

The user supplied **"Palpa, Peru — Jirón José Olaya, block 4"** (source not recorded). It was checked
against OpenStreetMap:

```bash
bash fetch_osm.sh                       # Nominatim + Overpass -> osm/*.json
python3 -I osm_grid.py osm/streets.json # street grid + covering pin
```

```
Plaza de armas de Palpa, 9 de Marzo, Palpa, Ica, 11331, Perú	-14.5337052	-75.1852169
Calle José Olaya, Paraiso, Palpa, Ica, 11331, Perú	-14.5369258	-75.1849588	way	229135947
-14.5378042,-75.1859842      # way 229135947, SW end
-14.5360156,-75.1839618      # NE end (294 m long, bearing ~47°)
ok via https://maps.mail.ru/osm/tools/overpass/api/interpreter: 82 ways

== José Olaya: mapped u=[-370,-75], v=278
  Avenida Miguel Grau        crosses at u= -267.2
  Calle Perú                 crosses at u= -195.4
  Calle Francisco Piccone    crosses at u=  -75.2
  Calle Ica                  crosses at u=   15.2
  Calle Simón Bolivar        crosses at u=  218.1

== pin: José Olaya x Calle Perú = -14.53675, -75.18478
  A: numbering from Simón Bolívar    block u=[  -267,  -195]  farthest from pin   72 m
  B: numbering from Calle Ica        block u=[  -370,  -267]  farthest from pin  174 m
  C: numbering from the west end     block u=[   -75,    15]  farthest from pin  211 m
```

(u = metres north-east along the grid from the plaza, v = metres south-east.)

- José Olaya lies about 280 m south-east of the plaza, parallel to José Tijero, Universo and Libertad.
  From Plazuela Bolognesi, follow Francisco Piccone south-east past Universo and Libertad; the next
  street is José Olaya.
- It isn't known which end block 1 starts from, so a pin at the José Olaya × Calle Perú corner
  covers all three readings of "block 4" within 250 m. The worst case is 211 m.
- A second Palpa exists in Huaral (Lima region). It has an *I.E. José Olaya* school, not this
  street, so it isn't the target.

## Guesses submitted

| # | Where | Result |
|---|---|---|
| 1 | Peruvian Amazon, south of Iquitos (before any analysis) | Miss: `Uh oh! That's not the right location.` |
| 2 | Intended pin: José Olaya × Calle Perú, Palpa (`-14.53675, -75.18478`); the actual request body wasn't captured | Miss: 37-byte response, the length of the miss message |

## Mistakes and dead ends

- **Compass reading:** an early read had the view facing east. That doesn't hold, because this
  challenge has no `northOffset`.
- **Lima-area shortlist** (Carabayllo, Huachipa, Chosica, Cieneguilla): wrong. Palpa is in Ica,
  about 400 km south of Lima.
- **`2.png`:** a Natural Earth map tile from the guess map, not the panorama. It's junk.
- **Map style JSON:** the OpenFreeMap style for the guess map, with nothing about the answer in it.
- **zsh gotcha:** in an interactive zsh loop, `"$p:h_fov"` is read as the `:h` (dirname) modifier
  and breaks the ffmpeg filter string. Use `${p}`; `analyze.sh` runs under bash.
- **Overpass:** the main endpoints return `at capacity`. `fetch_osm.sh` falls through to the
  mail.ru mirror.
- **Scripted login:** don't. The site rejects bots, and the user said no login.

## Open questions / next steps

1. **Check the José Olaya lead in Street View.** In Google Maps, search
   `Jirón José Olaya, Palpa, Ica`, drop the Street View person on the street, and walk it until
   `480` and `481` face each other, with the vacant lot and the white arched house behind the `480`
   side and the lattice tower ahead. If it matches, submit the exact `@lat,lng` from the URL. If no
   block matches, the lead is wrong; go back to the clues and search other Palpa streets, or other
   coastal valley towns.
2. **Capture guess 2's request body** (DevTools → the submit request → Payload) to see where the pin
   actually landed and whether it's lat/lng or lng/lat.
3. **Read `chall.js`** (save it here) to confirm what `radius` is used for and its unit, and how
   the response is handled.
4. **Find out where "José Olaya, block 4" came from.** If it came from an AI answer or Lens, it's
   only a hint until Street View confirms it.

## Files

| File | What |
|---|---|
| `plan.txt` | Original pointers (site, pannellum) |
| `chall2.jpg` | The panorama (8192×4096, saved from the browser) |
| `analyze.sh` | Metadata/trailer checks, text crops → `crops/`, flat views → `views/` |
| `fetch_osm.sh` | OSM lookups → `osm/` |
| `osm_grid.py` | Street grid, José Olaya crossings, covering pin |
| `crops/`, `views/`, `osm/` | Generated output (rebuild with the scripts) |
| `2.png` | Stray map tile, safe to delete |
