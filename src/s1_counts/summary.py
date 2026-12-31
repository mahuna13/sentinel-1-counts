"""Land statistics per country and region from the count maps.

Countries are Natural Earth 10 m admin 0 (downloaded on first use), rasterised
on the grid of the count maps. Shares and means are area-weighted (cos-latitude).
"""
from __future__ import annotations

import urllib.request

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

from s1_counts.counts import HEIGHT, RES, TRANSFORM, WIDTH, write_tif
from s1_counts.paths import DATA
from s1_counts.sensors import Sensor

BOUNDARIES_URL = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip"


def country_raster() -> tuple[np.ndarray, pd.DataFrame]:
    """Country code per pixel (0 = none) and the code table; cached in ``data``."""
    tif, csv = DATA / "countries.tif", DATA / "countries.csv"
    if tif.exists() and csv.exists():
        with rasterio.open(tif) as r:
            return r.read(1), pd.read_csv(csv)
    zipped = DATA / "ne_10m_admin_0_countries.zip"
    if not zipped.exists():
        urllib.request.urlretrieve(BOUNDARIES_URL, zipped)
    g = gpd.read_file(f"zip://{zipped}")[["ADM0_A3", "NAME", "CONTINENT", "geometry"]]
    tab = pd.DataFrame(dict(code=np.arange(1, len(g) + 1), adm0_a3=g.ADM0_A3, name=g.NAME, continent=g.CONTINENT))
    a = rasterize(zip(g.geometry, tab.code), out_shape=(HEIGHT, WIDTH), transform=TRANSFORM, fill=0, dtype="uint16")
    write_tif(tif, a[None], ("country_code",), dict(source="Natural Earth 10 m admin 0 countries"))
    tab.to_csv(csv, index=False)
    return a, tab


def by_country(a: np.ndarray, names, sensor: Sensor, codes: np.ndarray, tab: pd.DataFrame, year: int) -> pd.DataFrame:
    """One row per country: land area, share of land in each of the sensor's classes, mean dates.

    ``a`` holds the bands ``names``."""
    n = int(tab.code.max()) + 1
    acc: dict[str, np.ndarray] = {}
    lat = 90 - RES * (np.arange(HEIGHT) + 0.5)
    km2 = (RES * 111.32) ** 2 * np.cos(np.deg2rad(lat))
    used = sensor.bands(())
    step = 1000
    for r0 in range(0, HEIGHT, step):
        c = codes[r0:r0 + step]
        land = c > 0
        if not land.any():
            continue
        w = np.broadcast_to(km2[r0:r0 + step, None], c.shape)[land]
        band = {k: a[names.index(k), r0:r0 + step][land] for k in used}
        values = dict(area=1.0, **sensor.classes(band), **{f"sum_{k}": band[v] for k, v in sensor.means.items()})
        for k, v in values.items():
            acc[k] = acc.get(k, 0) + np.bincount(c[land], weights=w * v, minlength=n)
    s = pd.DataFrame(acc).iloc[1:].reset_index(drop=True)
    out = tab[["adm0_a3", "name", "continent"]].copy()
    out.insert(0, "year", year)
    out["land_km2"] = s.area
    for k in s.columns.drop("area"):
        if k.startswith("sum_"):
            out[k.replace("sum_", "mean_")] = s[k] / s.area
        else:
            out[f"share_{k}"] = s[k] / s.area
    column, top, bottom = sensor.ratio
    out[column] = s[f"sum_{top}"] / sum(s[f"sum_{k}"] for k in bottom)
    return out[out.land_km2 > 0]


def by_region(countries: pd.DataFrame, sensor: Sensor) -> pd.DataFrame:
    """The same statistics for the world and per continent, per year.

    Antarctica is left out. Natural Earth files all of Russia under Europe; it
    is kept as its own region here."""
    d = countries[countries.adm0_a3 != "ATA"].copy()
    d.loc[d.adm0_a3 == "RUS", "continent"] = "Russia"
    cols = [c for c in d.columns if c.startswith(("share_", "mean_"))]
    column, top, bottom = sensor.ratio
    groups = [((y, "World"), g) for y, g in d.groupby("year")] + list(d.groupby(["year", "continent"]))
    rows = []
    for (year, region), g in groups:
        w = g.land_km2
        r = dict(year=year, region=region, land_km2=w.sum(), **{c: (g[c] * w).sum() / w.sum() for c in cols})
        r[column] = r[f"mean_{top}"] / sum(r[f"mean_{k}"] for k in bottom)
        rows.append(r)
    return pd.DataFrame(rows).sort_values(["region", "year"]).reset_index(drop=True)
