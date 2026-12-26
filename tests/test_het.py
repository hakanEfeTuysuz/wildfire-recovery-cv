"""Het araçları: tamponlu mekansal katlar, OOF tahmin ve tanılama yardımcıları."""
import numpy as np
import pytest

from wildfire import config, het
from wildfire.config import PIPELINE_VERSION


def pixel_grid(n_blocks=12, per_block=4, block=1000):
    """n_blocks x n_blocks bloktan oluşan alan; her blokta per_block x per_block piksel."""
    step = block / per_block
    c = (np.arange(n_blocks * per_block) + 0.5) * step
    x, y = np.meshgrid(c, c + 2 * block)     # y ofseti: blok y indeksi >= 1 olmalı
    return x.ravel(), y.ravel()


def test_spatial_folds_assign_every_pixel_once():
    x, y = pixel_grid()
    f = het.SpatialFolds(x, y, block=1000, k=5)
    assert f.fold.shape == x.shape
    assert set(np.unique(f.fold)) == set(range(5))
    # Bir bloğun bütün pikselleri aynı katta olmalı.
    for b in np.unique(f.block_id):
        assert len(np.unique(f.fold[f.block_id == b])) == 1


def test_spatial_folds_buffer_excludes_test_and_neighbour_blocks():
    x, y = pixel_grid()
    f = het.SpatialFolds(x, y, block=1000, k=5)
    bx = np.floor(x / 1000).astype(int)
    by = np.floor(y / 1000).astype(int)
    for i in range(f.k):
        train = f.train_masks[i]
        test = f.fold == i
        assert not (train & test).any()
        # Eğitimdeki hiçbir piksel, bir test pikselinin bloğuna komşu (Chebyshev <= 1) olmamalı.
        test_blocks = set(zip(bx[test], by[test]))
        for tx, ty in zip(bx[train], by[train]):
            assert all(max(abs(tx - a), abs(ty - b)) > 1 for a, b in test_blocks)
        assert train.any()


def test_spatial_folds_reject_tiny_blocks():
    x, y = pixel_grid(n_blocks=2)
    with pytest.raises(ValueError, match="çok küçük"):
        het.SpatialFolds(x, y - 2000, block=1000)    # blok y indeksi 0 olur


def test_spatial_folds_are_reproducible():
    x, y = pixel_grid()
    a = het.SpatialFolds(x, y, seed=1).fold
    b = het.SpatialFolds(x, y, seed=1).fold
    np.testing.assert_array_equal(a, b)


def test_oof_predict_learns_smooth_relation():
    rng = np.random.default_rng(0)
    x, y = pixel_grid(n_blocks=12, per_block=6)
    X = rng.uniform(0, 1, size=(len(x), 2)).astype("float32")
    target = 2 * X[:, 0] - X[:, 1] + rng.normal(0, 0.05, len(x))
    folds = het.SpatialFolds(x, y, k=5)
    pred = het.oof_predict(folds, X, target, max_iter=50)
    assert np.isfinite(pred).all()
    r2 = 1 - np.sum((target - pred) ** 2) / np.sum((target - target.mean()) ** 2)
    assert r2 > 0.9


def test_oof_with_baseline_uses_training_mean_only():
    from sklearn.linear_model import LinearRegression
    x, y = pixel_grid()
    X = np.zeros((len(x), 1))
    target = np.where(x < 6000, 0.0, 1.0)       # batı yarısı 0, doğu yarısı 1
    folds = het.SpatialFolds(x, y, k=5)
    _, base = het.oof_with_baseline(folds, X, target, LinearRegression)
    for i in range(folds.k):
        test = folds.fold == i
        expected = target[folds.train_masks[i]].mean()
        np.testing.assert_allclose(base[test], expected)


def test_percentile_from_quantiles():
    qs = [0.1, 0.5, 0.9]
    qpred = np.array([[0.0, 1.0, 2.0]] * 5)
    y = np.array([1.0, 0.5, -1.0, 3.0, 1.5])
    p = het.percentile_from_quantiles(y, qpred, qs)
    np.testing.assert_allclose(p, [0.5, 0.3, 0.05, 0.95, 0.7])


def test_percentile_from_quantiles_sorts_crossing_quantiles():
    p = het.percentile_from_quantiles(np.array([1.0]), np.array([[2.0, 1.0, 0.0]]), [0.1, 0.5, 0.9])
    assert p[0] == pytest.approx(0.5)


def test_spread_ratio_detects_heteroscedasticity():
    rng = np.random.default_rng(0)
    cond = rng.uniform(0, 1, 50_000)
    assert het.spread_ratio(rng.normal(0, 1, cond.size), cond) < 1.1
    assert het.spread_ratio(rng.normal(0, 0.1 + cond), cond) > 5


def test_smooth_grid_ignores_nan_and_masks_low_coverage():
    g = np.full((20, 20), 2.0, dtype="float32")
    g[5, 5] = np.nan
    g[:, 15:] = np.nan
    s = het.smooth_grid(g, size=3)
    assert s[5, 5] == pytest.approx(2.0)        # NaN komşulardan doldurulur
    assert np.isnan(s[:, 17:]).all()           # tamamen boş bölge NaN kalır
    assert np.nanmax(np.abs(s - 2.0)) < 1e-5


def test_main_date_and_extra_dates():
    ev = config.EVENT
    if ev.default_main_date is not None:
        assert het.main_date({}) == ev.default_main_date
    else:
        with pytest.raises(KeyError):
            het.main_date({})

    assert het.main_date({"nbr_target_date": np.array("2026-08-03")}) == "2026-08-03"
    assert het.main_date({"nbr_2026_date": np.array("2026-08-05")}) == "2026-08-05"
    assert het.main_date({
        "nbr_target_date": np.array("2026-08-03"),
        "nbr_2026_date": np.array("2026-08-05"),
    }) == "2026-08-03"

    sample_main = ev.default_main_date or "2026-08-20" # Bu kısımdan emin değilim, beklenmedik tarihlerin sebebi olabilir.
    expected_default = [dt for dt in ev.extra_dates if dt != sample_main]
    assert het.extra_dates({"nbr_target_date": np.array(sample_main)}) == expected_default
    if ev.extra_dates:
        picked = ev.extra_dates[0]
        assert picked not in het.extra_dates({"nbr_target_date": np.array(picked)})
        assert picked not in het.extra_dates({"nbr_2026_date": np.array(picked)})

def test_target_and_prev_nbr_keys_and_legacy_fallback():
    new_ds = {
        "nbr_target": np.array([0.4, 0.5], dtype="float32"),
        "nbr_prev": np.array([0.3, 0.35], dtype="float32"),
    }
    np.testing.assert_allclose(het.target_nbr(new_ds), [0.4, 0.5])
    np.testing.assert_allclose(het.prev_nbr(new_ds), [0.3, 0.35])
    assert het.target_nbr(new_ds).dtype == np.float64
    assert het.prev_nbr(new_ds).dtype == np.float64

    legacy_ds = {
        "nbr_2026": np.array([0.2, 0.3], dtype="float32"),
        "nbr_2025": np.array([0.1, 0.15], dtype="float32"),
    }
    np.testing.assert_allclose(het.target_nbr(legacy_ds), [0.2, 0.3])
    np.testing.assert_allclose(het.prev_nbr(legacy_ds), [0.1, 0.15])

    both_ds = {
        "nbr_target": np.array([0.6], dtype="float32"),
        "nbr_2026": np.array([0.1], dtype="float32"),
        "nbr_prev": np.array([0.4], dtype="float32"),
        "nbr_2025": np.array([0.05], dtype="float32"),
    }
    np.testing.assert_allclose(het.target_nbr(both_ds), [0.6])
    np.testing.assert_allclose(het.prev_nbr(both_ds), [0.4])

    with pytest.raises(KeyError):
        het.target_nbr({})
    with pytest.raises(KeyError):
        het.prev_nbr({})


def test_condition_matrix_column_order():
    n = 3
    d = {k: np.full(n, v) for k, v in
         [("baseline_vigor", 1), ("elevation", 2), ("slope_deg", 3), ("ns_gradient", 4), ("dnbr_value", 5)]}
    m = het.condition_matrix(d)
    assert m.dtype == np.float32 and m.shape == (n, 5)
    np.testing.assert_array_equal(m[0], [1, 2, 3, 4, 5])


@pytest.mark.parametrize("version, warns", [(PIPELINE_VERSION, False), (PIPELINE_VERSION - 1, True), (None, True)])
def test_load_dataset_warns_on_stale_version(tmp_path, capsys, version, warns):
    path = tmp_path / "ds.npz"
    extra = {} if version is None else {"pipeline_version": np.array(version)}
    np.savez(path, x=np.arange(3), **extra)
    d = het.load_dataset(path)
    np.testing.assert_array_equal(d["x"], [0, 1, 2])
    assert ("UYARI" in capsys.readouterr().out) == warns