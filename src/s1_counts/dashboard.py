"""Data for the web dashboard in ``docs/`` (a static page, served by GitHub Pages).

Each year becomes one 4096 x 4096 PNG in Web Mercator (about 10 km a pixel at
the equator, nearest-neighbour samples of the count map). Ascending and
descending counts are packed into the colour channels, 12 bits each, and the
page decodes and colours them itself: R and G hold the low bytes, B the two
high nibbles. ``countries.png`` holds the country code the same way (R low
byte, G high byte), ``borders.json`` simplified country outlines and
``stats.json`` the summary tables.
"""
from __future__ import annotations

import json
import shutil

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import reproject

from s1_counts.paths import DATA, ITEMS, RESULTS, ROOT, count_map, years_built
from s1_counts.summary import CLASSES

SITE = ROOT / "docs" / "data"
SIZE = 4096                              # pixels across the world
EDGE = 20037508.342789244                # Web Mercator half-width, metres
STATS = [f"share_{k}" for k in CLASSES] + ["mean_total", "mean_asc", "mean_desc"]


def _mercator(path, bands) -> np.ndarray:
    """Bands of a world raster sampled on the SIZE x SIZE Web Mercator grid."""
    out = np.zeros((len(bands), SIZE, SIZE), np.uint16)
    with rasterio.open(path) as src:
        reproject(rasterio.band(src, bands), out, dst_crs="EPSG:3857", resampling=Resampling.nearest,
                  dst_transform=from_origin(-EDGE, EDGE, 2 * EDGE / SIZE, 2 * EDGE / SIZE))
    return out


def _png(path, rgb: np.ndarray) -> None:
    with rasterio.open(path, "w", driver="PNG", width=SIZE, height=SIZE, count=3, dtype="uint8") as dst:
        dst.write(rgb)
    path.with_name(path.name + ".aux.xml").unlink(missing_ok=True)


def _borders(tolerance: float = 0.05) -> dict:
    """Country outlines as one GeoJSON MultiLineString, simplified to ``tolerance`` degrees."""
    g = gpd.read_file(f"zip://{DATA / 'ne_10m_admin_0_countries.zip'}").geometry
    g = g.explode(index_parts=False).simplify(tolerance)
    lines = [np.round(np.asarray(p.exterior.coords), 2).tolist() for p in g[g.area > tolerance ** 2 * 4]]
    return dict(type="MultiLineString", coordinates=lines)


def _stats(years) -> dict:
    """Summary tables as {region or country: {year: [shares..., means...]}} plus item counts."""
    regions = pd.read_csv(RESULTS / "by_region.csv").assign(id=lambda d: d.region, name=lambda d: d.region, code=0)
    codes = pd.read_csv(DATA / "countries.csv").set_index("adm0_a3").code
    countries = pd.read_csv(RESULTS / "by_country.csv").assign(id=lambda d: d.adm0_a3, code=lambda d: d.adm0_a3.map(codes))
    places = []
    for table, kind in ((regions, "region"), (countries, "country")):
        for pid, g in table.groupby("id", sort=False):
            places.append(dict(id=pid, name=g.name.iloc[0], kind=kind, code=int(g.code.iloc[0]),
                               land_km2=round(float(g.land_km2.iloc[0])),
                               years={int(r.year): [round(float(r[c]), 4) for c in STATS] for _, r in g.iterrows()}))
    places.sort(key=lambda p: (p["kind"] != "region", p["id"] != "World", p["name"]))
    items = {y: pd.read_parquet(ITEMS / f"items_{y}.parquet", columns=["platform"]).platform for y in years}
    return dict(years=list(years), size=SIZE, columns=STATS, places=places,
                items={y: len(p) for y, p in items.items()},
                satellites={y: sorted(p.unique()) for y, p in items.items()})


def build() -> None:
    years = years_built()
    SITE.mkdir(parents=True, exist_ok=True)
    for year in years:
        asc, desc = _mercator(count_map(year), [2, 3])
        assert max(asc.max(), desc.max()) < 4096, "counts no longer fit in 12 bits"
        _png(SITE / f"counts_{year}.png", np.stack([asc & 255, desc & 255, (asc >> 8) << 4 | desc >> 8]).astype(np.uint8))
        print(f"  {year}: {(SITE / f'counts_{year}.png').stat().st_size / 1e6:.1f} MB", flush=True)
    code = _mercator(DATA / "countries.tif", [1])[0]
    _png(SITE / "countries.png", np.stack([code & 255, code >> 8, np.zeros_like(code)]).astype(np.uint8))
    (SITE / "borders.json").write_text(json.dumps(_borders(), separators=(",", ":")))
    (SITE / "stats.json").write_text(json.dumps(_stats(years), separators=(",", ":")))
    shutil.copy(RESULTS / "overview.png", SITE / "overview.png")
    print(f"wrote {SITE}", flush=True)
