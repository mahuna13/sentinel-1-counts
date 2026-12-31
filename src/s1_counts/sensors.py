"""What differs between the sensors: the catalogue collection, what one
acquisition is, the bands of the count maps and the summary columns."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

ORBITS = ("ascending", "descending")
LOW_CLOUD = 20      # per cent: a Sentinel-2 scene is "low-cloud" below this cloud cover of its 110 km tile


@dataclass(frozen=True)
class Sensor:
    key: str                                    # s1 or s2: in file names and on the command line
    name: str
    collection: str                             # Planetary Computer collection
    years: tuple[int, ...]                      # built by default
    window_starts: tuple[int, ...]              # days of the month on which a catalogue search starts
    properties: dict[str, str]                  # item-list column -> catalogue property
    acquisition: str                            # what one count is, in words
    keep: Callable[[pd.DataFrame], pd.Series]   # items that are counted
    group: Callable[[pd.DataFrame], pd.Series]  # items with the same value are one acquisition
    subsets: Callable[[pd.DataFrame], dict[str, np.ndarray]]    # band -> the items it counts, after "total"
    classes: Callable[[dict[str, np.ndarray]], dict[str, np.ndarray]]   # land class -> pixels, from the bands
    means: dict[str, str]                       # summary column mean_<key> -> band
    ratio: tuple[str, str, tuple[str, ...]]     # summary column, numerator and denominators (keys of means)

    def bands(self, satellites) -> tuple[str, ...]:
        return ("total", *self.subsets(pd.DataFrame(columns=list(self.properties))), *satellites)


S1 = Sensor(
    key="s1", name="Sentinel-1", collection="sentinel-1-rtc", years=tuple(range(2017, 2026)),
    window_starts=(1, 11, 21),
    properties=dict(orbit="sat:orbit_state", relative_orbit="sat:relative_orbit", mode="sar:instrument_mode"),
    acquisition="distinct (UTC date, orbit direction) pairs whose footprint covers the pixel centre",
    keep=lambda g: g.orbit.isin(ORBITS),
    group=lambda g: g.date + g.orbit,
    subsets=lambda g: {o: (g.orbit == o).to_numpy() for o in ORBITS},
    classes=lambda b: dict(none=b["total"] == 0, asc_only=(b["ascending"] > 0) & (b["descending"] == 0),
                           desc_only=(b["descending"] > 0) & (b["ascending"] == 0),
                           both=(b["ascending"] > 0) & (b["descending"] > 0)),
    means=dict(total="total", asc="ascending", desc="descending"),
    ratio=("asc_share_of_dates", "asc", ("asc", "desc")),
)

S2 = Sensor(
    key="s2", name="Sentinel-2", collection="sentinel-2-l2a", years=tuple(range(2018, 2026)),
    window_starts=tuple(range(1, 32)),
    properties=dict(relative_orbit="sat:relative_orbit", tile="s2:mgrs_tile", cloud="eo:cloud_cover"),
    acquisition="distinct UTC dates on which a scene's footprint covers the pixel centre; low_cloud counts "
                f"only scenes whose tile is under {LOW_CLOUD} % cloud",
    keep=lambda g: pd.Series(True, index=g.index),
    group=lambda g: g.date,
    subsets=lambda g: dict(low_cloud=(g.cloud < LOW_CLOUD).to_numpy()),
    classes=lambda b: dict(none=b["total"] == 0, no_low_cloud=(b["total"] > 0) & (b["low_cloud"] == 0),
                           low_cloud_1_11=(b["low_cloud"] > 0) & (b["low_cloud"] < 12),
                           low_cloud_12_plus=b["low_cloud"] >= 12),
    means=dict(total="total", low_cloud="low_cloud"),
    ratio=("low_cloud_share_of_dates", "low_cloud", ("total",)),
)

SENSORS = {s.key: s for s in (S1, S2)}
