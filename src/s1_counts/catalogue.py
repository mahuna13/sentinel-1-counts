"""Sentinel-1 item lists from the Microsoft Planetary Computer catalogue.

Only item metadata and footprints of the ``sentinel-1-rtc`` collection are
downloaded; no pixels are read. The world is searched by date, three windows
a month, and each year is saved as one GeoParquet in ``data/items``.
"""
from __future__ import annotations

import calendar
import time
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import pandas as pd
import shapely

from s1_counts.paths import ITEMS

URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "sentinel-1-rtc"
ORBITS = ("ascending", "descending")
COLUMNS = ["id", "datetime", "date", "orbit", "platform", "relative_orbit", "mode", "wkb"]
THREADS = 12


def windows(year: int) -> list[tuple[str, str]]:
    """(start, end) dates covering the year, three windows a month."""
    out = []
    for m in range(1, 13):
        last = calendar.monthrange(year, m)[1]
        out += [(f"{year}-{m:02d}-{a:02d}", f"{year}-{m:02d}-{b:02d}") for a, b in ((1, 10), (11, 20), (21, last))]
    return out


def search_window(start: str, end: str, tries: int = 6) -> pd.DataFrame:
    """Items whose datetime falls in start..end (whole days, UTC); footprint as WKB."""
    import pystac_client

    for k in range(tries):
        try:
            cat = pystac_client.Client.open(URL)
            rows = []
            for d in cat.search(collections=[COLLECTION], datetime=f"{start}/{end}", limit=1000).items_as_dicts():
                p = d["properties"]
                rows.append(dict(id=d["id"], datetime=p["datetime"], date=p["datetime"][:10],
                                 orbit=p.get("sat:orbit_state"),
                                 # the catalogue mixes "SENTINEL-1A" and "sentinel-1a" from 2025
                                 platform=p.get("platform", "").upper().replace("SENTINEL-", "S"),
                                 relative_orbit=p.get("sat:relative_orbit"), mode=p.get("sar:instrument_mode"),
                                 wkb=shapely.to_wkb(shapely.geometry.shape(d["geometry"]))))
            return pd.DataFrame(rows, columns=COLUMNS)
        except Exception as e:  # noqa: BLE001  (network errors of several kinds; start the window again)
            if k == tries - 1:
                raise
            print(f"  {start}: {type(e).__name__}, retry {k + 1}", flush=True)
            time.sleep(15 * (k + 1))


def _part(window: tuple[str, str]) -> int:
    """Download one window unless it is already on disk; number of new items."""
    path = ITEMS / "parts" / f"{window[0]}.parquet"
    if path.exists():
        return 0
    df = search_window(*window)
    tmp = path.with_suffix(".tmp")
    df.to_parquet(tmp, index=False)
    tmp.rename(path)
    return len(df)


def search(years, threads: int = THREADS) -> None:
    """Download the item lists of the years that are not on disk yet (resumable)."""
    years = [y for y in years if not (ITEMS / f"items_{y}.parquet").exists()]
    if not years:
        return
    parts = ITEMS / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    todo = [w for y in years for w in windows(y)]
    t0, n = time.time(), 0
    with ThreadPoolExecutor(threads) as ex:
        for i, k in enumerate(ex.map(_part, todo)):
            n += k
            if (i + 1) % 12 == 0:
                print(f"  search {i + 1}/{len(todo)} windows, {n} items, {time.time() - t0:.0f}s", flush=True)
    for y in years:
        files = [parts / f"{start}.parquet" for start, _ in windows(y)]
        df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True).drop_duplicates("id")
        g = gpd.GeoDataFrame(df.drop(columns="wkb"), geometry=shapely.from_wkb(df.wkb.to_numpy()), crs="EPSG:4326")
        g.to_parquet(ITEMS / f"items_{y}.parquet", index=False)
        for f in files:
            f.unlink()
        print(f"  {y}: {len(g)} items {g.platform.value_counts().to_dict()}", flush=True)
    if not any(parts.iterdir()):
        parts.rmdir()


def load(year: int) -> gpd.GeoDataFrame:
    """Items of one year that have a footprint and an orbit direction."""
    g = gpd.read_parquet(ITEMS / f"items_{year}.parquet")
    return g[g.orbit.isin(ORBITS) & g.geometry.notna()].reset_index(drop=True)


def satellites() -> tuple[str, ...]:
    """Every satellite in the item lists on disk, e.g. ("S1A", "S1B", "S1C")."""
    found = set()
    for path in ITEMS.glob("items_????.parquet"):
        found.update(pd.read_parquet(path, columns=["platform"]).platform.unique())
    return tuple(sorted(found))
