"""H2'nin yanmamış alan kısmı: koşullara göre sapma, yanmış alanda yanmamış alana göre daha mı
değişken? Het standartlaştırıldığı için (σ = 1) karşılaştırma NBR birimindeki sapmayla yapılır.
İki grupta da aynı dört koşul kullanılır (yangın öncesi NBR + arazi); dNBR yanmamış alanda
şiddet anlamı taşımadığından dışarıda bırakılır."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from wildfire.config import INTERIM_DIR, TABLES_DIR, PIPELINE_VERSION
from wildfire.het import load_dataset, main_date, SpatialFolds, oof_predict, oof_with_baseline, SEED
from wildfire.imagery import (load_fire_reference, get_sentinel2_items, compute_nbr_and_mask,
                              align_to_reference, get_terrain_features)
from wildfire.severity import CONTROL_CLASS

N_BOOT = 1000
d = load_dataset()
KEYS = ["baseline_vigor", "elevation", "slope_deg", "ns_gradient", "nbr_2026", "x_coord", "y_coord"]
cache = INTERIM_DIR / f"unburned_v{PIPELINE_VERSION}_{main_date(d)}.npz"
if not cache.exists():
    ref = load_fire_reference()
    nbr, good = compute_nbr_and_mask(get_sentinel2_items(main_date(d)))
    nbr, good = align_to_reference(nbr, good, ref.nbr_pre)
    elev, slope, ns = get_terrain_features(target_grid=ref.nbr_pre)
    # analyze_recovery_drivers.py'deki geçerlilik koşullarının aynısı; yalnızca sınıf farklı
    m = (ref.valid.values & good.values & (ref.severity_class == CONTROL_CLASS)
         & np.isfinite(ref.nbr_pre.values) & np.isfinite(nbr.values)
         & np.isfinite(elev) & (elev > -50) & (elev < 3000)
         & np.isfinite(slope) & (slope < 80) & np.isfinite(ns))
    xx, yy = np.meshgrid(ref.nbr_pre.x.values, ref.nbr_pre.y.values)
    np.savez(cache, **dict(zip(KEYS, (a[m] for a in (ref.nbr_pre.values, elev, slope, ns, nbr.values, xx, yy)))))
u = np.load(cache)
linear = lambda: make_pipeline(StandardScaler(), LinearRegression())


def residuals(g):
    X = np.column_stack([g[k] for k in KEYS[:4]]).astype("float32")
    y = g["nbr_2026"].astype("float64")
    folds = SpatialFolds(g["x_coord"], g["y_coord"])
    preds = {"ağaç": oof_predict(folds, X, y), "doğrusal": oof_with_baseline(folds, X, y, linear)[0]}
    return y, np.searchsorted(folds.ub, folds.block_id), {k: y - p for k, p in preds.items()}


def boot_std(bi, r):
    """Blok bootstrap ile sapmanın standart sapması (bloklar yeniden örneklenir)."""
    n, s, ss = (np.bincount(bi, weights=w) for w in (np.ones_like(r), r, r * r))
    w = np.random.default_rng(SEED).multinomial(len(n), np.full(len(n), 1 / len(n)), size=N_BOOT)
    N = w @ n
    return np.sqrt((w @ ss) / N - ((w @ s) / N) ** 2)


groups = {"yanmış": residuals(d), "yanmamış": residuals(u)}
rows = []
for g, src in (("yanmış", d), ("yanmamış", u)):
    y, bi, res = groups[g]
    for model, r in res.items():
        rows.append({"alan": g, "model": model, "piksel": len(y), "ort. 2026 NBR": round(y.mean(), 3),
                     "yangın öncesi NBR σ": round(float(src["baseline_vigor"].astype("float64").std()), 4),
                     "2026 NBR σ": round(y.std(), 4), "sapma σ": round(r.std(), 4),
                     "R²": round(1 - np.sum(r ** 2) / np.sum((y - y.mean()) ** 2), 3)})
tab = pd.DataFrame(rows)
print(tab.to_string(index=False))
tab.to_csv(TABLES_DIR / "het_unburned.csv", index=False)
for model in ("ağaç", "doğrusal"):
    a, b = groups["yanmış"], groups["yanmamış"]
    q = boot_std(a[1], a[2][model]) / boot_std(b[1], b[2][model])
    lo, hi = np.percentile(q, [2.5, 97.5])
    print(f"{model}: sapma σ oranı (yanmış / yanmamış) = {a[2][model].std() / b[2][model].std():.2f}  %95 aralık {lo:.2f}-{hi:.2f}")
