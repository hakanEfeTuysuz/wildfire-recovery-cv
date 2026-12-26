"""Şiddet sınıflandırması ve sınıf ortalamaları."""
import numpy as np
import pytest

from wildfire.severity import (
    BURNED_CLASSES, CONTROL_CLASS, SEVERITY_BOUNDS, SEVERITY_LABELS, class_means, classify_severity,
)


def test_bounds_and_labels_are_consistent():
    assert len(SEVERITY_LABELS) == len(SEVERITY_BOUNDS) + 1
    assert SEVERITY_BOUNDS == sorted(SEVERITY_BOUNDS)
    assert SEVERITY_LABELS[CONTROL_CLASS] == "Yanmamış"
    assert [SEVERITY_LABELS[i] for i in BURNED_CLASSES] == [
        "Düşük şiddet", "Orta-düşük şiddet", "Orta-yüksek şiddet", "Yüksek şiddet"]


@pytest.mark.parametrize("dnbr, expected", [
    (-0.5, 0), (-0.25, 1), (-0.2, 1), (-0.1, 2), (0.0, 2), (0.0999, 2),
    (0.1, 3), (0.2, 3), (0.27, 4), (0.43, 4), (0.44, 5), (0.65, 5), (0.66, 6), (1.5, 6),
])
def test_classify_severity_usgs_thresholds(dnbr, expected):
    # USGS eşikleri (Key & Benson, 2006): alt sınır sınıfa dahildir.
    assert classify_severity(np.array([dnbr]))[0] == expected


def test_classify_severity_nan_and_dtype():
    out = classify_severity(np.array([[np.nan, 0.5], [0.05, np.nan]]))
    assert out.dtype == np.int8
    assert out.shape == (2, 2)
    np.testing.assert_array_equal(out, [[-1, 5], [2, -1]])


def _scene():
    # 2 sınıf: sol yarı sınıf 3, sağ yarı sınıf 6; her biri 50 piksel.
    cls = np.full((10, 10), 3, dtype=np.int8)
    cls[:, 5:] = 6
    values = np.where(cls == 3, 0.1, 0.4).astype("float32")
    return values, cls


def test_class_means_values_and_coverage():
    values, cls = _scene()
    valid = np.ones_like(cls, dtype=bool)
    rows = {r["sinif"]: r for r in class_means(values, valid, cls)}
    assert set(rows) == {3, 6}               # boş sınıflar (4, 5) atlanır
    assert rows[3]["ortalama"] == pytest.approx(0.1)
    assert rows[6]["ortalama"] == pytest.approx(0.4)
    assert rows[3]["n_piksel"] == 50 and rows[3]["kapsama"] == 1.0


def test_class_means_skips_low_coverage(capsys):
    values, cls = _scene()
    valid = np.ones_like(cls, dtype=bool)
    valid[:8, 5:] = False                     # sınıf 6'nın yalnızca %20'si geçerli
    rows = class_means(values, valid, cls, min_coverage=0.5, label="t")
    assert [r["sinif"] for r in rows] == [3]
    assert "atlandı" in capsys.readouterr().out


def test_class_means_ignores_nan_values():
    values, cls = _scene()
    values[0, 0] = np.nan                     # geçerli maskede ama değeri NaN
    rows = {r["sinif"]: r for r in class_means(values, np.ones_like(cls, dtype=bool), cls)}
    assert rows[3]["n_piksel"] == 49
    assert np.isfinite(rows[3]["ortalama"])


def test_class_means_control_class_selection():
    values, cls = _scene()
    cls[0, :] = CONTROL_CLASS
    valid = np.ones_like(cls, dtype=bool)
    assert CONTROL_CLASS not in [r["sinif"] for r in class_means(values, valid, cls)]
    rows = class_means(values, valid, cls, classes=[CONTROL_CLASS])
    assert [r["sinif"] for r in rows] == [CONTROL_CLASS]
