# """Proje genelindeki yollar, çalışma alanı ve tarih sabitleri.

# Tüm dosya yolları depo kök dizinine göre mutlak olarak tanımlanır; betikler
# hangi dizinden çalıştırılırsa çalıştırılsın aynı yerlere okur/yazar.
# """
# from pathlib import Path

# # --- Dizinler ---
# ROOT = Path(__file__).resolve().parents[2]
# DATA_DIR = ROOT / "data"
# INTERIM_DIR = DATA_DIR / "interim"      # büyük ara veriler (git'e eklenmez)
# OUTPUT_DIR = ROOT / "outputs"
# FIGURES_DIR = OUTPUT_DIR / "figures"
# TABLES_DIR = OUTPUT_DIR / "tables"
# LOGS_DIR = OUTPUT_DIR / "logs"
# GIS_DIR = OUTPUT_DIR / "gis"              # GeoPackage çıktıları

# for _d in (INTERIM_DIR, FIGURES_DIR, TABLES_DIR, LOGS_DIR, GIS_DIR):
#     _d.mkdir(parents=True, exist_ok=True)

# # --- Ara veri dosyaları ---
# DNBR_TIF = INTERIM_DIR / "dnbr_manavgat_2021.tif"
# PRE_FIRE_BASELINE_TIF = INTERIM_DIR / "nbr_pre_median_2018_2020.tif"  # build_prefire_baseline.py
# RECOVERY_DATASET = INTERIM_DIR / "recovery_dataset.npz"
# HET_PIXELS = INTERIM_DIR / "het_pixels.npz"          # het_method.py: piksel bazında Het

# # --- Çalışma alanı ---
# BBOX_4326 = [30.95, 36.65, 31.75, 37.20]   # boylam/enlem, WGS84
# UTM_CRS = "EPSG:32636"                      # WGS 84 / UTM 36N

# # --- Yangın referans tarihleri ---
# PRE_FIRE_DATE = "2021-07-20"
# POST_FIRE_DATE = "2021-08-14"               # toparlanma için t = 0
# BASELINE_YEARS = (2018, 2019, 2020)         # alternatif yangın öncesi referans: yaz medyanı
# TARGET_YEAR = 2026                          # toparlanma düzeyinin ölçüldüğü yıl

# # Önbelleklenen ara çıktıların sürümü. Ön işleme mantığı değiştiğinde artırılır ki
# # eski (hatalı) önbellekler sessizce yeniden kullanılmasın.
# #   1: ilk sürüm (Sentinel-2 ofset düzeltmesi yok)
# #   2: BOA_ADD_OFFSET düzeltmesi, SCL nodata ve maske hizalama düzeltmeleri
# #   3: zaman serilerinde sınıf kapsama eşiği; npz'ye sürüm bilgisi eklendi
# PIPELINE_VERSION = 3


# def nbr_cache_path(date):
#     """het_reliability.py'nin indirdiği ek tarihler için NBR önbellek dosyası."""
#     return INTERIM_DIR / f"nbr_cache_v{PIPELINE_VERSION}_{date}.npy"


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