# sentinel-1-counts

Worldwide maps of how many Sentinel-1 dates cover each 0.01° pixel in a year,
2017–2025: in total, by orbit direction (ascending, descending) and by
satellite (S1A, S1B, S1C). The maps are built from catalogue footprints only.
No imagery is read, so all nine years take about fifteen minutes and 0.8 GB.

**Dashboard:** <https://mahuna13.github.io/sentinel-1-counts/> shows every year on a
map, with the tables per region and country.

![S1 dates per year](results/overview.png)

## Results (land without Antarctica, 134.8 million km²)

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

## Run it

```bash
git clone https://github.com/mahuna13/sentinel-1-counts.git && cd sentinel-1-counts
pip install -e .          # Python 3.10 or later; dependencies are in pyproject.toml

s1-counts build           # search the catalogue, write the maps and tables for 2017–2025
s1-counts figure          # redraw results/overview.png
s1-counts dashboard       # rewrite the dashboard data in docs/data
s1-counts extract --countries BRA    # cut one country out of the world maps (see below)
```

No account or key is needed; the catalogue and the country boundaries are
public and are downloaded on first use.

| Option of `build` | Effect |
|---|---|
| `--years 2026` | build these years only, for example to add a year; the tables keep the other years |
| `--workers 8` | parallel tiles (default: up to 32). Each year needs about 10 GB of memory |
| `--force` | rebuild count maps that already exist |

A second run does only what is missing: a year whose item list is on disk is
not searched again, and a year whose map exists is not rebuilt. An interrupted
search resumes where it stopped.

Timing on a 32-worker run: the search takes about 7 minutes for 2.46 million
items, then each year's map takes 40–50 seconds.

## One country, a continent or a box

`extract` cuts a region out of the world maps and writes
`data/regions/NAME/s1_counts_YYYY.tif`, on the same grid and with the same
bands, in a few seconds:

```bash
s1-counts extract --countries BRA                        # by code or by name
s1-counts extract --continent "South America" --bands total
s1-counts extract --countries SUR GUY FRA --bbox -62 1 -51 9 --out ../guianas
s1-counts extract --bbox -48 -22 -40 -14 --years 2023    # a box, nothing clipped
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
| `data/items/items_YYYY.parquet` | GeoParquet, one row per catalogue item: id, datetime, orbit direction, satellite, relative orbit, mode, footprint |
| `data/countries.tif`, `data/countries.csv` | Natural Earth country code per pixel on the same grid, and the code table |
| `results/by_country.csv` | per country and year: land area, share of land with no S1, ascending only, descending only and both; mean dates; ascending share of dates |
| `results/by_region.csv` | the same for the world and per continent (Russia separate, Antarctica left out) |
| `results/overview.png` | all dates, ascending and descending for each year, land only |

| `docs/data/` | the dashboard's data: one 4096 × 4096 image per year (about 10 km a pixel), country codes and outlines, and the tables as JSON |

`data/` is not tracked in git, because the build recreates it. `results/` and
`docs/` are tracked.

## Dashboard

`docs/` is a static page with no build step and no external map service; it
is served by GitHub Pages from the `docs` folder of `main`. To look at it
locally:

```bash
python -m http.server -d docs      # then open http://localhost:8000
```

The page draws the counts itself from the yearly images, in which ascending
and descending counts are packed into the colour channels, so pointing at the
map gives the exact counts at that pixel. After `s1-counts build` for a new
year, run `s1-counts dashboard` and commit `docs/data`.

## Method

- **Source:** item footprints of the Microsoft Planetary Computer
  `sentinel-1-rtc` collection, searched by date for the whole world.
- **One date** is one (UTC date, orbit direction) pair whose footprint covers
  the pixel centre. Overlapping frames of one pass count once, so
  `total = ascending + descending`.
- **Grid:** EPSG:4326, 0.01°, 36,000 × 18,000 pixels from 180°W, 90°N.
  Footprints that cross the date line are counted on both sides of it.
- **Not clipped to land.** Use `countries.tif` to mask the counts or to pick a
  country.
- **Countries:** Natural Earth 10 m admin 0, version 5.1.1. Shares and means in
  the tables are area-weighted.

## Code

| Module | Job |
|---|---|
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
- The collection holds only the IW mode, so areas imaged in the wide-swath
  (EW) mode, mostly polar, show as zero.
- At high latitudes footprints are drawn with straight edges in longitude and
  latitude, which is an approximation.
- 2021 includes the S1B failure of 23 December 2021; 2025 includes the start
  of S1C.

## Licence

The code is under the MIT licence (see `LICENSE`).
