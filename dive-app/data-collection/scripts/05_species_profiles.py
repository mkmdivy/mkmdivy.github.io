"""Species profiles + media for every species seen at any site.

  * iNaturalist taxa API: common name, photos (only Creative Commons/CC0 licensed kept),
    conservation status, Wikipedia summary.
  * Wikimedia Commons: extra images and VIDEOS (webm/ogv) per species, with licence + author.
Writes data/processed/species.json
"""
import argparse, os, re
from common import get_json, load_json, save_json, PROCESSED

OPEN_LICENSES = {"cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa", "cc-by-nd", "cc-by-nc-nd"}

def inat_taxa(ids):
    r = get_json("https://api.inaturalist.org/v1/taxa/" + ",".join(map(str, ids)), delay=1.1)
    return r["results"]

def commons_media(name, limit=8, videos_only=True):
    r = get_json("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f'"{name}"' + (" filetype:video" if videos_only else ""), "gsrlimit": limit, "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata|size", "iiurlwidth": 800}, delay=4)
    out = []
    for p in (r.get("query", {}).get("pages") or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        mime = ii.get("mime", "")
        if not (mime.startswith("image/") or mime.startswith("video/")):
            continue
        out.append({"type": "video" if mime.startswith("video/") else "image", "title": p["title"],
                    "url": ii.get("url"), "thumb": ii.get("thumburl"), "page": ii.get("descriptionurl"),
                    "license": md.get("LicenseShortName", {}).get("value"),
                    "author": re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", "")).strip()})
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-commons", action="store_true")
    ap.add_argument("--commons-top", type=int, default=300, help="only the N most-observed species (Commons rate-limits hard)")
    ap.add_argument("--commons-images", action="store_true", help="also fetch Commons images, not just videos")
    a = ap.parse_args()
    cell_species = load_json(PROCESSED, "cell_species.json")
    names = {}
    for lst in cell_species.values():
        for s in lst:
            names.setdefault(s["name"], s)
    path = os.path.join(PROCESSED, "species.json")
    prof = load_json(path) if os.path.exists(path) else {}
    todo = [s["inat_id"] for n, s in names.items() if s.get("inat_id") and n not in prof]
    for i in range(0, len(todo), 30):
        for t in inat_taxa(todo[i:i + 30]):
            photos = [{"type": "image", "url": p["photo"]["medium_url"], "large": p["photo"].get("large_url"),
                       "license": p["photo"]["license_code"], "author": p["photo"]["attribution"],
                       "page": f"https://www.inaturalist.org/photos/{p['photo']['id']}"}
                      for p in t.get("taxon_photos", []) if (p["photo"].get("license_code") or "") in OPEN_LICENSES]
            cs = t.get("conservation_status") or {}
            prof[t["name"]] = {"name": t["name"], "common": t.get("preferred_common_name"), "inat_id": t["id"],
                               "rank": t["rank"], "iconic": t.get("iconic_taxon_name"),
                               "ancestors": [a["name"] for a in t.get("ancestors", [])][-4:],
                               "conservation": cs.get("status_name") or cs.get("status"),
                               "summary": re.sub("<[^>]+>", "", t.get("wikipedia_summary") or ""),
                               "wikipedia": t.get("wikipedia_url"), "photos": photos[:8],
                               "observations_global": t.get("observations_count")}
        print(f"inat profiles {min(i+30, len(todo))}/{len(todo)}")
        if i % 300 == 0:
            save_json(prof, path)
    # OBIS-only species (no iNat id): minimal profile
    for n, s in names.items():
        prof.setdefault(n, {"name": n, "aphia_id": s.get("aphia_id"), "family": s.get("family"), "photos": []})
    if not a.no_commons:
        ranked = sorted(prof, key=lambda n: -(prof[n].get("observations_global") or 0))[: a.commons_top]
        todo = [n for n in ranked if "commons" not in prof[n]]
        for k, n in enumerate(todo):
            try:
                prof[n]["commons"] = commons_media(n, videos_only=not a.commons_images)
            except Exception as e:
                print("commons failed", n, e)
            if k % 25 == 0:
                print(f"commons {k}/{len(todo)}"); save_json(prof, path)
    save_json(prof, path)

if __name__ == "__main__":
    main()
