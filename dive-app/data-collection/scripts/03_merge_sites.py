"""Merge OSM + Wikidata sites, drop near-duplicates, assign each site to a grid cell.
Species lookups (step 04) run once per cell instead of once per site."""
import math, sys
from common import load_json, save_json, RAW, PROCESSED

CELL = 0.25  # degrees (~25 km at the equator)

def cell_of(lat, lon):
    return f"{math.floor(lat / CELL) * CELL:.2f},{math.floor(lon / CELL) * CELL:.2f}"

def main():
    sites = []
    for fn in ("osm_dive_sites.json", "overture_dive_centres.json", "wikidata_dive_sites.json"):
        try:
            sites += load_json(RAW, fn)
        except FileNotFoundError:
            print("missing", fn, "- skipped")
    # dedupe: same lowercase name within ~1 km -> keep first (OSM), merge Wikidata extras
    seen, out = {}, []
    for s in sites:
        k = ((s.get("name") or "").lower().strip(), round(s["lat"], 2), round(s["lon"], 2))
        if k[0] and k in seen:
            keep = seen[k]
            for f in ("description", "image", "wikipedia"):
                if s.get(f) and not keep.get(f):
                    keep[f] = s[f]
            keep.setdefault("also", []).append(s["id"])
            continue
        s["cell"] = cell_of(s["lat"], s["lon"])
        seen[k] = s
        out.append(s)
    # dive centres become "nearby_centres" for planning; they don't get their own species lookup
    save_json(out, PROCESSED, "sites.json")
    cells = sorted({s["cell"] for s in out if s["kind"] != "dive_centre"})
    save_json(cells, PROCESSED, "cells.json")

if __name__ == "__main__":
    sys.exit(main())
