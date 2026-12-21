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

## App data format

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
