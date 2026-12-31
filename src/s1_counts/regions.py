"""Count maps for one country, several countries, a continent or a box, cut from the world maps.

The regional files are windows of the world maps on the same grid, so they
agree with them pixel for pixel. Countries and continents are those of the
Natural Earth table in ``data/countries.csv``.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window, from_bounds
from rasterio.windows import transform as window_transform

from s1_counts.counts import HEIGHT, TRANSFORM, WIDTH, write_tif
from s1_counts.paths import count_map
from s1_counts.summary import country_raster


def select(tab: pd.DataFrame, countries=(), continent: str | None = None) -> pd.DataFrame:
    """Rows of the country table named by code (BRA) or name (Brazil), or lying in the continent."""
    keys = {c.lower() for c in countries}
    code, name = tab.adm0_a3.str.lower(), tab.name.str.lower()
    unknown = keys - set(code) - set(name)
    if unknown:
        raise SystemExit(f"unknown country: {', '.join(sorted(unknown))} (codes and names are in data/countries.csv)")
    hit = code.isin(keys) | name.isin(keys)
    if continent:
        in_continent = tab.continent.str.lower() == continent.lower()
        if not in_continent.any():
            raise SystemExit(f"unknown continent: {continent} (choose from {', '.join(sorted(tab.continent.unique()))})")
        hit |= in_continent
    return tab[hit]


def extract(sensor: str, out: Path, years, countries=(), continent: str | None = None, bbox=None, bands=None,
            clip: bool = True) -> None:
    """Write ``out/<sensor>_counts_YYYY.tif`` for the region.

    The window is the bounding box of the chosen countries, or ``bbox`` (lon_min,
    lat_min, lon_max, lat_max) alone, or the part of the countries inside ``bbox``.
    With ``clip`` the counts outside the chosen countries are set to 0."""
    codes, tab = country_raster()
    inside = np.ones(codes.shape, bool)
    if countries or continent:
        chosen = np.zeros(int(tab.code.max()) + 1, bool)
        chosen[select(tab, countries, continent).code] = True
        inside = chosen[codes]
    elif bbox is None:
        raise SystemExit("name a country, a continent or a box")
    else:
        clip = False
    if bbox is not None:
        box = from_bounds(*bbox, TRANSFORM).round_offsets().round_lengths().intersection(Window(0, 0, WIDTH, HEIGHT))
        keep = np.zeros_like(inside)
        keep[box.toslices()] = True
        inside &= keep
    rows, cols = np.flatnonzero(inside.any(1)), np.flatnonzero(inside.any(0))
    if not len(rows):
        raise SystemExit("the region covers no pixel of the grid")
    window = Window(cols[0], rows[0], cols[-1] - cols[0] + 1, rows[-1] - rows[0] + 1)
    inside = inside[window.toslices()]
    out.mkdir(parents=True, exist_ok=True)
    for year in years:
        with rasterio.open(count_map(sensor, year)) as src:
            names = bands or src.descriptions
            a = src.read([src.descriptions.index(b) + 1 for b in names], window=window)
            tags = src.tags()
        if clip:
            a[:, ~inside] = 0
        path = out / count_map(sensor, year).name
        write_tif(path, a, names, tags, window_transform(window, TRANSFORM))
        print(f"  {path} {a.shape[2]} x {a.shape[1]} pixels, bands {', '.join(names)}", flush=True)
