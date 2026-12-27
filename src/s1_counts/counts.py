"""Footprints -> worldwide count maps.

One acquisition ("date") = one (UTC date, orbit direction) pair whose footprint
covers the pixel centre, so overlapping frames of one pass count once. Counts
are built in 10° tiles on a 0.01° EPSG:4326 grid and are not clipped to land.
Bands: total, ascending, descending, then one per satellite.
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import rasterio.shutil
import shapely
from joblib import Parallel, delayed
from rasterio.features import rasterize
from rasterio.transform import from_origin

from s1_counts.catalogue import ORBITS

RES = 0.01                                  # degrees
TILE = 10                                   # degrees
WIDTH, HEIGHT = round(360 / RES), round(180 / RES)
TRANSFORM = from_origin(-180.0, 90.0, RES, RES)


def band_names(satellites) -> tuple[str, ...]:
    return ("total", *ORBITS, *satellites)


def _covered(geoms, shape, transform) -> np.ndarray:
    return rasterize(((g, 1) for g in geoms), out_shape=shape, transform=transform, fill=0, dtype="uint8").astype(bool)


def _tile(lon0, lat1, geoms, group, orbit, sat, n_bands):
    """Counts of one tile: band 0 total, 1-2 orbit direction, 3.. satellite."""
    n = round(TILE / RES)
    tr = from_origin(lon0, lat1, RES, RES)
    out = np.zeros((n_bands, n, n), np.uint16)
    order = np.argsort(group, kind="stable")
    for idx in np.split(order, np.flatnonzero(np.diff(group[order])) + 1):   # one (date, direction) at a time
        hit = _covered(geoms[idx], (n, n), tr)
        if not hit.any():
            continue
        out[0] += hit
        out[1 + orbit[idx[0]]] += hit
        sats = np.unique(sat[idx])
        if len(sats) == 1:
            out[3 + sats[0]] += hit
        else:                                # two satellites on one date and direction
            for s in sats:
                out[3 + s] += _covered(geoms[idx[sat[idx] == s]], (n, n), tr)
    return out if out.any() else None


def count(items: gpd.GeoDataFrame, names, workers: int) -> np.ndarray:
    """(band, row, col) uint16 counts for the whole world from one year's items."""
    geoms = items.geometry.to_numpy()
    group = pd.factorize(items.date + items.orbit)[0]
    orbit = (items.orbit == ORBITS[1]).to_numpy().astype(np.int8)
    sat = np.array([names.index(p) - 3 for p in items.platform], np.int8)
    # footprints that cross the date line run past ±180°: add a copy shifted by 360°
    b = shapely.bounds(geoms)
    east, west = np.flatnonzero(b[:, 2] > 180), np.flatnonzero(b[:, 0] < -180)
    shifted = [shapely.transform(geoms[i], lambda c, dx=dx: c + [dx, 0.0]) for i, dx in ((east, -360.0), (west, 360.0))]
    again = np.concatenate([east, west])
    geoms = np.concatenate([geoms, *shifted])
    group, orbit, sat = (np.concatenate([a, a[again]]) for a in (group, orbit, sat))
    b = shapely.bounds(geoms)
    jobs = []
    for lon0 in range(-180, 180, TILE):
        in_lon = (b[:, 2] > lon0) & (b[:, 0] < lon0 + TILE)
        for lat1 in range(90, -90, -TILE):
            idx = np.flatnonzero(in_lon & (b[:, 3] > lat1 - TILE) & (b[:, 1] < lat1))
            if len(idx):
                jobs.append((lon0, lat1, idx))
    tiles = Parallel(n_jobs=workers)(delayed(_tile)(lon0, lat1, geoms[idx], group[idx], orbit[idx], sat[idx], len(names))
                                     for lon0, lat1, idx in jobs)
    out = np.zeros((len(names), HEIGHT, WIDTH), np.uint16)
    n = round(TILE / RES)
    for (lon0, lat1, _), a in zip(jobs, tiles):
        if a is not None:
            r, c = round((90 - lat1) / RES), round((lon0 + 180) / RES)
            out[:, r:r + n, c:c + n] = a
    return out


def write_tif(path, a: np.ndarray, names, tags=None, transform=TRANSFORM) -> None:
    """Cloud-optimised GeoTIFF with overviews and named bands; on the world grid unless ``transform`` is given."""
    plain, tmp = path.with_name(path.stem + "_plain.tif"), path.with_name(path.stem + "_tmp.tif")
    prof = dict(driver="GTiff", height=a.shape[1], width=a.shape[2], count=a.shape[0], dtype=a.dtype.name,
                crs="EPSG:4326", transform=transform, tiled=True, compress="deflate", zlevel=1, BIGTIFF="IF_SAFER")
    with rasterio.Env(GDAL_NUM_THREADS="ALL_CPUS"):
        with rasterio.open(plain, "w", **prof) as dst:
            for i, name in enumerate(names):
                dst.write(a[i], i + 1)
                dst.set_band_description(i + 1, name)
            dst.update_tags(**(tags or {}))
        # the COG driver only copies, so the file is written plainly first
        rasterio.shutil.copy(plain, tmp, driver="COG", blocksize=512, compress="deflate", predictor="yes", level=6,
                             overview_resampling="nearest", bigtiff="IF_SAFER", num_threads="ALL_CPUS")
    plain.unlink()
    tmp.rename(path)
