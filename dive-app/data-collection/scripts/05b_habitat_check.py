"""Habitat + IUCN flags for every species via OBIS/WoRMS (is_marine, is_brackish, is_freshwater).
iNaturalist radius searches near coasts also catch lake/river fish; step 06 uses these flags
to keep marine/brackish species only. Writes data/processed/species_habitat.json"""
import os, urllib.parse
from common import get_json, load_json, save_json, PROCESSED

def main():
    cell_species = load_json(PROCESSED, "cell_species.json")
    names = sorted({s["name"] for v in cell_species.values() for s in v})
    path = os.path.join(PROCESSED, "species_habitat.json")
    out = load_json(path) if os.path.exists(path) else {}
    for i, n in enumerate(n for n in names if n not in out):
        try:
            r = get_json("https://api.obis.org/v3/taxon/" + urllib.parse.quote(n), delay=0.3)
        except Exception as e:
            print("fail", n, e); continue
        t = (r.get("results") or [{}])[0]
        out[n] = {k: t.get(k) for k in ("taxonID", "is_marine", "is_brackish", "is_freshwater", "is_terrestrial",
                                         "category", "family", "order", "class")}
        out[n]["in_obis"] = bool(r.get("results"))
        if i % 250 == 0:
            print(i); save_json(out, path)
    save_json(out, path)

if __name__ == "__main__":
    main()
