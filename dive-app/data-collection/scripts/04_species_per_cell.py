"""Which marine life can be seen around each dive site cell.

Sources:
  * iNaturalist research-grade observations (species_counts) -> sightings by divers & snorkelers,
    with a default photo + licence per species.  https://api.inaturalist.org/v1/docs/
  * OBIS checklist (scientific surveys, WoRMS taxonomy).  https://api.obis.org/
Usage: python 04_species_per_cell.py [--limit N] [--bbox minlat,minlon,maxlat,maxlon]
"""
import argparse, os
from common import get_json, load_json, save_json, PROCESSED, RAW
from importlib import import_module
CELL = import_module("03_merge_sites").CELL

# iNaturalist taxon ids (see data/raw/inat_marine_taxa.csv)
INAT_TAXA = "47178,47273,60450,47113,47459,47533,152871,39532"
OBIS_TAXA = [11676, 1762, 11707, 1292, 2689, 2688]  # WoRMS: Pisces, Nudibranchia, Cephalopoda, Anthozoa, Testudines, Cetacea

def inat(lat, lon, radius_km):
    res, page = [], 1
    while True:
        r = get_json("https://api.inaturalist.org/v1/observations/species_counts", params={
            "lat": lat, "lng": lon, "radius": radius_km, "taxon_id": INAT_TAXA,
            "quality_grade": "research", "per_page": 500, "page": page}, delay=1.1)
        res += r["results"]
        if page * 500 >= r["total_results"] or page >= 4:
            return res
        page += 1

def obis(minlat, minlon):
    wkt = (f"POLYGON(({minlon} {minlat},{minlon+CELL} {minlat},{minlon+CELL} {minlat+CELL},"
           f"{minlon} {minlat+CELL},{minlon} {minlat}))")
    out = []
    for tid in OBIS_TAXA:
        r = get_json("https://api.obis.org/v3/checklist", params={"geometry": wkt, "taxonid": tid, "size": 1000}, delay=0.5)
        out += [x for x in r.get("results", []) if x.get("taxonRank") == "Species"]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--bbox")
    a = ap.parse_args()
    cells = load_json(PROCESSED, "cells.json")
    if a.bbox:
        s, w, n, e = map(float, a.bbox.split(","))
        cells = [c for c in cells if s <= float(c.split(",")[0]) <= n and w <= float(c.split(",")[1]) <= e]
    cells = cells[: a.limit] if a.limit else cells
    out_path = os.path.join(PROCESSED, "cell_species.json")
    result = load_json(out_path) if os.path.exists(out_path) else {}
    for i, c in enumerate(cells):
        if c in result:
            continue
        lat, lon = map(float, c.split(","))
        clat, clon = lat + CELL / 2, lon + CELL / 2
        species = {}
        for r in inat(clat, clon, 20):
            t = r["taxon"]
            species[t["name"]] = {"name": t["name"], "common": t.get("preferred_common_name"),
                                  "inat_id": t["id"], "inat_obs": r["count"], "iconic": t.get("iconic_taxon_name")}
        try:
            for r in obis(lat, lon):
                sp = species.setdefault(r["scientificName"], {"name": r["scientificName"]})
                sp["aphia_id"] = r.get("taxonID"); sp["obis_records"] = r.get("records")
                sp["iucn"] = r.get("category"); sp["family"] = r.get("family")
        except Exception as e:
            print("obis failed", c, e)
        result[c] = sorted(species.values(), key=lambda s: -(s.get("inat_obs", 0) * 10 + (s.get("obis_records") or 0)))
        print(f"[{i+1}/{len(cells)}] {c}: {len(species)} species")
        if i % 20 == 0:
            save_json(result, out_path)
    save_json(result, out_path)

if __name__ == "__main__":
    main()
