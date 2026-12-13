#!/usr/bin/env python3
"""Per sample: print opcode, bits after banner, bits between WELCOME/DENIED, trailing bits."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from findfmt import bits_of, search

def find_run(b, op, w, text, frm=0):
    for i in range(frm, len(b) - w * len(text)):
        if all(b[i + k * w: i + k * w + len(op)] == op and int(b[i + k * w + len(op): i + (k + 1) * w], 2) == c
               for k, c in enumerate(text)):
            return i
    return -1

def main():
  for path in sys.argv[1:]:
      b = bits_of(open(path).read())
      w, s, p, rev, rest = search(b)[0]
      op = rest[0].split('|')[0]
      wl = find_run(b, op, w, b'WELCOME\n'); de = find_run(b, op, w, b'DENIED\n', wl)
      gap = b[wl + 8 * w: de]; tail = b[de + 7 * w:]
      after = b[17 * w: 17 * w + 140]
      print(f'{path:10s} op={op:6s} w={w} gap={gap} tail={tail} | {after}')

if __name__ == '__main__':
    main()
