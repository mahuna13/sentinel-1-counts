"""Item lists from the Microsoft Planetary Computer catalogue.

Only item metadata and footprints are downloaded; no pixels are read. The world
is searched by date, in the windows the sensor sets, and each year is saved as
one GeoParquet in ``data/items/<sensor>``.
"""
from __future__ import annotations

import calendar
import time
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import pandas as pd
import shapely

from s1_counts import paths
from s1_counts.sensors import Sensor

URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
THREADS = 16


def windows(year: int, starts) -> list[tuple[str, str]]:
    """(start, end) dates covering the year; a window starts on each day of the month in ``starts``."""
    out = []
    for m in range(1, 13):
        last = calendar.monthrange(year, m)[1]
        days = [d for d in starts if d <= last]
        out += [(f"{year}-{m:02d}-{a:02d}", f"{year}-{m:02d}-{b:02d}") for a, b in zip(days, [d - 1 for d in days[1:]] + [last])]
    return out


def search_window(sensor: Sensor, start: str, end: str, tries: int = 6) -> pd.DataFrame:
    """Items whose datetime falls in start..end (whole days, UTC); footprint as WKB."""
    import pystac_client

    wanted = ["datetime", "platform", *sensor.properties.values()]
    fields = dict(include=["id", "geometry", *(f"properties.{p}" for p in wanted)], exclude=["assets", "links", "bbox"])
    for k in range(tries):
        try:
            cat = pystac_client.Client.open(URL)
            found = cat.search(collections=[sensor.collection], datetime=f"{start}/{end}", limit=1000, fields=fields)
            rows = []
            for d in found.items_as_dicts():
                p = d["properties"]
                rows.append(dict(id=d["id"], datetime=p["datetime"], date=p["datetime"][:10],
                                 # the catalogue mixes "SENTINEL-1A" and "sentinel-1a" from 2025
                                 platform=p.get("platform", "").upper().replace("SENTINEL-", "S"),
                                 **{column: p.get(name) for column, name in sensor.properties.items()},
                                 wkb=shapely.to_wkb(shapely.geometry.shape(d["geometry"]))))
            return pd.DataFrame(rows, columns=["id", "datetime", "date", "platform", *sensor.properties, "wkb"])
        except Exception as e:  # noqa: BLE001  (network errors of several kinds; start the window again)
            if k == tries - 1:
                raise
            print(f"  {start}: {type(e).__name__}, retry {k + 1}", flush=True)
            time.sleep(15 * (k + 1))


def _part(job) -> int:
    """Download one window unless it is already on disk; number of new items."""
    sensor, (start, end) = job
    path = paths.items(sensor.key, 0).parent / "parts" / f"{start}.parquet"
    if path.exists():
        return 0
    df = search_window(sensor, start, end)
    tmp = path.with_suffix(".tmp")
    df.to_parquet(tmp, index=False)
    tmp.rename(path)
    return len(df)


def search(sensor: Sensor, years, threads: int = THREADS) -> None:
    """Download the item lists of the years that are not on disk yet (resumable)."""
    years = [y for y in years if not paths.items(sensor.key, y).exists()]
    if not years:
        return
    parts = paths.items(sensor.key, 0).parent / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    todo = [w for y in years for w in windows(y, sensor.window_starts)]
    t0, n, step = time.time(), 0, max(1, len(todo) // 60)
    with ThreadPoolExecutor(threads) as ex:
        for i, k in enumerate(ex.map(_part, [(sensor, w) for w in todo])):
            n += k
            if (i + 1) % step == 0:
                print(f"  search {i + 1}/{len(todo)} windows, {n} items, {time.time() - t0:.0f}s", flush=True)
    for y in years:
        files = [parts / f"{start}.parquet" for start, _ in windows(y, sensor.window_starts)]
        df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True).drop_duplicates("id")
        g = gpd.GeoDataFrame(df.drop(columns="wkb"), geometry=shapely.from_wkb(df.wkb.to_numpy()), crs="EPSG:4326")
        g.to_parquet(paths.items(sensor.key, y), index=False)
        for f in files:
            f.unlink()
        print(f"  {y}: {len(g)} items {g.platform.value_counts().to_dict()}", flush=True)
    if not any(parts.iterdir()):
        parts.rmdir()


def load(sensor: Sensor, year: int) -> gpd.GeoDataFrame:
    """Items of one year that have a footprint and that the sensor keeps."""
    g = gpd.read_parquet(paths.items(sensor.key, year))
    return g[g.geometry.notna() & sensor.keep(g)].reset_index(drop=True)


def satellites(sensor: Sensor) -> tuple[str, ...]:
    """Every satellite in the item lists on disk, e.g. ("S1A", "S1B", "S1C")."""
    found = set()
    for path in paths.items(sensor.key, 0).parent.glob("items_????.parquet"):
        found.update(pd.read_parquet(path, columns=["platform"]).platform.unique())
    return tuple(sorted(found))
