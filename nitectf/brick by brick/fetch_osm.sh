#!/usr/bin/env bash
# Brick by Brick — pull Palpa (Ica) street data from OpenStreetMap into osm/.
# Public endpoints, generic User-Agent, no credentials. Overpass is often "at capacity":
# the loop tries mirrors until one returns JSON.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p osm
UA='ctf-geo-lookup/1.0'
NOM=https://nominatim.openstreetmap.org

echo "== plaza (origin of the street grid)"
curl -sS -A "$UA" "$NOM/search?q=Plaza+de+Armas%2C+Palpa%2C+Ica%2C+Peru&format=jsonv2&limit=3" \
  | tee osm/plaza.json | jq -r '.[] | [.display_name, .lat, .lon] | @tsv'
sleep 1

echo "== the street (free-text 'Jirón José Olaya' does not match; structured query does)"
curl -sS -A "$UA" "$NOM/search?street=Jose%20Olaya&city=Palpa&country=Peru&format=jsonv2&limit=5" \
  | tee osm/olaya_search.json | jq -r '.[] | [.display_name, .lat, .lon, .osm_type, .osm_id] | @tsv'
sleep 1

echo "== street line geometry (way 229135947)"
curl -sS -A "$UA" "$NOM/lookup?osm_ids=W229135947&format=json&polygon_geojson=1" \
  | tee osm/olaya_way.json | jq -r '.[0].geojson.coordinates[] | "\(.[1]),\(.[0])"'

echo "== every named street in central Palpa (Overpass)"
Q='[out:json][timeout:25];way["highway"]["name"](-14.5420,-75.1920,-14.5310,-75.1790);out geom;'
for ep in https://overpass-api.de/api/interpreter \
          https://overpass.private.coffee/api/interpreter \
          https://maps.mail.ru/osm/tools/overpass/api/interpreter; do
  curl -sS -m 45 -A "$UA" --data-urlencode "data=$Q" "$ep" > osm/streets.json || true
  if jq -e '.elements' osm/streets.json >/dev/null 2>&1; then
    echo "ok via $ep: $(jq '.elements | length' osm/streets.json) ways"; break
  fi
  echo "fail $ep: $(head -c 80 osm/streets.json)"
done
