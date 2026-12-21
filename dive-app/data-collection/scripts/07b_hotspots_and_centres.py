"""Where do divers actually dive, and where does each dive centre usually take people?

1. Hotspots: iNaturalist marine observations binned to ~1 km cells (0.01 deg). A "dive event" is one
   observer on one day in one cell logging fish / sharks & rays / nudibranchs / cephalopods: a stand-in
   for one dive or snorkel. Cells with >= 3 events from >= 2 people become hotspots.
2. Each hotspot gets: dive events, divers, species list, group counts, busiest months, and the
   nearest named wreck/reef/dive site (Wikidata/OSM) within 1.5 km as its name.
3. Each dive centre (Overture/OSM) gets its likely dive spots: hotspots within boat range (25 km),
   ranked by popularity x distance decay, plus named sites in range, and its "typical marine life".
Inputs: data/raw/inat_marine_obs.tsv.gz (07a), data/processed/sites.json (03), taxa.csv.gz
Outputs: app/hotspots.geojson, app/dive_centres.json
"""
import csv, gzip, math, os, sys
from collections import Counter, defaultdict
from common import RAW, PROCESSED, ROOT, load_json, save_json, get_json

G = 0.01                 # hotspot cell size (deg)
RANGE_KM = 25            # typical day-boat range of a dive centre
DIVE_GROUPS = {"fish", "shark_ray", "nudibranch", "cephalopod"}
SEA_ONLY = {"shark_ray", "nudibranch", "cephalopod", "coral_anemone", "echinoderm_star", "echinoderm_urchin", "cetacean", "sea_turtle"}
SEA_TURTLE_FAMILIES = {"Cheloniidae", "Dermochelyidae"}  # other Testudines are freshwater/land turtles
DECAY_KM = 10            # distance at which a spot's weight halves
RICH_SPECIES = 30        # spots with fewer species are discounted (parks, piers, fishing spots)

def hav(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

def grid_index(items, size):
    idx = defaultdict(list)
    for it in items:
        idx[(math.floor(it["lat"] / size), math.floor(it["lon"] / size))].append(it)
    return idx

def near(idx, size, lat, lon, km):
    r = math.ceil(km / (111 * size)) + 1
    ci, cj = math.floor(lat / size), math.floor(lon / size)
    rj = math.ceil(r / max(0.05, math.cos(math.radians(lat))))
    for i in range(ci - r, ci + r + 1):
        for j in range(cj - rj, cj + rj + 1):
            for it in idx.get((i, j), ()):
                d = hav(lat, lon, it["lat"], it["lon"])
                if d <= km:
                    yield d, it

NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/{}.geojson"  # public domain

def inland_flags(points, inland_deg=0.01):
    """True where a point is > ~1 km inside land and not in a lake (Natural Earth 1:10m).
    Such hotspots are mostly photos geotagged at a hotel/town after the dive (cameras have no GPS underwater)."""
    try:
        from shapely import STRtree, Point
        from shapely.geometry import shape
    except ImportError:
        print("shapely not installed: skipping land check"); return [False] * len(points)
    def polys(name):
        gj = get_json(NE.format(name), delay=0)
        out = []
        for f in gj["features"]:
            g = shape(f["geometry"])
            out += list(getattr(g, "geoms", [g]))
        return out
    land, lakes = polys("ne_10m_land"), polys("ne_10m_lakes")
    lt, kt = STRtree(land), STRtree(lakes)
    flags = []
    for lat, lon in points:
        pt = Point(lon, lat)
        hit = [land[i] for i in lt.query(pt, predicate="within")]
        if not hit or any(True for _ in kt.query(pt.buffer(inland_deg), predicate="intersects")):
            flags.append(False); continue
        flags.append(hit[0].boundary.distance(pt) > inland_deg)
    return flags

def sea_turtle_taxa(taxa_path):
    fam, out = set(), set()
    with gzip.open(taxa_path, "rt") as f:
        rows = [l.rstrip("\n").split("\t") for l in f]
    fam = {r[0] for r in rows[1:] if r[4] in SEA_TURTLE_FAMILIES}
    return {r[0] for r in rows[1:] if r[0] in fam or fam & set(r[1].split("/"))}

def main():
    taxa_path = sys.argv[1]
    sea_turtles = sea_turtle_taxa(taxa_path)
    cells = defaultdict(lambda: {"events": set(), "observers": set(), "sp": Counter(), "groups": Counter(), "months": Counter(), "n": 0})
    with gzip.open(os.path.join(RAW, "inat_marine_obs.tsv.gz"), "rt") as f:
        next(f)
        for line in f:
            lat, lon, tid, obs, day, grp = line.rstrip("\n").split("\t")
            key = (math.floor(float(lat) / G), math.floor(float(lon) / G))
            c = cells[key]
            if grp == "turtle" and tid in sea_turtles:
                grp = "sea_turtle"
            c["n"] += 1; c["groups"][grp] += 1; c["sp"][tid] += 1
            if grp in DIVE_GROUPS:
                c["events"].add((obs, day)); c["observers"].add(obs)
                if len(day) >= 7:
                    c["months"][int(day[5:7])] += 1
    print("cells with observations:", len(cells))
    hot = []
    for (i, j), c in cells.items():
        if len(c["events"]) < 3 or len(c["observers"]) < 2:
            continue
        hot.append({"lat": round((i + 0.5) * G, 4), "lon": round((j + 0.5) * G, 4), "dive_events": len(c["events"]),
                    "divers": len(c["observers"]), "observations": c["n"], "species_n": len(c["sp"]),
                    "groups": dict(c["groups"]), "sea": any(g in SEA_ONLY for g in c["groups"]),
                    "best_months": [m for m, _ in c["months"].most_common(3)], "_sp": c["sp"]})
    del cells
    for h, flag in zip(hot, inland_flags([(h["lat"], h["lon"]) for h in hot])):
        h["inland"] = flag
    print("hotspots:", len(hot), "inland (geotagged on land):", sum(h["inland"] for h in hot))
    # names for taxa
    need = {t for h in hot for t, _ in h["_sp"].most_common(10)}
    names = {}
    with gzip.open(taxa_path, "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["taxon_id"] in need:
                names[r["taxon_id"]] = r["name"]
    common = {n: p.get("common") for n, p in load_json(PROCESSED, "species.json").items()}
    # named places
    sites = load_json(PROCESSED, "sites.json")
    named = [s for s in sites if s["kind"] != "dive_centre" and s.get("name")]
    centres = [s for s in sites if s["kind"] == "dive_centre" and (s.get("confidence") or 1) >= 0.5]
    nidx, hidx = grid_index(named, 0.05), grid_index(hot, 0.05)
    for k, h in enumerate(hot):
        h["id"] = f"spot:{h['lat']:.3f},{h['lon']:.3f}"
        h["top_species"] = [{"name": names.get(t, t), "common": common.get(names.get(t)), "obs": n}
                            for t, n in h.pop("_sp").most_common(10)]
        best = min(near(nidx, 0.05, h["lat"], h["lon"], 1.5), default=None, key=lambda x: x[0])
        if best:
            h["name"], h["named_site"] = best[1]["name"], {"id": best[1]["id"], "kind": best[1]["kind"], "km": round(best[0], 2)}
    save_json({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [h["lon"], h["lat"]]},
         "properties": {k: v for k, v in h.items() if k not in ("lat", "lon")}} for h in hot]},
        ROOT, "app", "hotspots.geojson", compact=True)
    # dive centres -> usual spots
    out = []
    for c in centres:
        spots = []
        for d, h in near(hidx, 0.05, c["lat"], c["lon"], RANGE_KM):
            if h["inland"]:
                continue
            score = h["dive_events"] * min(1, h["species_n"] / RICH_SPECIES) / (1 + (d / DECAY_KM) ** 2)
            spots.append((score, d, h))
        spots.sort(key=lambda x: -x[0])
        top = spots[:10]
        life = Counter()
        for score, d, h in top:
            for s in h["top_species"]:
                life[(s["name"], s["common"])] += s["obs"]
        sites_in_range = sorted(((d, s) for d, s in near(nidx, 0.05, c["lat"], c["lon"], RANGE_KM)), key=lambda x: x[0])[:8]
        out.append({"id": c["id"], "name": c.get("name"), "lat": c["lat"], "lon": c["lon"], "category": c.get("category"),
                    "website": c.get("website"), "phone": c.get("phone"), "country": c.get("country"), "locality": c.get("locality"),
                    "source": c.get("source"), "license": c.get("license"),
                    "water": "sea" if any(h["sea"] for _, _, h in top) else ("fresh_or_unknown" if top else "unknown"),
                    "usual_spots": [{"spot_id": h["id"], "name": h.get("name"), "km": round(d, 1), "dive_events": h["dive_events"],
                                     "divers": h["divers"], "species_n": h["species_n"], "best_months": h["best_months"],
                                     "share": round(score / sum(s for s, _, _ in top), 3)} for score, d, h in top],
                    "named_sites_in_range": [{"id": s["id"], "name": s["name"], "kind": s["kind"], "km": round(d, 1)} for d, s in sites_in_range],
                    "typical_marine_life": [{"name": n, "common": cm} for (n, cm), _ in life.most_common(15)]})
    save_json(out, ROOT, "app", "dive_centres.json", compact=True)
    print("centres with >=1 usual spot:", sum(1 for o in out if o["usual_spots"]), "of", len(out))

if __name__ == "__main__":
    main()
