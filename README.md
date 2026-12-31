# sentinel-1-counts

Worldwide maps of how many Sentinel-1 and Sentinel-2 dates cover each 0.01°
pixel in a year:

- **Sentinel-1, 2017–2025:** in total, by orbit direction (ascending,
  descending) and by satellite (S1A, S1B, S1C).
- **Sentinel-2, 2018–2025:** in total, on low-cloud dates only, and by
  satellite (S2A, S2B, S2C).

The maps are built from catalogue footprints only. No imagery is read, so
Sentinel-1 takes about fifteen minutes and 0.8 GB, and Sentinel-2 about
two hours and 6 GB.

**Dashboard:** <https://mahuna13.github.io/sentinel-1-counts/> shows every year of
both sensors on a map, with the tables per region and country.

## Results (land without Antarctica, 134.8 million km²)

### Sentinel-1

![S1 dates per year](results/s1/overview.png)

| | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|
| Catalogue items | 285,542 | 314,350 | 335,278 | 334,578 | 328,632 | 191,783 | 188,971 | 176,090 | 307,422 |
| Satellites | S1A, S1B | S1A, S1B | S1A, S1B | S1A, S1B | S1A, S1B | S1A | S1A | S1A | S1A, S1C |
| No S1 (% of land) | 0.1 | 0.3 | 0.4 | 0.2 | 0.3 | 23.8 | 24.5 | 24.0 | 0.6 |
| Ascending only (%) | 18.8 | 18.8 | 19.2 | 18.7 | 19.9 | 20.2 | 20.1 | 20.1 | 19.1 |
| Descending only (%) | 33.5 | 34.0 | 31.4 | 32.8 | 32.8 | 23.7 | 23.9 | 23.7 | 31.7 |
| Both directions (%) | 47.5 | 47.0 | 49.0 | 48.3 | 47.0 | 32.3 | 31.5 | 32.1 | 48.6 |
| Mean dates per year | 58.7 | 59.7 | 62.1 | 64.6 | 64.2 | 36.7 | 36.4 | 33.8 | 59.6 |

Share of land with no S1 in 2023, by region: Russia 74 %, Oceania 30 %, Africa
26 %, South America 17 %, North America 12 %, Asia 12 %, Europe without Russia
0 %. The largest areas are in Russia, Canada, Australia, Sudan, Kazakhstan,
Libya, Algeria, Angola and Mongolia.

### Sentinel-2

![S2 dates per year](results/s2/overview.png)

| | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|
| Catalogue items | 3,669,163 | 3,844,166 | 3,947,508 | 3,935,552 | 5,614,567 | 7,082,279 | 4,235,842 | 5,022,369 |
| Satellites | S2A, S2B | S2A, S2B | S2A, S2B | S2A, S2B | S2A, S2B | S2A, S2B | S2A, S2B | S2A, S2B, S2C |
| No S2 (% of land) | 0.03 | 0.02 | 0.03 | 0.03 | 0.01 | 0.01 | 0.01 | 0.01 |
| No low-cloud date (%) | 0.3 | 0.3 | 0.2 | 0.4 | 0.6 | 0.4 | 0.5 | 0.5 |
| 1–11 low-cloud dates (%) | 8.8 | 8.2 | 7.7 | 8.6 | 9.6 | 8.1 | 8.2 | 7.8 |
| 12 or more low-cloud dates (%) | 90.8 | 91.6 | 92.1 | 90.9 | 89.7 | 91.5 | 91.2 | 91.6 |
| Mean dates per year | 99.5 | 102.1 | 103.3 | 99.6 | 103.0 | 102.8 | 101.9 | 119.2 |
| Mean low-cloud dates | 40.1 | 41.1 | 41.8 | 40.0 | 37.1 | 38.3 | 36.9 | 43.6 |

A low-cloud date is a date with a scene whose whole 110 km tile is under 20 %
cloud. Sentinel-2 images almost all land every year, so what varies is how
often the view is clear. Share of land with fewer than 12 low-cloud dates in
2023, by region: South America 23 %, Asia 10 %, Africa 8 %, Europe without
Russia 8 %, Oceania 6 %, North America 3 %, Russia 1 %. It is above 90 % in
Gabon, Malaysia, Ecuador and Papua New Guinea, and the largest areas are in
Brazil, Indonesia, Colombia, China and the Democratic Republic of the Congo.

## Run it

```bash
git clone https://github.com/mahuna13/sentinel-1-counts.git && cd sentinel-1-counts
pip install -e .          # Python 3.10 or later; dependencies are in pyproject.toml

s1-counts build                 # Sentinel-1: search the catalogue, write the maps and tables for 2017–2025
s1-counts build --sensor s2     # Sentinel-2, 2018–2025
s1-counts figure                # redraw results/<sensor>/overview.png
s1-counts dashboard             # rewrite the dashboard data in docs/data
s1-counts extract --countries BRA    # cut one country out of the world maps (see below)
```

`build` and `extract` work on Sentinel-1 unless `--sensor s2` is given;
`figure` and `dashboard` cover every sensor whose maps are built.

No account or key is needed; the catalogue and the country boundaries are
public and are downloaded on first use.

| Option of `build` | Effect |
|---|---|
| `--years 2026` | build these years only, for example to add a year; the tables keep the other years |
| `--workers 8` | parallel tiles (default: up to 32). A Sentinel-1 year needs about 10 GB of memory, a Sentinel-2 year up to 45 GB |
| `--force` | rebuild count maps that already exist |

A second run does only what is missing: a year whose item list is on disk is
not searched again, and a year whose map exists is not rebuilt. An interrupted
search resumes where it stopped.

Timing on a 32-worker run: for Sentinel-1 the search takes about 7 minutes
for 2.46 million items, then each year's map takes 40–50 seconds. For
Sentinel-2 the search takes about 90 minutes for 37.4 million items, then each
year's map takes 85–125 seconds.

## One country, a continent or a box

`extract` cuts a region out of the world maps and writes
`data/regions/NAME/s1_counts_YYYY.tif` (`s2_counts_YYYY.tif` with
`--sensor s2`), on the same grid and with the same bands, in a few seconds:

```bash
s1-counts extract --countries BRA                        # by code or by name
s1-counts extract --continent "South America" --bands total
s1-counts extract --countries SUR GUY FRA --bbox -62 1 -51 9 --out ../guianas
s1-counts extract --bbox -48 -22 -40 -14 --years 2023    # a box, nothing clipped
s1-counts extract --sensor s2 --countries BRA --bands total low_cloud
```

- Counts outside the chosen countries are set to 0; `--no-clip` keeps them.
- `--bbox` together with countries keeps only the part of those countries
  inside the box. That is how to get French Guiana without the rest of France.
- Codes, names and continents are those of `data/countries.csv`.
- A country that crosses the date line (Russia, Fiji, the United States) gets
  a window as wide as the world.

## What it writes

| File | Content |
|---|---|
| `data/s1_counts_YYYY.tif` | uint16 cloud-optimised GeoTIFF, 38–62 MB a year. Bands `total`, `ascending`, `descending`, `S1A`, `S1B`, `S1C` (named in the band descriptions); overviews to 1/64 |
| `data/s2_counts_YYYY.tif` | the same for Sentinel-2, 100–117 MB a year. Bands `total`, `low_cloud`, `S2A`, `S2B`, `S2C` |
| `data/items/s1/items_YYYY.parquet` | GeoParquet, one row per catalogue item: id, datetime, orbit direction, satellite, relative orbit, mode, footprint |
| `data/items/s2/items_YYYY.parquet` | the same for Sentinel-2: id, datetime, satellite, relative orbit, tile, cloud cover, footprint |
| `data/countries.tif`, `data/countries.csv` | Natural Earth country code per pixel on the same grid, and the code table |
| `results/s1/by_country.csv` | per country and year: land area, share of land with no S1, ascending only, descending only and both; mean dates; ascending share of dates |
| `results/s2/by_country.csv` | per country and year: land area, share of land with no S2, with no low-cloud date, with 1–11 and with 12 or more low-cloud dates; mean dates and mean low-cloud dates; low-cloud share of dates |
| `results/<sensor>/by_region.csv` | the same for the world and per continent (Russia separate, Antarctica left out) |
| `results/<sensor>/overview.png` | one row of maps per year, land only: all dates, ascending and descending for Sentinel-1; all dates and low-cloud dates for Sentinel-2 |
| `docs/data/` | the dashboard's data: per sensor one 4096 × 4096 image per year (about 10 km a pixel) and the tables as JSON, plus country codes and outlines |

`data/` is not tracked in git, because the build recreates it. `results/` and
`docs/` are tracked.

## Dashboard

`docs/` is a static page with no build step and no external map service; it
is served by GitHub Pages from the `docs` folder of `main`. To look at it
locally:

```bash
python -m http.server -d docs      # then open http://localhost:8000
```

The page draws the counts itself from the yearly images, in which two counts
are packed into the colour channels (ascending and descending for Sentinel-1,
all and low-cloud dates for Sentinel-2), so pointing at the map gives the
exact counts at that pixel. `#s2` at the end of the address opens it on
Sentinel-2. After `s1-counts build` for a new year, run `s1-counts dashboard`
and commit `docs/data`.

## Method

- **Source:** item footprints of the Microsoft Planetary Computer
  `sentinel-1-rtc` and `sentinel-2-l2a` collections, searched by date for the
  whole world.
- **One Sentinel-1 date** is one (UTC date, orbit direction) pair whose
  footprint covers the pixel centre. Overlapping frames of one pass count
  once, so `total = ascending + descending`.
- **One Sentinel-2 date** is one UTC date on which a footprint covers the
  pixel centre. Overlapping tiles and reprocessed copies of a scene count
  once. Sentinel-2 images on the descending pass only, so there is no split
  by direction.
- **A low-cloud date** is a Sentinel-2 date with a scene whose cloud cover in
  the catalogue (`eo:cloud_cover`) is under 20 %. That figure is for the
  scene's whole 110 km tile, not for the pixel.
- **Grid:** EPSG:4326, 0.01°, 36,000 × 18,000 pixels from 180°W, 90°N.
  Footprints that cross the date line are counted on both sides of it.
- **Not clipped to land.** Use `countries.tif` to mask the counts or to pick a
  country.
- **Countries:** Natural Earth 10 m admin 0, version 5.1.1. Shares and means in
  the tables are area-weighted.

## Code

| Module | Job |
|---|---|
| `sensors.py` | what differs between the sensors: collection, what one date is, bands, summary classes |
| `catalogue.py` | search the catalogue, save one item list per year |
| `counts.py` | footprints to count maps, written as GeoTIFF |
| `summary.py` | country raster; statistics per country and region |
| `figure.py` | overview figure |
| `dashboard.py` | data for the page in `docs/` |
| `regions.py` | cut a country, a continent or a box out of the world maps |
| `__main__.py` | the `s1-counts` command |

## Limits

- The maps show what the Planetary Computer catalogue holds; other archives
  may differ.
- Footprints, not pixels: a date counts where the scene outline covers the
  pixel, whether or not the pixel has valid data.
- At high latitudes footprints are drawn with straight edges in longitude and
  latitude, which is an approximation.

Sentinel-1:

- The collection holds only the IW mode, so areas imaged in the wide-swath
  (EW) mode, mostly polar, show as zero.
- 2021 includes the S1B failure of 23 December 2021; 2025 includes the start
  of S1C.

Sentinel-2:

- Low-cloud dates are a guide to how often the ground was seen, not a count
  of clear views of the pixel: the cloud cover is one number per 110 km tile,
  so a pixel can be under cloud on a low-cloud date and clear on another date.
  Counting clear views per pixel needs the imagery.
- The catalogue has days with no scenes at all: 9–12 March 2018, 22 June and
  31 October 2019, and 14, 15 and 17–19 September 2024. About 60 more days
  hold under half the usual number, 22 of them in 2021. A date missing from
  the catalogue is missing from the counts.
- From March 2022 to February 2024 the catalogue holds many scenes twice,
  as originally processed and reprocessed (28 % of items in 2022, 42 % in
  2023). They fall on the same date, so the counts are not inflated.
- The catalogue holds no scenes for the tiles that straddle the 180° meridian
  north of 65°N in 2018, 2020 and 2021, so a strip of Chukotka and Wrangel
  Island about 30 km wide (22,000 km²) shows as zero in those years.
- Land north of about 82.8°N (20,000 km² of Greenland and Canada) is beyond
  the Sentinel-2 orbit and always zero.
- 2018 is the first year built. The catalogue is nearly empty for 2015 and
  partial for 2016 and 2017.
- 2025 includes the start of S2C and the end of routine S2A operations.

## Licence

The code is under the MIT licence (see `LICENSE`).
