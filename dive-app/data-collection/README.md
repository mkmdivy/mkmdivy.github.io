# Dive Explorer: open-data collection

This folder gathers **open, reusable data** for a dive planning / exploration app and a
marine-life collecting game: where the dive sites are, what lives there, and photos and
videos you may legally show.

Everything here comes from open sources with known licences. **Every record keeps its
`source`, `license`, `author` and `url`, so the app can show credits.**

## Pipeline

All scripts use the Python standard library only (Python 3.9+). HTTP responses are cached
in `data/.cache/`, so a re-run is quick and you can stop and restart at any point.

| Step | Script | Output | What it does |
|---|---|---|---|
| 0 | (one-off) | `data/raw/inat_marine_taxa.csv` | Offline list of 44k marine-life species from the iNaturalist taxonomy dump (S3 open data) |
| 1b | `01b_dive_centres_overture.py` | `data/raw/overture_dive_centres.json` | 20k dive centres, shops, schools and snorkel operators worldwide from Overture Maps Places (S3 GeoParquet, needs `pip install pyarrow`) |
| 1 | `01_dive_sites_osm.py` | `data/raw/osm_dive_sites.json` | Dive sites, dive centres and named wrecks from OpenStreetMap (Overpass) |
| 2 | `02_dive_sites_wikidata.py` | `data/raw/wikidata_dive_sites.json` | Dive sites, shipwrecks, coral reefs and marine protected areas with coordinates, images and Wikipedia links |
| 3 | `03_merge_sites.py` | `data/processed/sites.json`, `cells.json` | Merges the site sources, removes duplicates and puts each site in a 0.25° grid cell |
| 4 | `04_species_per_cell.py` | `data/processed/cell_species.json` | Marine life recorded in each cell: iNaturalist research-grade sightings plus OBIS survey checklists |
| 5 | `05_species_profiles.py` | `data/processed/species.json` | Species cards: common name, summary, conservation status, CC-licensed photos (iNaturalist) and images/**videos** (Wikimedia Commons) |
| 5b | `05b_habitat_check.py` | `data/processed/species_habitat.json` | WoRMS habitat flags (marine/brackish/freshwater) + IUCN category per species via OBIS, used to drop lake/river species |
| 7a | `07a_inat_marine_obs.py` | `data/raw/inat_marine_obs.tsv.gz` (not in git, 48 MB) | Streams the full iNaturalist observation dump (294M rows, AWS open data) and keeps 4.2M research-grade marine-life sightings |
| 7b | `07b_hotspots_and_centres.py` | `app/hotspots.geojson`, `app/dive_centres.json` | **Where divers actually dive** (activity hotspots) and **where each dive centre usually dives** (see below) |
| 6 | `06_build_app_dataset.py` | `app/sites.geojson`, `app/species.json`, `app/game_cards.json` | App-ready bundle: map layer, species cards, and game cards with a rarity tier |

```bash
cd scripts
python3 01_dive_sites_osm.py
python3 02_dive_sites_wikidata.py
python3 01b_dive_centres_overture.py
python3 03_merge_sites.py
python3 04_species_per_cell.py --bbox=-25,140,-10,155  # test a region first (here: Great Barrier Reef)
python3 04_species_per_cell.py                          # then the whole world (resumable; several hours)
python3 05_species_profiles.py --commons-top 300    # Commons videos for the 300 most-seen species
python3 05b_habitat_check.py
python3 06_build_app_dataset.py
curl -s https://inaturalist-open-data.s3.amazonaws.com/taxa.csv.gz -o /tmp/taxa.csv.gz
curl -s https://inaturalist-open-data.s3.amazonaws.com/observations.csv.gz | gzip -dc | python3 07a_inat_marine_obs.py /tmp/taxa.csv.gz   # ~20 min
python3 07b_hotspots_and_centres.py /tmp/taxa.csv.gz                                                                                   # needs pip install shapely
```

## Collected so far (21 Dec 2026)

| Dataset | Count | Notes |
|---|---|---|
| Shipwrecks with coordinates (Wikidata) | 30,521 | Includes river/lake and very deep wrecks; filter by depth/coast in the app |
| Reefs and coral reefs (Wikidata) | 10,520 | Many are individual Great Barrier Reef reefs |
| Marine protected areas (Wikidata) | 183 | |
| Dive centres, shops, schools, snorkel operators (Overture) | 19,940 | With website/phone where known; 1 in 8 is in the US |
| Grid cells with dive sites | 5,896 | Species collected so far for **169 cells**: Red Sea, Maldives, Hawaii, Cairns/Great Barrier Reef |
| Species seen at those sites | 3,138 marine species | 1,676 fish, 921 corals & anemones, 328 nudibranchs, 78 cephalopods, 69 sharks & rays, 26 marine mammals |
| Species with a CC-licensed photo | ~2,200 | iNaturalist photos, up to 8 per species, licence + author stored |
| Species video clips (Commons) | 56 clips | Only 75 species checked so far; see "Known gaps" |
| Offline marine taxonomy (iNaturalist) | 44,043 species | `data/raw/inat_marine_taxa.csv` |

### Known gaps / next runs
1. **OpenStreetMap dive sites (step 1) are not collected yet.** `overpass-api.de` resets connections from
   this cloud environment's network. Run `01_dive_sites_osm.py` from another network (any laptop). OSM is
   the best source of actual named dive sites, so this is the most important gap.
2. **Species for the remaining ~5,700 cells.** `04_species_per_cell.py` with no arguments does the world
   (resumable; about 8 hours at polite request rates).
3. **Wikimedia Commons videos.** Commons rate-limits this shared cloud network. From your own machine,
   set `UA` in `scripts/common.py` to include your contact details (as Wikimedia's User-Agent policy asks)
   and run `05_species_profiles.py --commons-top 1000`.
4. Wrecks and reefs from Wikidata are "places that might be dived", not confirmed dive sites. Treat
   OSM `sport=scuba_diving` plus your own users' check-ins as the confirmed layer.

## Where does each dive centre dive? (step 7)

No open dataset lists dive centres' sites, so they're inferred from where divers log underwater life:

1. **Dive hotspots.** Marine sightings are grouped into ~1 km squares. One person logging fish, sharks/rays,
   nudibranchs or cephalopods on one day in one square counts as one **dive event**. A square with ≥3 events
   from ≥2 people is a hotspot: **56,315 worldwide**. Each has dive events, divers, species count, top 10
   species, busiest months, a sea/freshwater flag, and a name when a Wikidata wreck/reef is within 1.5 km.
2. **Logged-on-land filter.** Cameras have no GPS underwater, so many divers geotag photos at their hotel.
   Hotspots more than ~1 km inland (Natural Earth land polygons, lakes excluded) are flagged `inland` and
   not used for centres (27,100 of them, also including river and pond sightings).
3. **Centre → usual spots.** Every hotspot within 25 km (day-boat range) is scored
   `dive_events × min(1, species/30) / (1 + (km/10)²)`, so busy, species-rich spots count most and
   nearby ones are preferred. The top 10 become `usual_spots`, each with a `share` (estimated share of the
   centre's dives). Each centre also gets `named_sites_in_range` and `typical_marine_life`.
   **11,731 of 18,089 centres** have at least one spot; `water` is `sea` for 10,752.

Examples: Lembeh Strait (Indonesia) centres get nudibranchs, frogfish and coconut octopus; Baltic centres
in Germany get sea stars, plaice and eelpout; Dahab gets Red Sea anemonefish and anthias.

**Limits:** this estimates where divers go *near* a centre, not that centre's actual trip schedule.
Town-centre shops can still pick up coastal spots where people logged photos on shore (e.g. the Cairns
waterfront rather than the outer reef). Hotspot names are rare until OSM dive sites (step 1) are added.
To get real per-centre site lists you'd need the centres' own websites, or let centres and users tag
them in your app (a good feature for the app itself).

## App data format

**`app/dive_centres.json`**: `{id, name, lat, lon, category, website, phone, country, locality, water,
usual_spots: [{spot_id, name, km, dive_events, divers, species_n, best_months, share}],
named_sites_in_range: [{id, name, kind, km}], typical_marine_life: [{name, common}]}`

**`app/hotspots.geojson`**: Points with `dive_events`, `divers`, `observations`, `species_n`, `groups`,
`sea`, `inland`, `best_months`, `top_species`, optional `name` / `named_site`.


**`app/sites.geojson`**: one Point per site. Properties: `id`, `name`, `kind` (`dive_site` | `wreck` |
`reef` | `marine_protected_area` | `dive_centre`), `depth_m`, `description`, `image`, `wikipedia`,
`source`, `license`, `url`, `cell`, `species_count`, `group_counts` (e.g. `{"Fish": 412, "Nudibranchs": 30}`),
`top_species` (25 most-recorded scientific names), `nearby_centres` (up to 5, with website/phone).

**`app/species.json`**: keyed by scientific name: `common`, `summary`, `wikipedia`, `conservation`,
`photos[]` / `commons[]` (each `{type: image|video, url, license, author, page}`), `habitat` (WoRMS flags, IUCN).

**`app/game_cards.json`**: `{name, common, group, rarity: common|uncommon|rare|legendary, sites, iucn,
conservation, image, has_video}`. Rarity comes from how many cells a species appears in and how often
it's logged worldwide, so a whale shark comes out rarer than a clownfish.

## Sources

| Source | What we take | Licence | Notes |
|---|---|---|---|
| [OpenStreetMap](https://www.openstreetmap.org) via Overpass | Dive sites (`sport=scuba_diving`), dive centres, wrecks, depths | ODbL 1.0 | Attribute "© OpenStreetMap contributors"; a derived database must stay ODbL |
| [Wikidata](https://www.wikidata.org) | Dive sites, shipwrecks, reefs, MPAs, Commons image, Wikipedia link | CC0 | No attribution required |
| [iNaturalist](https://www.inaturalist.org) API + [open data on AWS](https://github.com/inaturalist/inaturalist-open-data) | Species seen near each site (research grade), photos | Data CC0/CC-BY/CC-BY-NC; **each photo has its own licence** | Only CC-licensed photos are kept; licence and attribution are stored per photo |
| [OBIS](https://obis.org) | Species checklists from scientific surveys, WoRMS IDs, IUCN category | Per dataset: CC0 / CC-BY / CC-BY-NC | Cite OBIS and the datasets |
| [Wikimedia Commons](https://commons.wikimedia.org) | More images and **video clips** per species | Per file (mostly CC-BY-SA / CC-BY / PD) | Show author and licence next to the file |
| Wikipedia (via iNaturalist) | Short species summary | CC BY-SA 4.0 | Link back to the article |

### Licensing rules for the app
* **Commercial app?** Leave out media marked `cc-by-nc*` / `cc-by-nd*` (filter on `license`).
  Everything else is fine with attribution.
* Store and show `author` + `license` + link for every photo or video.
* OSM data: show "© OpenStreetMap contributors" on the map.
* Prefer linking to (hot-loading) media URLs over re-hosting until you decide on a storage plan.

### Other sources to consider later
These are open but this environment can't reach them yet, or they need an account or key:
* **GBIF** (api.gbif.org): 2.5B+ occurrences, also mirrored on AWS (`gbif-open-data-*` S3 buckets)
* **FishBase / SeaLifeBase**: depth range, size, behaviour, danger to divers (CC-BY-NC; use the `rfishbase` parquet exports)
* **WoRMS**: authoritative marine taxonomy (CC-BY)
* **Reef Life Survey**: diver-run transect surveys of fish at 3,000+ reef sites (CC-BY), excellent for "what you'll see"
* **NOAA ERDDAP / Copernicus Marine**: sea temperature, currents, visibility (chlorophyll) for dive planning
* **NOAA Coral Reef Watch**: bleaching alerts
* **GEBCO**: bathymetry (depth) grid
* **Allen Coral Atlas**: reef habitat maps (CC-BY)
* **Protected Planet (WDPA)**: marine protected areas (free for non-commercial use; commercial use needs a licence)
* **Wikimedia Commons categories** such as "Videos of fish" and "Underwater videos", for bulk video harvesting
