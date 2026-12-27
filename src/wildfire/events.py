"""Yangın olayı tanımları ve olaya bağlı dosya yolları (import anında yan etkisiz)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
OUTPUT_ROOT = ROOT / "outputs"

# Önbelleklenen ara çıktıların sürümü.
PIPELINE_VERSION = 3
DEFAULT_EVENT = "manavgat"
PRE_PERIOD_LABEL = "yangin_oncesi"
POST_PERIOD_LABEL = "yangin_sonrasi"


@dataclass(frozen=True)
class EventConfig:
    name: str
    title: str
    bbox_4326: tuple[float, float, float, float]
    utm_crs: str
    pre_fire_date: str
    post_fire_date: str
    baseline_years: tuple[int, ...]
    target_year: int
    season_start: str = "07-15"
    season_end: str = "09-15"
    min_tiles: int = 1
    default_main_date: str | None = None
    extra_dates: tuple[str, ...] = ()
    sun_azimuth_deg: float | None = None
    sun_elevation_deg: float | None = None
    relative_orbit: int | None = None
    # Kontrol (yanmamış) alanından çıkarılacak bölgeler: (boylam, enlem) köşeli poligonlar.
    # İncelenen yangından sonra yanan yerler kontrol grubunda kalırsa NBR ortalamasını düşürür.
    control_exclusions: tuple[tuple[tuple[float, float], ...], ...] = ()

    @property
    def fire_year(self) -> int:
        return date.fromisoformat(self.post_fire_date).year

    @property
    def yryr_years(self) -> int:
        return self.target_year - self.fire_year

    @property
    def baseline_label(self) -> str:
        return f"{min(self.baseline_years)}_{max(self.baseline_years)}"


@dataclass(frozen=True)
class EventPaths:
    interim_dir: Path
    output_dir: Path
    figures_dir: Path
    tables_dir: Path
    logs_dir: Path
    gis_dir: Path
    dnbr_tif: Path
    pre_fire_baseline_tif: Path
    recovery_dataset: Path
    het_pixels: Path

    def ensure_dirs(self) -> None:
        for d in (
            self.interim_dir,
            self.figures_dir,
            self.tables_dir,
            self.logs_dir,
            self.gis_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


# 21 Haziran 2022 Bördübet (Marmaris) yangını. Sınır, 2021-07-18 ile 2022-08-17 arasındaki NBR
# düşüşünden çıkarıldı ve 200 m genişletildi; resmî bir yangın sınırı değildir.
BORDUBET_2022 = (
    (28.0538, 36.87), (28.0579, 36.8746), (28.0666, 36.8734), (28.0715, 36.8764), (28.0784, 36.8761),
    (28.0864, 36.8726), (28.0902, 36.8754), (28.096, 36.8756), (28.1069, 36.8855), (28.1168, 36.8852),
    (28.1215, 36.8817), (28.1254, 36.8816), (28.1344, 36.8855), (28.1393, 36.8832), (28.1523, 36.8862),
    (28.1599, 36.8852), (28.1781, 36.8793), (28.1875, 36.8797), (28.199, 36.8722), (28.2001, 36.8694),
    (28.1978, 36.8655), (28.1914, 36.8625), (28.1988, 36.8557), (28.1953, 36.8514), (28.2045, 36.8494),
    (28.2078, 36.845), (28.2009, 36.8372), (28.1926, 36.8355), (28.1851, 36.8372), (28.1767, 36.8337),
    (28.1698, 36.8383), (28.1665, 36.8439), (28.1579, 36.8418), (28.1471, 36.8468), (28.145, 36.8451),
    (28.1461, 36.8349), (28.1399, 36.8322), (28.1417, 36.8299), (28.1394, 36.8254), (28.135, 36.823),
    (28.1259, 36.8235), (28.1159, 36.8294), (28.1099, 36.827), (28.0993, 36.8312), (28.0885, 36.8423),
    (28.0874, 36.8481), (28.0583, 36.861),
)

EVENTS: dict[str, EventConfig] = {
    "manavgat": EventConfig(
        name="manavgat",
        title="Manavgat 2021",
        bbox_4326=(30.95, 36.65, 31.75, 37.20),
        utm_crs="EPSG:32636",
        pre_fire_date="2021-07-20",
        post_fire_date="2021-08-14",
        baseline_years=(2018, 2019, 2020),
        target_year=2026,
        season_start="07-15",
        season_end="09-15",
        min_tiles=2,
        default_main_date="2026-08-20",
        extra_dates=("2026-07-24", "2026-08-03"),
        sun_azimuth_deg=131.0,
        sun_elevation_deg=63.0,
    ),
    "marmaris": EventConfig(
        name="marmaris",
        title="Marmaris 2021",
        bbox_4326=(28.05, 36.66, 28.38, 36.93),
        utm_crs="EPSG:32635",
        pre_fire_date="2021-07-18",
        post_fire_date="2021-08-17",
        baseline_years=(2018, 2019, 2020),
        target_year=2026,
        season_start="07-15",
        season_end="09-15",
        min_tiles=2,
        relative_orbit=107,
        default_main_date="2026-08-31",
        extra_dates=("2026-08-01", "2026-08-23"),
        sun_azimuth_deg=147.1,
        sun_elevation_deg=58.1,
        control_exclusions=(BORDUBET_2022,),
    ),
}


def get_event(name: str) -> EventConfig:
    if name not in EVENTS:
        known = ", ".join(sorted(EVENTS))
        raise ValueError(f"Bilinmeyen yangın olayı: {name!r}. Tanımlı olaylar: {known}")
    return EVENTS[name]


def event_paths(event: EventConfig, create: bool = False) -> EventPaths:
    interim_dir = DATA_DIR / "interim" / event.name
    output_dir = OUTPUT_ROOT / event.name
    paths = EventPaths(
        interim_dir=interim_dir,
        output_dir=output_dir,
        figures_dir=output_dir / "figures",
        tables_dir=output_dir / "tables",
        logs_dir=output_dir / "logs",
        gis_dir=output_dir / "gis",
        dnbr_tif=interim_dir / f"dnbr_{event.name}_{event.fire_year}.tif",
        pre_fire_baseline_tif=interim_dir / f"nbr_pre_median_{event.baseline_label}.tif",
        recovery_dataset=interim_dir / "recovery_dataset.npz",
        het_pixels=interim_dir / "het_pixels.npz",
    )
    if create:
        paths.ensure_dirs()
    return paths
