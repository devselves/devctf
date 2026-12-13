#!/usr/bin/env python3
"""Hexahue decoder.

  python3 -I solve.py chall.png            # print the plaintext
  python3 -I solve.py chall.png --grid     # also print the snapped block grid
  python3 -I solve.py chall.png --verify   # re-encode the plaintext, compare to the image
  python3 -I solve.py --encode "TEXT" out.png   # write TEXT as a Hexahue image

Needs Pillow.
"""
import sys
from PIL import Image

PAL = {(255, 0, 0): 'R', (102, 255, 0): 'G', (0, 0, 255): 'B', (255, 255, 0): 'Y',
       (0, 255, 255): 'C', (255, 0, 255): 'M', (0, 0, 0): 'k', (255, 255, 255): 'w',
       (128, 128, 128): 'g'}

# A glyph is 2x3 blocks read row by row. Letters walk one adjacent swap at a time
# from A = MR/GY/BC. Checked against geocachingtoolbox.com/pages/hexahue/<char>.png.
TABLE = {}
g = list('MRGYBC')
for n, ch in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZ'):
    TABLE[''.join(g)] = ch
    i = n % 5
    g[i], g[i + 1] = g[i + 1], g[i]
for ch, key in zip('0123456789',
                   'kgwkgw gkwkgw gwkkgw gwkgkw gwkgwk wgkgwk wkggwk wkgwgk wkgwkg kwgwkg'.split()):
    TABLE[key] = ch
TABLE.update({'kwwkkw': '.', 'wkkwwk': ',', 'wwwwww': ' ', 'kkkkkk': ' '})
ENCODE = {ch: key for key, ch in TABLE.items()}


def snap(p):
    return PAL[min(PAL, key=lambda c: sum((a - b) ** 2 for a, b in zip(c, p)))]


def read_grid(path):
    """Return the image as three strings of block colours, one per row."""
    im = Image.open(path).convert('RGB')
    W, H = im.size
    n = 2 * round(W / (H / 3) / 2)      # square blocks, two per glyph
    bw = W / n
    return [''.join(snap(im.getpixel((int((c + .5) * bw), int((r + .5) * H / 3))))
                    for c in range(n)) for r in range(3)]


def decode(rows):
    keys = [''.join(rows[r][c:c + 2] for r in range(3)) for c in range(0, len(rows[0]), 2)]
    return ''.join(TABLE.get(k, '?') for k in keys)


def encode(text):
    keys = [ENCODE[ch] for ch in text]
    return [''.join(k[2 * r:2 * r + 2] for k in keys) for r in range(3)]


def render(text, path, block=24):
    """Write text (A-Z, 0-9, space, '.', ',') as a Hexahue PNG."""
    rgb = {name: colour for colour, name in PAL.items()}
    rows = encode(text.upper())
    im = Image.new('RGB', (len(rows[0]) * block, 3 * block))
    for r, row in enumerate(rows):
        for c, name in enumerate(row):
            im.paste(rgb[name], (c * block, r * block, (c + 1) * block, (r + 1) * block))
    im.save(path)


def main(argv):
    if argv[1] == '--encode':
        bad = sorted(set(argv[2].upper()) - set(ENCODE))
        if bad:
            sys.exit('no Hexahue glyph for: ' + ' '.join(bad))
        render(argv[2], argv[3])
        return 0
    rows = read_grid(argv[1])
    text = decode(rows)
    if '--grid' in argv:
        for row in rows:
            print(' '.join(row))
    print(text)
    if '--verify' in argv:
        again = encode(text)
        for a, b in zip(again, rows):
            print('re-encoded:', a)
            print('image     :', b)
        print('roundtrip:', 'identical' if again == rows else 'DIFFERENT')
        return 0 if again == rows else 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
