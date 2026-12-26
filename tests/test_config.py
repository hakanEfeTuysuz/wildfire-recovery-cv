"""Yapılandırma: yollar, olay tutarlılığı ve sürümlü önbellek adları."""
from wildfire import config


def test_paths_are_inside_repo():
    for p in (config.INTERIM_DIR, config.FIGURES_DIR, config.TABLES_DIR, config.LOGS_DIR, config.GIS_DIR):
        assert config.ROOT in p.parents


def test_cache_path_contains_pipeline_version():
    p = config.nbr_cache_path("2026-07-24")
    assert p.name == f"nbr_cache_v{config.PIPELINE_VERSION}_2026-07-24.npy"
    assert p.parent == config.INTERIM_DIR


def test_dates_are_ordered():
    assert config.PRE_FIRE_DATE < config.POST_FIRE_DATE
    assert int(config.POST_FIRE_DATE[:4]) < config.TARGET_YEAR


def test_event_config_is_consistent():
    ev = config.EVENT
    assert ev.name and ev.title
    assert ev.fire_year == int(config.POST_FIRE_DATE[:4])
    assert ev.target_year == config.TARGET_YEAR
    assert ev.yryr_years == ev.target_year - ev.fire_year > 0


def test_bbox_is_valid():
    lon0, lat0, lon1, lat1 = config.BBOX_4326
    assert lon0 < lon1 and lat0 < lat1