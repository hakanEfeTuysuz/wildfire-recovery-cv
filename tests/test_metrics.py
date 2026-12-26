"""Toparlanma göstergeleri: RdNBR, RRI, R80P, YrYr, T80 yardımcıları."""
from types import SimpleNamespace

import numpy as np
import pytest

from wildfire.metrics import first_crossing_time, linear_time_to, r80p, rdnbr, rri, yryr


def test_rdnbr_literature_scale():
    # dNBR 0,5, NBR_önce 0,25: 1000·0,5 / sqrt(0,25) = 1000
    assert rdnbr(0.5, 0.25) == pytest.approx(1000.0)
    # Negatif yangın öncesi NBR mutlak değerle kullanılır
    assert rdnbr(0.5, -0.25) == pytest.approx(1000.0)


def test_rdnbr_small_pre_is_floored():
    # |NBR_önce| < 0,001 ise payda sqrt(0,001) alınır; sonsuz değer çıkmaz
    assert rdnbr(0.1, 0.0) == pytest.approx(100.0 / np.sqrt(0.001))


def test_rri_full_and_partial_recovery():
    # Kayıp 0,4 (0,3 → −0,1); hedef yılda 0,1'e çıkılmış: 0,2 / 0,4 = 0,5
    assert rri(0.3, -0.1, 0.05, 0.1) == pytest.approx(0.5)
    # Tam dönüş: RRI = 1
    assert rri(0.3, -0.1, 0.3, 0.2) == pytest.approx(1.0)


def test_rri_uses_larger_of_years_and_tolerates_missing():
    assert rri(0.3, -0.1, 0.1, 0.05) == pytest.approx(0.5)          # önceki yıl daha büyük
    assert rri(0.3, -0.1, np.nan, 0.1) == pytest.approx(0.5)        # önceki yıl eksik
    assert rri(0.3, -0.1, 0.1, np.nan) == pytest.approx(0.5)        # hedef yıl eksik
    assert np.isnan(rri(0.3, -0.1, np.nan, np.nan))


def test_rri_undefined_without_loss():
    # Yangın öncesi ≤ sonrası: kayıp yok, oran tanımsız
    assert np.isnan(rri(0.2, 0.2, 0.3, 0.3))
    assert np.isnan(rri(0.1, 0.2, 0.3, 0.3))


def test_r80p():
    # 0,8 · 0,5 = 0,4 hedefi; 0,4'e ulaşılmış → 1
    assert r80p(0.5, 0.3, 0.4) == pytest.approx(1.0)
    assert r80p(0.5, 0.2, 0.2) == pytest.approx(0.5)
    assert np.isnan(r80p(0.0, 0.2, 0.2))
    assert np.isnan(r80p(-0.1, 0.2, 0.2))


def test_r80p_vectorized():
    out = r80p(np.array([0.5, 0.25]), np.array([0.4, np.nan]), np.array([0.2, 0.1]))
    np.testing.assert_allclose(out, [1.0, 0.5])


def test_yryr():
    assert yryr(-0.1, 0.15) == pytest.approx(0.05)


def test_yryr_custom_years():
    assert yryr(-0.1, 0.15, years=3) == pytest.approx(0.25 / 3)
    assert yryr(-0.1, 0.15, years=4) == pytest.approx(0.0625)


def test_first_crossing_interpolates():
    t = [0, 1, 2, 3]
    y = [0.0, 0.1, 0.2, 0.3]
    assert first_crossing_time(t, y, 0.15) == pytest.approx(1.5)


def test_first_crossing_unsorted_and_first_point():
    assert first_crossing_time([2, 0, 1], [0.2, 0.0, 0.1], 0.2) == pytest.approx(2.0)
    assert first_crossing_time([0, 1], [0.5, 0.6], 0.3) == pytest.approx(0.0)


def test_first_crossing_not_reached():
    assert np.isnan(first_crossing_time([0, 1, 2], [0.0, 0.1, 0.2], 0.25))


def test_linear_time_to():
    fit = SimpleNamespace(slope=0.04, intercept=0.0, pvalue=1e-6)
    assert linear_time_to(fit, 0.2) == pytest.approx(5.0)


@pytest.mark.parametrize("fit", [
    None,
    SimpleNamespace(slope=-0.01, intercept=0.1, pvalue=1e-6),   # azalan
    SimpleNamespace(slope=0.04, intercept=0.0, pvalue=0.2),     # anlamsız
])
def test_linear_time_to_undefined(fit):
    assert np.isnan(linear_time_to(fit, 0.2))