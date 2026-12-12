#!/usr/bin/env bash
# Brick by Brick — panorama forensics, text crops and flat views.
# Input : chall2.jpg (the raw equirectangular pano, saved from the logged-in browser)
# Output: crops/*.png (text-bearing regions), views/*.jpg (de-warped perspective views)
# Needs : exiftool, ImageMagick (magick), ffmpeg (v360 filter), python3
# Run with bash, not zsh: zsh treats "$var:h" as a path modifier and breaks the ffmpeg filter.
set -euo pipefail
cd "$(dirname "$0")"
PANO=chall2.jpg

echo "== 1. container + metadata"
file "$PANO"
exiftool -a -G1 -s "$PANO" | grep -vE '^\[System\]'

echo "== 2. anything hidden after the JPEG end marker / extra APP segments?"
python3 -I - "$PANO" <<'PY'
import sys
d = open(sys.argv[1], 'rb').read()
eoi = d.rfind(b'\xff\xd9')
print(f'size={len(d)} last_EOI={eoi} trailing_bytes={len(d) - eoi - 2}')
print('APPn/COM markers in header:',
      sorted({hex(d[i + 1]) for i in range(min(len(d) - 1, 4000))
              if d[i] == 0xFF and (0xE0 <= d[i + 1] <= 0xEF or d[i + 1] == 0xFE)}))
PY

echo "== 3. crops of text-bearing regions (pano is 8192x4096; yaw 0 = image centre)"
mkdir -p crops
crop() { magick "$PANO" -crop "$2" ${3:+-resize "$3"} "crops/$1.png"; echo "crops/$1.png"; }
crop num480        500x300+1300+1850 200%   # house number on the orange house
crop meter_orange  300x300+1350+2150 250%   # meter box: 480 + supply no.
crop truck         450x280+520+1990  200%   # "SARITA" truck + Peru flag
crop rightplate    420x260+7050+1960 200%   # plate on the beige house
crop meter_beige   300x300+7400+2250 250%   # meter box: 481 + "(c) 2020 Google" watermark
crop grayhouse     700x500+4700+1800 150%   # second "(c) 2020 Google" watermark
crop wm_native     260x60+7470+2470         # watermark at native size (year not legible)
crop farleft       1000x560+0+1700          # backward view: white arched house, ridge
crop farcenter     800x500+3700+1700 150%   # forward street
crop tower         500x400+3700+1650 250%   # red/white lattice telecom tower, pole "144"
crop farright      560x560+7632+1700
crop fwd_end       360x260+4050+1880 300%
crop back_end      360x200+0+2000    300%

echo "== 4. de-warped flat views (for Google Lens / Street View comparison)"
mkdir -p views
for spec in "house480:-110:0:100" "house481_gray:85:0:110" "forward_tower:0:5:70" "backward_ridge:180:8:100"; do
  IFS=: read -r name yaw pitch fov <<<"$spec"
  ffmpeg -loglevel error -y -i "$PANO" \
    -vf "v360=input=e:output=flat:yaw=${yaw}:pitch=${pitch}:h_fov=${fov}:v_fov=$((fov * 2 / 3)):w=2000:h=1333" \
    -frames:v 1 -q:v 2 "views/${name}.jpg"
  echo "views/${name}.jpg"
done
