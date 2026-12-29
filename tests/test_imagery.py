"""Görüntü işleme: radyometrik ofset, NBR/maske, hizalama ve okuma yeniden denemesi.

Ağ erişimi gerekmez: uzak okuma fonksiyonları sahte (monkeypatch) verilerle değiştirilir.
"""
from datetime import datetime
from types import SimpleNamespace

import numpy as np
import pytest
import xarray as xr
import rioxarray  # noqa: F401  (.rio erişimcisini kaydeder)

from wildfire import imagery

CRS = "EPSG:32636"


def grid(values, x0=500_000.0, y0=4_100_000.0, res=10.0, name=None):
    """UTM ızgarasında 2B DataArray (piksel merkezli koordinatlar)."""
    values = np.asarray(values)
    ny, nx = values.shape
    da = xr.DataArray(
        values, dims=("y", "x"), name=name,
        coords={"y": y0 - res * (np.arange(ny) + 0.5), "x": x0 + res * (np.arange(nx) + 0.5)},
    )
    return da.rio.write_crs(CRS)


def item(item_id="S2A_MSIL2A_20260820T083611_R064_T36SUF_20260820T120000", baseline=None,
         date=datetime(2026, 8, 20), band="B08"):
    props = {} if baseline is None else {"s2:processing_baseline": baseline}
    return SimpleNamespace(id=item_id, properties=props, datetime=date,
                           assets={band: SimpleNamespace(href=f"https://example.invalid/{band}.tif")})


# --- Radyometrik ofset -------------------------------------------------------------

@pytest.mark.parametrize("baseline, expected", [
    ("03.00", 0), ("04.00", -1000), ("05.12", -1000), ("02.14", 0),
])
def test_boa_offset_from_processing_baseline(baseline, expected):
    assert imagery.boa_offset(item(baseline=baseline)) == expected


@pytest.mark.parametrize("date, expected", [
    (datetime(2021, 8, 14), 0), (datetime(2022, 1, 24), 0),
    (datetime(2022, 1, 25), -1000), (datetime(2026, 8, 20), -1000),
])
def test_boa_offset_falls_back_to_date(date, expected):
    # İşleme sürümü bilgisi yoksa veya okunamıyorsa tarihe göre karar verilir.
    assert imagery.boa_offset(item(date=date)) == expected
    assert imagery.boa_offset(item(baseline="bilinmiyor", date=date)) == expected


def test_deduplicate_keeps_latest_processing_per_tile():
    old = item("S2A_MSIL2A_20210720_R064_T36SUF_20210720T000000")
    new = item("S2A_MSIL2A_20210720_R064_T36SUF_20240714T072701")
    other = item("S2A_MSIL2A_20210720_R064_T36SUG_20210720T000000")
    kept = {it.id for it in imagery.deduplicate_items_by_tile([old, new, other])}
    assert kept == {new.id, other.id}


# --- Bant okuma: ofset uygulaması ve yeniden deneme ---------------------------------

@pytest.fixture
def fake_reader(monkeypatch):
    """open_rasterio yerine sahte okuyucu; ilk `fail_first` çağrı hata verir."""
    state = {"calls": 0, "fail_first": 0, "sleeps": [], "data": np.array([[2000.0, 500.0], [1500.0, 0.0]])}

    def open_rasterio(href, masked=True, cache=False):
        state["calls"] += 1
        if state["calls"] <= state["fail_first"]:
            raise RuntimeError("HTTP 403")
        return grid(state["data"]).expand_dims(band=[1])

    monkeypatch.setattr(imagery.rioxarray, "open_rasterio", open_rasterio)
    monkeypatch.setattr(imagery.planetary_computer, "sign", lambda href: href)
    monkeypatch.setattr(imagery, "clip_to_bbox", lambda da, bbox=None: da)
    monkeypatch.setattr(imagery.time, "sleep", lambda s: state["sleeps"].append(s))
    return state


def test_read_mosaic_band_applies_offset_and_clips_at_zero(fake_reader):
    out = imagery.read_mosaic_band([item(baseline="05.12")], "B08")
    np.testing.assert_allclose(out.values, [[1000.0, 0.0], [500.0, 0.0]])   # 500 - 1000 < 0 → 0


def test_read_mosaic_band_no_offset_for_old_baseline(fake_reader):
    out = imagery.read_mosaic_band([item(baseline="03.00")], "B08")
    np.testing.assert_allclose(out.values, [[2000.0, 500.0], [1500.0, 0.0]])


def test_read_mosaic_band_never_offsets_classification_band(fake_reader):
    fake_reader["data"] = np.array([[4.0, 8.0], [9.0, 0.0]])
    out = imagery.read_mosaic_band([item(baseline="05.12", band="SCL")], "SCL")
    np.testing.assert_allclose(out.values, [[4.0, 8.0], [9.0, 0.0]])


def test_read_mosaic_band_retries_with_backoff(fake_reader):
    fake_reader["fail_first"] = 2
    out = imagery.read_mosaic_band([item(baseline="03.00")], "B08", retry_delay=5)
    assert fake_reader["calls"] == 3
    assert fake_reader["sleeps"] == [5, 15]
    assert out.shape == (2, 2)


def test_read_mosaic_band_backoff_is_capped(fake_reader):
    fake_reader["fail_first"] = 5
    imagery.read_mosaic_band([item(baseline="03.00")], "B08", retry_delay=5, max_retries=6)
    assert fake_reader["sleeps"] == [5, 15, 45, 135, imagery.MAX_RETRY_WAIT]


def test_read_mosaic_band_raises_after_max_retries(fake_reader):
    fake_reader["fail_first"] = 99
    with pytest.raises(RuntimeError, match="403"):
        imagery.read_mosaic_band([item()], "B08", max_retries=3)
    assert fake_reader["calls"] == 3


# --- NBR ve maske --------------------------------------------------------------------

def test_compute_nbr_and_mask(monkeypatch):
    bands = {
        "B08": grid([[3000.0, 2000.0, 1000.0]]),
        "B12": grid([[1000.0, 2000.0, 3000.0]]),
        # 4 = bitki (iyi), 9 = yüksek olasılıklı bulut (kötü), NaN = nodata
        "SCL": grid([[4.0, 9.0, np.nan]]),
    }
    monkeypatch.setattr(imagery, "read_mosaic_band", lambda items, band, bbox=None: bands[band])
    nbr, good = imagery.compute_nbr_and_mask([])
    np.testing.assert_allclose(nbr.values, [[0.5, 0.0, -0.5]], atol=1e-6)
    # NaN SCL (nodata) pikseli geçerli sayılmamalı (eski hata).
    np.testing.assert_array_equal(good.values, [[True, False, False]])


def test_offset_correction_matters_for_nbr():
    # Ofset düzeltilmezse NBR paydası +2000 büyür ve değer sıfıra doğru sıkışır.
    nir, swir = 3000.0, 1000.0
    correct = (nir - swir) / (nir + swir)
    buggy = ((nir + 1000) - (swir + 1000)) / ((nir + 1000) + (swir + 1000))
    assert correct == pytest.approx(0.5)
    assert buggy == pytest.approx(1 / 3)


# --- Hizalama ------------------------------------------------------------------------

def test_align_to_reference_marks_outside_coverage_invalid():
    reference = grid(np.zeros((4, 6)))
    # Kaynak görüntü yalnızca referansın sol yarısını kapsar.
    src_nbr = grid(np.full((4, 3), 0.3))
    src_mask = grid(np.ones((4, 3), dtype=bool))
    nbr, mask = imagery.align_to_reference(src_nbr, src_mask, reference)
    assert mask.shape == reference.shape
    assert mask.values[:, :3].all()
    # Kapsama dışı pikseller 255 ile doldurulup "geçerli" görünmemeli (eski hata).
    assert not mask.values[:, 3:].any()
    assert np.isnan(nbr.values[:, 3:]).all()


def test_align_to_reference_respects_invalid_source_pixels():
    reference = grid(np.zeros((3, 3)))
    m = np.ones((3, 3), dtype=bool)
    m[1, 1] = False
    nbr, mask = imagery.align_to_reference(grid(np.full((3, 3), 0.2)), grid(m), reference)
    assert not mask.values[1, 1]
    assert mask.values.sum() == 8


# --- Kontrol alanından bölge çıkarma ------------------------------------------------

def test_exclude_from_control_only_drops_control_inside_polygon():
    target = grid(np.zeros((10, 10)))
    cls = np.full((10, 10), 2, dtype=np.int8)
    cls[0, 0] = 6                                    # poligon içinde ama yanmış: korunur
    to_ll = imagery.Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
    corners = [(500_000, 4_100_000), (500_050, 4_100_000), (500_050, 4_099_950), (500_000, 4_099_950)]
    out = imagery.exclude_from_control(cls, target, [[to_ll.transform(*c) for c in corners]])
    assert out[0, 0] == 6
    assert (out[:5, :5] == -1).sum() == 24
    assert (out[5:, :] == 2).all() and (out[:, 5:] == 2).all()


def test_exclude_from_control_without_polygons_is_unchanged():
    cls = np.array([[2, 3], [-1, 2]], dtype=np.int8)
    np.testing.assert_array_equal(imagery.exclude_from_control(cls, grid(np.zeros((2, 2))), []), cls)
