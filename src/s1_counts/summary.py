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

BOUNDARIES_URL = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip"
CLASSES = ("none", "asc_only", "desc_only", "both")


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


def by_country(a: np.ndarray, codes: np.ndarray, tab: pd.DataFrame, year: int) -> pd.DataFrame:
    """One row per country: land area, share of land in each coverage class, mean dates.

    ``a`` holds the bands total, ascending, descending first."""
    n = int(tab.code.max()) + 1
    acc = {k: np.zeros(n) for k in ("area", *CLASSES, "sum_total", "sum_asc", "sum_desc")}
    lat = 90 - RES * (np.arange(HEIGHT) + 0.5)
    km2 = (RES * 111.32) ** 2 * np.cos(np.deg2rad(lat))
    step = 1000
    for r0 in range(0, HEIGHT, step):
        c = codes[r0:r0 + step]
        land = c > 0
        if not land.any():
            continue
        w = np.broadcast_to(km2[r0:r0 + step, None], c.shape)[land]
        total, asc, desc = (a[i, r0:r0 + step][land] for i in range(3))
        for k, v in (("area", 1.0), ("none", total == 0), ("asc_only", (asc > 0) & (desc == 0)),
                     ("desc_only", (desc > 0) & (asc == 0)), ("both", (asc > 0) & (desc > 0)),
                     ("sum_total", total), ("sum_asc", asc), ("sum_desc", desc)):
            acc[k] += np.bincount(c[land], weights=w * v, minlength=n)
    s = pd.DataFrame(acc).iloc[1:].reset_index(drop=True)
    out = tab[["adm0_a3", "name", "continent"]].copy()
    out.insert(0, "year", year)
    out["land_km2"] = s.area
    for k in CLASSES:
        out[f"share_{k}"] = s[k] / s.area
    for k in ("total", "asc", "desc"):
        out[f"mean_{k}"] = s[f"sum_{k}"] / s.area
    out["asc_share_of_dates"] = s.sum_asc / (s.sum_asc + s.sum_desc)
    return out[out.land_km2 > 0]


def by_region(countries: pd.DataFrame) -> pd.DataFrame:
    """The same statistics for the world and per continent, per year.

    Antarctica is left out. Natural Earth files all of Russia under Europe; it
    is kept as its own region here."""
    d = countries[countries.adm0_a3 != "ATA"].copy()
    d.loc[d.adm0_a3 == "RUS", "continent"] = "Russia"
    cols = [c for c in d.columns if c.startswith(("share_", "mean_"))]
    groups = [((y, "World"), g) for y, g in d.groupby("year")] + list(d.groupby(["year", "continent"]))
    rows = []
    for (year, region), g in groups:
        w = g.land_km2
        r = dict(year=year, region=region, land_km2=w.sum(), **{c: (g[c] * w).sum() / w.sum() for c in cols})
        r["asc_share_of_dates"] = r["mean_asc"] / (r["mean_asc"] + r["mean_desc"])
        rows.append(r)
    return pd.DataFrame(rows).sort_values(["region", "year"]).reset_index(drop=True)
