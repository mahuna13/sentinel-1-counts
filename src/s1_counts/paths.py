"""Folders and file names, relative to the clone (install with ``pip install -e .``).

``sensor`` is the short key of a sensor, ``s1`` or ``s2``."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"            # item lists, count maps, country codes (gitignored, rebuilt)
RESULTS = ROOT / "results"      # summary tables and overview figures, one folder per sensor (tracked)
SITE = ROOT / "docs" / "data"   # data of the web dashboard (tracked)


def items(sensor: str, year: int) -> Path:
    return DATA / "items" / sensor / f"items_{year}.parquet"


def count_map(sensor: str, year: int) -> Path:
    return DATA / f"{sensor}_counts_{year}.tif"


def years_built(sensor: str) -> list[int]:
    return sorted(int(p.stem[-4:]) for p in DATA.glob(f"{sensor}_counts_????.tif"))
