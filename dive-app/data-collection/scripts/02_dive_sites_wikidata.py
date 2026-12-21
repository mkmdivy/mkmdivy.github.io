"""Dive sites, shipwrecks, reefs and marine protected areas with coordinates from Wikidata (CC0).
Also pulls the English Wikipedia article and Commons image where available."""
import re
from common import get_json, save_json, RAW

SPARQL = "https://query.wikidata.org/sparql"
# Class QIDs verified Dec 2026 (instance counts in brackets).
CLASSES = {"Q852190": "wreck",                      # shipwreck (~31k)
           "Q184358": "reef", "Q11292": "reef",     # reef (~10k), coral reef
           "Q1367500": "marine_protected_area", "Q3575871": "marine_protected_area", "SCUBA": "dive_site"}

Q = """
SELECT ?item ?itemLabel ?coord ?image ?article ?desc WHERE {
  %s ?item wdt:P625 ?coord .
  OPTIONAL { ?item wdt:P18 ?image }
  OPTIONAL { ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> }
  OPTIONAL { ?item schema:description ?desc FILTER(lang(?desc)="en") }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en,mul" }
}"""

def pattern(qid):
    if qid == "SCUBA":  # anything whose sport (P641) is scuba/free diving
        return '?sport rdfs:label ?sl . VALUES ?sl {"scuba diving"@en "freediving"@en "underwater diving"@en} ?item wdt:P641 ?sport .'
    return f"?item wdt:P31 wd:{qid} ."

def main():
    out = {}
    for qid, kind in CLASSES.items():
        try:
            res = get_json(SPARQL, params={"query": Q % pattern(qid), "format": "json"}, delay=65)
        except Exception as e:  # SPARQL can time out on big classes
            print("skip", qid, e); continue
        for b in res["results"]["bindings"]:
            item = b["item"]["value"].rsplit("/", 1)[-1]
            c = b["coord"]["value"]
            if not c.startswith("Point("):  # coordinates on other globes (Moon, Mars...)
                continue
            lon, lat = map(float, c[6:-1].split()[:2])
            out.setdefault(item, {
                "id": f"wikidata:{item}", "name": b.get("itemLabel", {}).get("value"), "kind": kind,
                "lat": lat, "lon": lon, "description": b.get("desc", {}).get("value"),
                "image": b.get("image", {}).get("value"), "wikipedia": b.get("article", {}).get("value"),
                "source": "Wikidata", "license": "CC0-1.0", "url": b["item"]["value"],
            })
        print(kind, len(res["results"]["bindings"]))
    save_json(list(out.values()), RAW, "wikidata_dive_sites.json")

if __name__ == "__main__":
    main()
