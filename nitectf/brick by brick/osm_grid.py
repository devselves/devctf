"""Brick by Brick: put central Palpa's streets on a plaza-centred grid and pick a pin
that covers every candidate "block 4" of Calle José Olaya.

Usage: python3 -I osm_grid.py osm/streets.json

Grid: origin = Plaza de Armas de Palpa; u = metres along the street grid toward NE
(bearing 47 deg, José Olaya's own bearing); v = metres toward SE (bearing 137 deg).
Peruvian house numbers go by block (4xx = 4th block), but which end of the street
block 1 starts at is unknown, so three numbering origins are tested.
"""
import json
import math
import sys
from collections import defaultdict

PLAZA = (-14.5337052, -75.1852169)  # Nominatim: "Plaza de armas de Palpa"
KLAT = 110600.0
KLON = 111320.0 * math.cos(math.radians(abs(PLAZA[0])))
B = math.radians(47.0)
UE = (math.sin(B), math.cos(B))
VE = (math.sin(B + math.pi / 2), math.cos(B + math.pi / 2))


def to_uv(lat, lon):
    e, n = (lon - PLAZA[1]) * KLON, (lat - PLAZA[0]) * KLAT
    return e * UE[0] + n * UE[1], e * VE[0] + n * VE[1]


def to_ll(u, v):
    e = u * UE[0] + v * VE[0]
    n = u * UE[1] + v * VE[1]
    return PLAZA[0] + n / KLAT, PLAZA[1] + e / KLON


def main(path):
    ways = json.load(open(path))["elements"]
    segs = defaultdict(list)
    for w in ways:
        segs[w["tags"]["name"]].append([to_uv(p["lat"], p["lon"]) for p in w["geometry"]])

    # 1. street table, split by orientation
    rows = []
    for name, lines in segs.items():
        pts = [p for line in lines for p in line]
        du = max(p[0] for p in pts) - min(p[0] for p in pts)
        dv = max(p[1] for p in pts) - min(p[1] for p in pts)
        rows.append((("SW-NE" if du >= dv else "NW-SE"), name, pts))
    for orient, axis, idx in (("SW-NE", "v (m SE of plaza)", 1), ("NW-SE", "u (m NE of plaza)", 0)):
        print(f"== {orient} streets, sorted by {axis}")
        for _, name, pts in sorted((r for r in rows if r[0] == orient),
                                   key=lambda r: sum(p[idx] for p in r[2]) / len(r[2])):
            us = [p[0] for p in pts]; vs = [p[1] for p in pts]
            print(f"  {name[:34]:34s} u=[{min(us):6.0f},{max(us):6.0f}] v=[{min(vs):6.0f},{max(vs):6.0f}]")

    # 2. where the cross streets meet the José Olaya line
    olaya = [p for line in segs["Calle José Olaya"] for p in line]
    v0 = sum(p[1] for p in olaya) / len(olaya)

    def crossing(name):
        hit = None
        for line in segs.get(name, []):
            for a, c in zip(line, line[1:]):
                if (a[1] - v0) * (c[1] - v0) <= 0 and a[1] != c[1]:
                    hit = a[0] + (v0 - a[1]) / (c[1] - a[1]) * (c[0] - a[0])
        return hit

    xs = {n: crossing(n) for n in ("Avenida Miguel Grau", "Calle Perú",
                                   "Calle Francisco Piccone", "Calle Ica", "Calle Simón Bolivar")}
    print(f"\n== José Olaya: mapped u=[{min(p[0] for p in olaya):.0f},{max(p[0] for p in olaya):.0f}], v={v0:.0f}")
    for n, u in xs.items():
        print(f"  {n:26s} crosses at u={u:7.1f}")

    # 3. candidate block-4 spans and one pin covering all of them
    west_end = min(p[0] for p in olaya)
    cands = {
        "A: numbering from Simón Bolívar": (xs["Avenida Miguel Grau"], xs["Calle Perú"]),
        "B: numbering from Calle Ica": (west_end, xs["Avenida Miguel Grau"]),
        "C: numbering from the west end": (xs["Calle Francisco Piccone"], xs["Calle Ica"]),
    }
    pin_u = xs["Calle Perú"]
    lat, lon = to_ll(pin_u, v0)
    print(f"\n== pin: José Olaya x Calle Perú = {lat:.5f}, {lon:.5f}")
    for label, (lo, hi) in cands.items():
        far = max(abs(lo - pin_u), abs(hi - pin_u))
        print(f"  {label:34s} block u=[{lo:6.0f},{hi:6.0f}]  farthest from pin {far:4.0f} m")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "osm/streets.json")
