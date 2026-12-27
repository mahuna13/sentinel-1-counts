"""Overview figure: dates per year for every year built, as all dates,
ascending and descending. Land only, on a 0.1° grid."""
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

STEP = 10                       # display grid: 0.1°
LAT = (-58.0, 84.0)
WIDTH = 9.0                     # inches
COLUMNS = ("All S1 dates", "Ascending", "Descending")
FIGURE = RESULTS / "overview.png"

# dates per year: none, 1–15, 16–30, 31–60, > 60
BINS = (0.5, 15.5, 30.5, 60.5, 1e4)
LABELS = ("no S1", "1–15 dates", "16–30 dates", "31–60 dates", "> 60 dates")
FILL = ("#f2b48f", "#c6dbef", "#6baed6", "#2171b5", "#08306b")
SEA = "#ffffff"


def _read(path, bands) -> np.ndarray:
    with rasterio.open(path) as r:
        shape = (len(bands), r.height // STEP, r.width // STEP)
        return r.read(bands, out_shape=shape, resampling=Resampling.nearest)


def plot() -> None:
    years = years_built()
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
                         "legend.frameon": False})
    land = _read(DATA / "countries.tif", [1])[0] > 0
    cmap, norm = ListedColormap((SEA, *FILL)), BoundaryNorm([-1.5, -0.5, *BINS], len(FILL) + 1)
    fig, axes = plt.subplots(len(years), 3, figsize=(WIDTH, 1.42 * len(years) + 0.5), squeeze=False)
    for row, year in zip(axes, years):
        for ax, v in zip(row, _read(count_map(year), [1, 2, 3]).astype(float)):
            ax.imshow(np.where(land, v, -1), extent=(-180, 180, -90, 90), cmap=cmap, norm=norm,
                      interpolation="nearest", aspect="auto")
            ax.set_ylim(*LAT)
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_color("0.55")
                s.set_linewidth(0.6)
        row[0].set_ylabel(str(year))
    for ax, text in zip(axes[0], COLUMNS):
        ax.set_title(text)
    fig.legend(handles=[Patch(fc=c, label=t) for c, t in zip(FILL, LABELS)], loc="lower center", ncol=5,
               columnspacing=1.2, handlelength=1.2, bbox_to_anchor=(0.5, 0.0))
    top = 1 - 0.27 / fig.get_figheight()
    fig.subplots_adjust(left=0.035, right=0.995, top=top, bottom=0.4 / fig.get_figheight(), wspace=0.03, hspace=0.06)
    FIGURE.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE, dpi=300)
    plt.close(fig)
    print(f"wrote {FIGURE}", flush=True)
