"""Overview figure of a sensor: dates per year for every year built, one column
per band shown. Land only, on a 0.1° grid."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
from rasterio.enums import Resampling

from s1_counts.paths import DATA, RESULTS, count_map, years_built
from s1_counts.sensors import SENSORS

STEP = 10                       # display grid: 0.1°
LAT = (-58.0, 84.0)
PANEL = 3.0                     # inches a column
# columns per sensor: title, band, upper limits of the first three classes of dates per year
COLUMNS = {
    "s1": (("All S1 dates", "total", (15, 30, 60)), ("Ascending", "ascending", (15, 30, 60)),
           ("Descending", "descending", (15, 30, 60))),
    "s2": (("All S2 dates", "total", (50, 110, 180)), ("Low-cloud dates", "low_cloud", (5, 11, 35))),
}
FILL = ("#f2b48f", "#c6dbef", "#6baed6", "#2171b5", "#08306b")      # none, then the four classes
SEA = "#ffffff"


def _labels(edges, none: str) -> tuple[str, ...]:
    a, b, c = edges
    return (none, f"1–{a} dates", f"{a + 1}–{b} dates", f"{b + 1}–{c} dates", f"> {c} dates")


def _read(path, bands) -> np.ndarray:
    with rasterio.open(path) as r:
        shape = (len(bands), r.height // STEP, r.width // STEP)
        return r.read(bands, out_shape=shape, resampling=Resampling.nearest)


def plot(sensor: str) -> None:
    years, columns = years_built(sensor), COLUMNS[sensor]
    short = sensor.upper()
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
                         "legend.frameon": False})
    land = _read(DATA / "countries.tif", [1])[0] > 0
    cmap = ListedColormap((SEA, *FILL))
    one_legend = len({edges for _, _, edges in columns}) == 1
    foot = 0.4 if one_legend else 0.8          # inches under the maps, for the legend
    fig, axes = plt.subplots(len(years), len(columns), squeeze=False,
                             figsize=(PANEL * len(columns), 1.42 * len(years) + foot + 0.1))
    for row, year in zip(axes, years):
        with rasterio.open(count_map(sensor, year)) as r:
            bands = [r.descriptions.index(band) + 1 for _, band, _ in columns]
        for ax, v, (_, _, edges) in zip(row, _read(count_map(sensor, year), bands).astype(float), columns):
            norm = BoundaryNorm([-1.5, -0.5, 0.5, *(e + 0.5 for e in edges), 1e4], len(FILL) + 1)
            ax.imshow(np.where(land, v, -1), extent=(-180, 180, -90, 90), cmap=cmap, norm=norm,
                      interpolation="nearest", aspect="auto")
            ax.set_ylim(*LAT)
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_color("0.55")
                s.set_linewidth(0.6)
        row[0].set_ylabel(str(year))
    for ax, (title, _, _) in zip(axes[0], columns):
        ax.set_title(title)
    key = dict(columnspacing=1.2, handlelength=1.2)
    if one_legend:
        fig.legend(handles=[Patch(fc=c, label=t) for c, t in zip(FILL, _labels(columns[0][2], f"no {short}"))],
                   loc="lower center", ncol=5, bbox_to_anchor=(0.5, 0.0), **key)
    else:                                       # the columns have their own classes: a legend under each
        for ax, (_, band, edges) in zip(axes[-1], columns):
            none = f"no {short}" if band == "total" else "none"
            ax.legend(handles=[Patch(fc=c, label=t) for c, t in zip(FILL, _labels(edges, none))],
                      loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.03), **key)
    height = fig.get_figheight()
    fig.subplots_adjust(left=0.315 / fig.get_figwidth(), right=0.995, top=1 - 0.27 / height, bottom=foot / height,
                        wspace=0.03, hspace=0.06)
    figure = RESULTS / sensor / "overview.png"
    figure.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(figure, dpi=300)
    plt.close(fig)
    print(f"wrote {figure}", flush=True)


def plot_all() -> None:
    for sensor in SENSORS:
        if years_built(sensor):
            plot(sensor)
