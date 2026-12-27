"""Command line: ``s1-counts build``, then ``figure``, ``dashboard`` and ``extract``."""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

YEARS = tuple(range(2017, 2026))
WORKERS = min(32, os.cpu_count() or 1)


def build(years, workers: int = WORKERS, force: bool = False) -> None:
    """Search the catalogue, write the count maps, update the summary tables."""
    import pandas as pd
    import rasterio

    from s1_counts import catalogue, counts, summary
    from s1_counts.paths import DATA, RESULTS, count_map

    DATA.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    catalogue.search(years)
    names = counts.band_names(catalogue.satellites())
    codes, tab = summary.country_raster()
    table = RESULTS / "by_country.csv"
    rows = [pd.read_csv(table).query("year not in @years")] if table.exists() else []
    for year in years:
        t0, path = time.time(), count_map(year)
        if path.exists() and not force:
            with rasterio.open(path) as r:
                a = r.read()
        else:
            a = counts.count(catalogue.load(year), names, workers)
            counts.write_tif(path, a, names, dict(
                year=str(year), source=f"{catalogue.COLLECTION} item footprints, Microsoft Planetary Computer",
                definition="acquisitions = distinct (UTC date, orbit direction) pairs whose footprint covers "
                           "the pixel centre"))
        rows.append(summary.by_country(a, codes, tab, year))
        print(f"  {year}: {time.time() - t0:.0f}s, {path.stat().st_size / 1e6:.0f} MB", flush=True)
        del a
    pd.concat(rows, ignore_index=True).sort_values(["adm0_a3", "year"]).to_csv(table, index=False, float_format="%.5g")
    # regions from the table as written, so they do not depend on which years were rebuilt in this run
    summary.by_region(pd.read_csv(table)).to_csv(RESULTS / "by_region.csv", index=False, float_format="%.5g")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="s1-counts", description="Worldwide Sentinel-1 acquisition counts per year.")
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="search the catalogue, write count maps and summary tables")
    b.add_argument("--years", type=int, nargs="+", default=list(YEARS), help="default: 2017 to 2025")
    b.add_argument("--workers", type=int, default=WORKERS, help=f"parallel tiles (default {WORKERS})")
    b.add_argument("--force", action="store_true", help="rebuild count maps that already exist")
    sub.add_parser("figure", help="draw results/overview.png from the count maps")
    sub.add_parser("dashboard", help="write the data of the web dashboard to docs/data")
    e = sub.add_parser("extract", help="cut the maps of a country, a continent or a box out of the world maps")
    e.add_argument("--countries", nargs="+", default=[], metavar="COUNTRY", help="codes or names, e.g. BRA or Brazil")
    e.add_argument("--continent", help='e.g. "South America"')
    e.add_argument("--bbox", type=float, nargs=4, metavar=("LON_MIN", "LAT_MIN", "LON_MAX", "LAT_MAX"),
                   help="a box, alone or to keep only the part of the countries inside it")
    e.add_argument("--years", type=int, nargs="+", help="default: every year built")
    e.add_argument("--bands", nargs="+", help="default: all; e.g. total ascending descending")
    e.add_argument("--no-clip", action="store_true", help="keep the counts outside the chosen countries")
    e.add_argument("--out", type=Path, help="folder to write to (default: data/regions/NAME)")
    args = ap.parse_args(argv)
    if args.command == "build":
        build(args.years, args.workers, args.force)
    elif args.command == "figure":
        from s1_counts import figure

        figure.plot()
    elif args.command == "dashboard":
        from s1_counts import dashboard

        dashboard.build()
    else:
        from s1_counts import regions
        from s1_counts.paths import DATA, years_built

        name = "_".join([args.continent or "", *args.countries] if args.continent or args.countries else ["box"])
        out = args.out or DATA / "regions" / name.strip("_").lower().replace(" ", "_")
        regions.extract(out, args.years or years_built(), args.countries, args.continent, args.bbox, args.bands,
                        not args.no_clip)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
