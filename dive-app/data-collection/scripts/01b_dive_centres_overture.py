"""Dive centres / dive shops / snorkel & diving tour operators worldwide from Overture Maps
Places (GeoParquet on AWS S3, CDLA-Permissive-2.0; some records ODbL via OSM).
Reads only the category column of each row group first, then the full rows for matches.
Requires: pip install pyarrow
"""
import os, sys, json, struct
import pyarrow.fs as fs, pyarrow.parquet as pq, pyarrow.compute as pc
from common import save_json, RAW

RELEASE = sys.argv[1] if len(sys.argv) > 1 else "2026-12-16.0"
PREFIX = f"overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/"
# Overture taxonomy categories (excludes "dive_bar", "sky_diving", "skydiving_center")
CATEGORIES = {"scuba_diving_center", "diving_center", "scuba_diving_instruction", "dive_store",
              "free_diving_center", "snorkeling", "snorkeling_equipment_rental"}
COLS = ["id", "names", "taxonomy", "basic_category", "geometry", "websites", "phones", "addresses", "confidence", "sources"]

def point(wkb):
    # little-endian WKB point: byte order (1) + type (4) + x (8) + y (8)
    x, y = struct.unpack_from("<dd", wkb, 5)
    return y, x

def main():
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"))
    files = [f.path for f in s3.get_file_info(fs.FileSelector(PREFIX)) if f.path.endswith(".parquet")]
    out, cats = [], {}
    for fi, path in enumerate(files):
        pf = pq.ParquetFile(path, filesystem=s3)
        for rg in range(pf.metadata.num_row_groups):
            t = pf.read_row_group(rg, columns=["taxonomy"])
            prim = pc.struct_field(t.column("taxonomy"), "primary").to_pylist()
            hits = [i for i, c in enumerate(prim) if c in CATEGORIES]
            if not hits:
                continue
            full = pf.read_row_group(rg, columns=COLS).take(hits).to_pylist()
            for r in full:
                lat, lon = point(r["geometry"])
                cat = r["taxonomy"]["primary"]; cats[cat] = cats.get(cat, 0) + 1
                addr = (r.get("addresses") or [{}])[0] or {}
                out.append({"id": "overture:" + r["id"], "name": (r.get("names") or {}).get("primary"),
                            "kind": "dive_centre", "category": cat, "lat": lat, "lon": lon,
                            "website": (r.get("websites") or [None])[0], "phone": (r.get("phones") or [None])[0],
                            "country": addr.get("country"), "locality": addr.get("locality"),
                            "confidence": r.get("confidence"),
                            "source": "Overture Maps (" + ",".join(sorted({s["dataset"] for s in r.get("sources") or []})) + ")",
                            "license": "CDLA-Permissive-2.0" if not any(s["dataset"] == "OpenStreetMap" for s in r.get("sources") or []) else "ODbL-1.0"})
        print(f"file {fi+1}/{len(files)}: {len(out)} so far", flush=True)
    print(json.dumps(cats, indent=1))
    save_json(out, RAW, "overture_dive_centres.json")

if __name__ == "__main__":
    main()
