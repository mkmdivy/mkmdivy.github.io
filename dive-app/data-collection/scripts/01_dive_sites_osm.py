"""Dive sites, wrecks and dive centres from OpenStreetMap via Overpass (ODbL).

Tags used (see https://wiki.openstreetmap.org/wiki/Tag:sport=scuba_diving):
  sport=scuba_diving / sport=free_diving  -> dive sites & centres
  shop=scuba_diving, amenity=dive_centre  -> dive shops / centres
  historic=wreck (+ seamark:type=wreck)   -> wrecks (many are dive sites)
"""
import sys
from common import get_json, save_json, RAW

OVERPASS = "https://overpass-api.de/api/interpreter"
QUERY = """
[out:json][timeout:900];
(
  nwr["sport"~"scuba_diving|free_diving"];
  nwr["shop"="scuba_diving"];
  nwr["amenity"="dive_centre"];
  nwr["historic"="wreck"]["name"];
);
out center tags;
"""

def classify(t):
    if t.get("shop") == "scuba_diving" or t.get("amenity") == "dive_centre" or "website" in t and "sport" in t and t.get("shop"):
        return "dive_centre"
    if t.get("historic") == "wreck" or t.get("seamark:type") == "wreck":
        return "wreck"
    return "dive_site"

def main():
    res = get_json(OVERPASS, data={"data": QUERY}, delay=2)
    out = []
    for e in res["elements"]:
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lon = e.get("lon") or e.get("center", {}).get("lon")
        if lat is None:
            continue
        t = e.get("tags", {})
        out.append({
            "id": f"osm:{e['type']}/{e['id']}",
            "name": t.get("name:en") or t.get("name"),
            "kind": classify(t),
            "lat": lat, "lon": lon,
            "depth_m": t.get("depth") or t.get("seamark:wreck:depth") or t.get("scuba_diving:maxdepth"),
            "tags": t,
            "source": "OpenStreetMap", "license": "ODbL-1.0",
            "url": f"https://www.openstreetmap.org/{e['type']}/{e['id']}",
        })
    save_json(out, RAW, "osm_dive_sites.json")

if __name__ == "__main__":
    sys.exit(main())
