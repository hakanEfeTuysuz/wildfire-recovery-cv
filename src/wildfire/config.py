"""Aktif yangın olayı için yollar, çalışma alanı ve tarih sabitleri.

Alt süreçler WILDFIRE_EVENT ortam değişkeniyle (cli.py tarafından atanır) seçilir;
değişken verilmezse varsayılan olay (manavgat) kullanılır.
"""
import os

from wildfire.events import (
    DATA_DIR,
    DEFAULT_EVENT,
    EVENTS,
    PIPELINE_VERSION,
    POST_PERIOD_LABEL,
    PRE_PERIOD_LABEL,
    ROOT,
    event_paths,
    get_event,
)

EVENT_NAME = os.environ.get("WILDFIRE_EVENT", DEFAULT_EVENT)
EVENT = get_event(EVENT_NAME)
PATHS = event_paths(EVENT, create=True)

# --- Dizinler (olaya göre ayrılmış) ---
INTERIM_DIR = PATHS.interim_dir
OUTPUT_DIR = PATHS.output_dir
FIGURES_DIR = PATHS.figures_dir
TABLES_DIR = PATHS.tables_dir
LOGS_DIR = PATHS.logs_dir
GIS_DIR = PATHS.gis_dir

# --- Ara veri dosyaları ---
DNBR_TIF = PATHS.dnbr_tif
PRE_FIRE_BASELINE_TIF = PATHS.pre_fire_baseline_tif
RECOVERY_DATASET = PATHS.recovery_dataset
HET_PIXELS = PATHS.het_pixels

# --- Çalışma alanı ---
BBOX_4326 = list(EVENT.bbox_4326)
UTM_CRS = EVENT.utm_crs

# --- Yangın referans tarihleri ---
PRE_FIRE_DATE = EVENT.pre_fire_date
POST_FIRE_DATE = EVENT.post_fire_date
BASELINE_YEARS = EVENT.baseline_years
TARGET_YEAR = EVENT.target_year


def nbr_cache_path(date):
    """het_reliability.py'nin indirdiği ek tarihler için olaya özel NBR önbellek dosyası."""
    return INTERIM_DIR / f"nbr_cache_v{PIPELINE_VERSION}_{date}.npy"
