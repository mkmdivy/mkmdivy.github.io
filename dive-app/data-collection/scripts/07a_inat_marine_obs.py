"""Stream the iNaturalist open-data observation dump (~14 GB gz, CC0 metadata) from AWS and keep
research-grade observations of marine-life groups (any rank under those groups) with good GPS.
  curl -s https://inaturalist-open-data.s3.amazonaws.com/observations.csv.gz | gzip -dc | \
      python3 07a_inat_marine_obs.py /path/to/taxa.csv.gz
taxa.csv.gz: https://inaturalist-open-data.s3.amazonaws.com/taxa.csv.gz
Writes data/raw/inat_marine_obs.tsv.gz: lat, lon, taxon_id, observer_id, observed_on, group
"""
import gzip, os, sys
from common import RAW

GROUPS = {"47178": "fish", "47273": "shark_ray", "60450": "shark_ray", "47113": "nudibranch",
          "47459": "cephalopod", "47533": "coral_anemone", "152871": "cetacean", "39532": "turtle",
          "47549": "echinoderm_star", "47548": "echinoderm_urchin", "47534": "cnidaria"}

def main():
    taxa = {}
    with gzip.open(sys.argv[1], "rt") as f:
        next(f)
        for line in f:
            tid, anc = line.split("\t", 2)[:2]
            for a in reversed(anc.split("/")):
                if a in GROUPS:
                    taxa[tid] = GROUPS[a]; break
            if tid in GROUPS:
                taxa[tid] = GROUPS[tid]
    print("taxa in groups:", len(taxa), file=sys.stderr)
    out = gzip.open(os.path.join(RAW, "inat_marine_obs.tsv.gz"), "wt", compresslevel=5)
    out.write("lat\tlon\ttaxon_id\tobserver_id\tobserved_on\tgroup\n")
    n = kept = 0
    for line in sys.stdin:
        n += 1
        p = line.rstrip("\n").split("\t")
        if len(p) < 8 or p[6] != "research":
            continue
        g = taxa.get(p[5])
        if not g or not p[2]:
            continue
        if p[4] and p[4].isdigit() and int(p[4]) > 2000:  # positional accuracy worse than 2 km
            continue
        out.write(f"{float(p[2]):.4f}\t{float(p[3]):.4f}\t{p[5]}\t{p[1]}\t{p[7]}\t{g}\n")
        kept += 1
        if n % 10_000_000 == 0:
            print(f"{n/1e6:.0f}M rows, kept {kept}", file=sys.stderr, flush=True)
    out.close()
    print(f"done {n} rows, kept {kept}", file=sys.stderr)

if __name__ == "__main__":
    main()
