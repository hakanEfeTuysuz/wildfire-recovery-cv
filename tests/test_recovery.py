"""Toparlanma süresi: doygunluk eğrisi, dönüş süresi ve model yeterlilik kontrolleri."""
import numpy as np
import pytest

from wildfire import recovery
from wildfire.recovery import assess_recovery, model, recovery_time


def summers(years=5, per_year=12):
    """Her yaz birkaç gözlem: t ≈ 0, 1, ..., years (yaz içinde ±0,1 yıl)."""
    return np.concatenate([y + np.linspace(-0.08, 0.08, per_year) for y in range(years + 1)]).clip(0)


def test_model_endpoints():
    params = (0.4, 2.0, -0.3)
    assert model(params, 0) == pytest.approx(-0.3)
    assert model(params, 1e6) == pytest.approx(0.4)


def test_recovery_time_analytic():
    # A=0,5, N0=0, tau=2: yarı yola (0,25) t = tau·ln 2'de ulaşılır.
    assert recovery_time((0.5, 2.0, 0.0), 0.25) == pytest.approx(2 * np.log(2))


@pytest.mark.parametrize("params, pre", [((0.3, 2.0, 0.0), 0.4), ((0.3, 2.0, 0.0), 0.3), ((0.6, 2.0, 0.5), 0.4)])
def test_recovery_time_undefined(params, pre):
    # Tavan yangın öncesinin altında/eşit ya da başlangıç zaten üstünde: süre tanımsız.
    assert np.isnan(recovery_time(params, pre))


def test_reliable_fit_recovers_parameters_and_time():
    rng = np.random.default_rng(0)
    true = (0.45, 1.5, -0.3)
    pre = 0.40
    t = summers(years=8)
    y = model(true, t) + rng.normal(0, 0.005, t.size)
    res = assess_recovery(t, y, pre)
    assert res.status == "evet", res.verdict
    np.testing.assert_allclose(res.params, true, atol=0.03)
    assert res.t_model == pytest.approx(recovery_time(true, pre), rel=0.1)
    assert "%90 aralık" in res.verdict


def test_linear_rise_is_not_reported_as_model_time():
    # İlk yılda sıçrama, sonra süren doğrusal artış.
    rng = np.random.default_rng(1)
    t = summers()
    y = np.where(t < 0.5, -0.4, 0.0 + 0.045 * t) + rng.normal(0, 0.01, t.size)
    res = assess_recovery(t, y, nbr_pre=0.44)
    assert res.status in ("hayır", "belirsiz")
    assert np.isnan(res.t_model)
    assert res.late_fit.slope == pytest.approx(0.045, abs=0.005)
    assert res.t_linear == pytest.approx(0.44 / 0.045, rel=0.1)


def test_true_plateau_below_prefire_is_reported():
    # Hızla 0,20'de doyan ve sonra artmayan seri: "duraklamış" sonucu verilmeli.
    rng = np.random.default_rng(2)
    t = summers()
    y = model((0.20, 0.3, -0.4), t) + rng.normal(0, 0.01, t.size)
    res = assess_recovery(t, y, nbr_pre=0.40)
    assert res.status == "evet"
    assert "duraklamış" in res.verdict
    assert np.isnan(res.t_linear)


def test_ceiling_at_bound_is_flagged():
    t = summers()
    y = -0.05 + 0.04 * t                     # tamamen doğrusal: doygunluk yok
    res = assess_recovery(t, y, nbr_pre=0.30)
    assert res.status == "hayır"
    assert any("sınırına dayandı" in p for p in res.problems)


def test_short_late_period():
    t = np.array([0.0, 0.05, 1.0, 1.05])
    y = np.array([-0.4, -0.38, -0.05, -0.04])
    res = assess_recovery(t, y, nbr_pre=0.4)
    assert res is not None
    assert res.late_fit is None
    assert "yeterli gözlem yok" in res.late_str


def test_input_order_does_not_matter():
    rng = np.random.default_rng(3)
    t = summers()
    y = model((0.45, 1.5, -0.3), t) + rng.normal(0, 0.005, t.size)
    perm = rng.permutation(t.size)
    a, b = assess_recovery(t, y, 0.4), assess_recovery(t[perm], y[perm], 0.4)
    np.testing.assert_allclose(a.params, b.params, rtol=1e-6)


def test_constants_are_sane():
    assert recovery.TAU_BOUNDS[0] < recovery.TAU_BOUNDS[1]
    assert 0 < recovery.PLATEAU_RATIO < 1
