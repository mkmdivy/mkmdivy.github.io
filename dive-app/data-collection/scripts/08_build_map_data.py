"""Compact data for the explorer map page (dive-app/map/).
  data/centres.json : one row per dive centre  [lat, lon, name, water(0 sea,1 fresh/unknown,2 no spots), n_spots, country]
  data/spots.json   : one row per coastal hotspot [lat, lon, dive_events, species_n, sea(0/1), name]
  data/t/{a}_{b}.json : details for centres and spots in each 30-degree tile, loaded on click
  data/land.json    : Natural Earth 1:50m land, rounded (public domain) - the page draws its own basemap
"""
import json, math, os
from collections import defaultdict
from common import ROOT, get_json

OUT = os.path.join(os.path.dirname(ROOT), "map", "data")
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson"

def tile(lat, lon):
    return f"{math.floor(lat / 30)}_{math.floor(lon / 30)}"

def dump(obj, *p):
    path = os.path.join(OUT, *p)
    with open(path, "w") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(path)

def rnd(c, d=2):
    return [rnd(x, d) for x in c] if isinstance(c[0], list) else [round(c[0], d), round(c[1], d)]

def main():
    os.makedirs(os.path.join(OUT, "t"), exist_ok=True)
    hs = [f for f in json.load(open(os.path.join(ROOT, "app", "hotspots.geojson")))["features"] if not f["properties"]["inland"]]
    cs = json.load(open(os.path.join(ROOT, "app", "dive_centres.json")))
    sidx = {f["properties"]["id"]: i for i, f in enumerate(hs)}
    spots = [[round(f["geometry"]["coordinates"][1], 3), round(f["geometry"]["coordinates"][0], 3), f["properties"]["dive_events"],
              f["properties"]["species_n"], int(f["properties"]["sea"]), f["properties"].get("name") or ""] for f in hs]
    centres, tiles = [], defaultdict(lambda: {"c": {}, "s": {}})
    spot_centres = defaultdict(list)
    for ci, c in enumerate(cs):
        us = [s for s in c["usual_spots"] if s["spot_id"] in sidx]
        water = 2 if not us else 0 if c["water"] == "sea" else 1
        centres.append([round(c["lat"], 4), round(c["lon"], 4), c.get("name") or "Unnamed centre", water, len(us), c.get("country") or ""])
        for s in us:
            spot_centres[sidx[s["spot_id"]]].append([ci, s["share"], s["km"]])
        tiles[tile(c["lat"], c["lon"])]["c"][ci] = {
            "loc": c.get("locality"), "web": c.get("website"), "tel": c.get("phone"), "cat": c.get("category"),
            "src": c.get("source"), "spots": [[sidx[s["spot_id"]], s["km"], s["share"]] for s in us],
            "named": [[n["name"], n["kind"], n["km"]] for n in c["named_sites_in_range"]],
            "life": [[l["name"], l["common"]] for l in c["typical_marine_life"]]}
    for si, f in enumerate(hs):
        p = f["properties"]
        tiles[tile(spots[si][0], spots[si][1])]["s"][si] = {
            "divers": p["divers"], "months": p["best_months"], "groups": p["groups"],
            "top": [[t["name"], t["common"], t["obs"]] for t in p["top_species"]],
            "site": p.get("named_site"), "centres": sorted(spot_centres[si], key=lambda x: -x[1])[:8]}
    sizes = {"centres": dump(centres, "centres.json"), "spots": dump(spots, "spots.json")}
    sizes["tiles"] = sum(dump(v, "t", k + ".json") for k, v in tiles.items())
    for scale, digits, fn in (("50m", 2, "land.json"), ("10m", 3, "land10.json")):  # 10m loads when zoomed in
        land = get_json(NE.replace("50m", scale), delay=0)
        feats = [{"type": "Feature", "properties": {}, "geometry": {"type": f["geometry"]["type"], "coordinates": rnd(f["geometry"]["coordinates"], digits)}}
                 for f in land["features"]]
        sizes[fn] = dump({"type": "FeatureCollection", "features": feats}, fn)
    print(len(centres), "centres,", len(spots), "spots,", len(tiles), "tiles", {k: f"{v/1e6:.1f} MB" for k, v in sizes.items()})

if __name__ == "__main__":
    main()
