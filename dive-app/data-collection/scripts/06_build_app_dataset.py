"""Bundle everything into app-ready files:
  app/sites.geojson   - every site (for the map), with top species list
  app/species.json    - species cards (names, photos, videos, licences, rarity)
  app/game_cards.json - collectible cards for the game, rarity derived from how often divers log them
"""
import math, os
from common import load_json, save_json, PROCESSED, ROOT

GROUPS = {"Teleostei": "Fish", "Actinopteri": "Fish", "Elasmobranchii": "Sharks & rays", "Holocephali": "Sharks & rays",
          "Hexacorallia": "Corals & anemones", "Octocorallia": "Corals & anemones", "Cephalopoda": "Octopus, squid & cuttlefish",
          "Mammalia": "Marine mammals", "Reptilia": "Sea turtles", "Testudines": "Sea turtles"}
INAT_GROUPS = {"Actinopterygii": "Fish", "Mammalia": "Marine mammals", "Reptilia": "Sea turtles"}

def group_of(p):
    h = p.get("habitat") or {}
    anc = p.get("ancestors") or []
    if h.get("order") in ("Nudibranchia", "Doridida") or "Nudibranchia" in anc:
        return "Nudibranchs"
    if h.get("class") in GROUPS:
        return GROUPS[h["class"]]
    return INAT_GROUPS.get(p.get("iconic"), "Other marine life")

def rarity(n_cells, obs):
    score = math.log10(1 + obs) + math.log10(1 + n_cells)
    return "common" if score > 4 else "uncommon" if score > 3 else "rare" if score > 2 else "legendary"

def group_counts(sp, species):
    out = {}
    for x in sp:
        g = group_of(species.get(x["name"], {}))
        out[g] = out.get(g, 0) + 1
    return out

def main():
    sites = load_json(PROCESSED, "sites.json")
    cell_sp = load_json(PROCESSED, "cell_species.json")
    species = load_json(PROCESSED, "species.json")
    try:
        habitat = load_json(PROCESSED, "species_habitat.json")
    except FileNotFoundError:
        habitat = {}

    def is_sea(n):  # unknown -> keep; known freshwater/terrestrial-only -> drop
        h = habitat.get(n)
        if not h or not h.get("in_obis"):
            return h is None
        return bool(h.get("is_marine") or h.get("is_brackish"))

    cell_sp = {c: [x for x in lst if is_sea(x["name"])] for c, lst in cell_sp.items()}
    species = {n: p | {"habitat": habitat.get(n)} for n, p in species.items() if is_sea(n)}
    app = os.path.join(ROOT, "app"); os.makedirs(app, exist_ok=True)
    centres = {}
    for s in sites:
        if s["kind"] == "dive_centre" and (s.get("confidence") or 1) >= 0.5:
            centres.setdefault(s["cell"], []).append({"name": s.get("name"), "lat": s["lat"], "lon": s["lon"],
                                                      "website": s.get("website"), "phone": s.get("phone")})
    feats = []
    for s in sites:
        sp = cell_sp.get(s["cell"], [])
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
                      "properties": {k: s.get(k) for k in ("id", "name", "kind", "depth_m", "description", "image",
                                                           "wikipedia", "source", "license", "url", "cell")}
                      | {"group_counts": group_counts(sp, species), "species_count": len(sp), "top_species": [x["name"] for x in sp[:25]],
                         "nearby_centres": [] if s["kind"] == "dive_centre" else centres.get(s["cell"], [])[:5]}})
    save_json({"type": "FeatureCollection", "features": feats}, app, "sites.geojson", compact=True)
    cells_per = {}
    for lst in cell_sp.values():
        for x in lst:
            cells_per[x["name"]] = cells_per.get(x["name"], 0) + 1
    cards = []
    for n, p in species.items():
        if p.get("rank", "species") != "species":
            continue
        media = p.get("photos", []) + (p.get("commons") or [])
        cards.append({"name": n, "common": p.get("common"), "group": group_of(p),
                      "rarity": rarity(cells_per.get(n, 0), p.get("observations_global") or 0),
                      "iucn": (p.get("habitat") or {}).get("category"),
                      "sites": cells_per.get(n, 0), "conservation": p.get("conservation"),
                      "image": media[0] if media else None,
                      "has_video": any(m["type"] == "video" for m in media)})
    save_json(species, app, "species.json", compact=True)
    save_json(cards, app, "game_cards.json", compact=True)

if __name__ == "__main__":
    main()
