# Pines — OSINT geolocation findings

## Asset
- Source: clipboard paste `2026-12-11_23-23-46.tiff` → `pines.png` (4096x2048).
- **Equirectangular 2:1 panorama** = Google Street View / Maps photosphere.
- Watermark (enhanced sky crops): tiled **"© 2026 Google"** = copyright year at
  download time, NOT capture date. Does not prove official car coverage
  (contributor panos carry it too).
- Clipboard paste stripped EXIF/XMP/GPano. PNG XMP is only sips' Adobe-core tag.
  **No pano ID, no coords in this file.**

## Visual read (full 360 horizon scan, native res)
- BEHIND/left: mature native eucalypt forest, open floor, leaf litter, bracken,
  one cut stump.
- AHEAD/right: Pinus radiata plantation (row-planted) + bright-green self-seeded
  pine wildlings colonising the cleared verge.
- Road: white/grey sandy-gravel unsealed forestry road, at a junction
  (pine on one side, native eucalypt on the other).
- Dry conditions, high sun, thin cirrus.
- **No signs, posts, powerlines, fences, buildings, or any text anywhere.**

## Geolocation
- Softwood plantation abutting native eucalypt on bright white/grey sand.
- Candidate regions: SW Western Australia (white sand, jarrah/marri — best fit),
  or SE Australia plantation forests (Victoria / NSW / SA Green Triangle).
- Region-level only. No pixel anchor to pin a point.

## Sun/shadow (advisor-corrected)
- Pano centre = vehicle heading (road ahead at centre, road behind at both edges).
- Sun ~20° left of heading, ~60° elevation. Date/time unknown → only says
  heading is northward ±60°. Use to REJECT candidates, not to find. Not worth
  the sun-maths in plan.txt.

## Blockers (need from user)
1. **Original challenge file** (not the clipboard paste) saved into Pines/.
   May still carry XMP/GPano/pano-ID or appended data → possibly the whole solve.
   Then: `exiftool -a -G1`, `strings`, `binwalk`.
2. **Prompt text + flag format** — is the answer coords (what precision?),
   a road/forest name, or a nearby landmark? Determines what "found" means.

## Next if no metadata
- Reproject 4–6 flat 90° views (ffmpeg v360=e:flat) for reverse image search
  (Google Lens / Yandex). Low hit rate on generic forest, but cheap.
- Manual Street View sweep of unsealed roads at radiata/native boundaries in the
  candidate region, using a plantation map, not memory.
