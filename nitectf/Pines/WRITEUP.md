# Pines (OSINT) — session record

**Status:** UNSOLVED / blocked. Challenge = find the place in a Google Street
View panorama. Blocked on: original (non-clipboard) challenge file + the prompt's
required answer format. No flag.

## What the asset is
- User pasted a clipboard screenshot: `2026-12-11_23-23-46.tiff`.
- It is a **4096x2048 equirectangular panorama** = Google Street View / Maps
  photosphere. Watermark reads **"© 2026 Google"** (copyright-at-download year,
  not capture date; also does not prove official car coverage — contributor
  panos carry it too).
- Clipboard paste strips EXIF/XMP/GPano: no pano-ID, no coordinates in this copy.

## Visual read
- Native eucalypt forest behind/left; Pinus radiata plantation + self-seeded pine
  wildlings ahead/right; white/grey sandy-gravel unsealed forestry road at a
  junction. Dry, high sun. **No signs/posts/powerlines/text anywhere.**
- Geo: softwood plantation against native eucalypt on bright white sand →
  SW Western Australia (best fit) or SE Australia plantation forests. Region only.

## Commands (copy-pasteable)

```bash
cd /Users/irfanali/Projects/Hobby/CTF/nitectf/Pines

# 1. Clipboard TIFF -> PNG (macOS sips)
sips -s format png \
  "/Users/irfanali/Library/Metadata/CoreSpotlight/PasteboardHistory/2026-12-11_23-23-46.tiff" \
  --out pines.png

# 2. Dimensions + metadata check (2:1 ratio => equirectangular pano)
identify pines.png
exiftool -a -G1 pines.png            # clipboard copy: nothing useful
strings -n 6 pines.png | grep -iE 'google|gpano|pano|lat|lng|gps|xmp'

# 3. Reveal faint sky watermark (gray text on near-white sky)
magick pines.png -crop 1400x600+2700+150 +repage \
  -colorspace Gray -contrast-stretch 0%x25% -resize 150% wm_right.png
#  -> reads "© 2026 Google"

# 4. Full 360 horizon scan: tile the horizon band, then montage
for i in 0 1 2 3 4 5 6 7; do
  x=$((i*512))
  magick pines.png -crop 560x620+${x}+680 +repage -contrast-stretch 1%x1% h_$i.png
done
magick montage h_0.png h_1.png h_2.png h_3.png h_4.png h_5.png h_6.png h_7.png \
  -tile 4x2 -geometry 400x+2+2 horizon_montage.png
```

## GOTCHA (cost me a regen)
`sips -c <H> <W> file.png` **with no `--out` crops the file IN PLACE** and
destroys it. A loop of these shredded `pines.png` down to 400x400. Always pass
`--out`, or use `magick`. Recovery: re-run step 1 from the untouched source TIFF.

## Next steps if resumed
1. Get the ORIGINAL downloaded file (not a screenshot) -> `exiftool -a -G1`,
   `strings`, `binwalk`. May carry pano-ID/XMP/GPano = possible instant solve.
2. Need prompt + flag format (coords? precision? forest/road name? landmark?).
3. Else reproject flat 90° views for reverse image search:
   `ffmpeg -i pines.png -vf v360=e:flat:yaw=0:h_fov=90:v_fov=90 view_0.png`
   (repeat yaw=90,180,270) -> Google Lens / Yandex.
```
```
See also `findings.md` for the fuller analysis.
