"""Folders, relative to the clone (install with ``pip install -e .``)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"            # item lists, count maps, country codes (gitignored, rebuilt)
ITEMS = DATA / "items"
RESULTS = ROOT / "results"      # summary tables and the overview figure (tracked)


def count_map(year: int) -> Path:
    return DATA / f"s1_counts_{year}.tif"


def years_built() -> list[int]:
    return sorted(int(p.stem[-4:]) for p in DATA.glob("s1_counts_????.tif"))
