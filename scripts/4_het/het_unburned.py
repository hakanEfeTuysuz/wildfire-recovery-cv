"""H2'nin yanmamış alan kısmı: koşullara göre sapma, yanmış alanda yanmamış alana göre daha mı
değişken? Het standartlaştırıldığı için (σ = 1) karşılaştırma NBR birimindeki sapmayla yapılır."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from wildfire.config import (
    BBOX_4326, EVENT, INTERIM_DIR, PIPELINE_VERSION,
    POST_FIRE_DATE, PRE_FIRE_DATE, TABLES_DIR, TARGET_YEAR,
)
from wildfire.het import (
    SEED, SpatialFolds, load_dataset, main_date,
    oof_predict, oof_with_baseline, target_nbr,
)
from wildfire.imagery import (
    align_to_reference, compute_nbr_and_mask, get_sentinel2_items,
    get_terrain_features, load_fire_reference,
)
from wildfire.severity import CONTROL_CLASS

N_BOOT = 1000
KEYS = ["baseline_vigor", "elevation", "slope_deg", "ns_gradient", "nbr_target", "x_coord", "y_coord"]


def linear():
    return make_pipeline(StandardScaler(), LinearRegression())


def residuals(g):
    X = np.column_stack([g[k] for k in KEYS[:4]]).astype("float32")
    y = target_nbr(g)
    folds = SpatialFolds(g["x_coord"], g["y_coord"])
    preds = {"ağaç": oof_predict(folds, X, y), "doğrusal": oof_with_baseline(folds, X, y, linear)[0]}
    return y, np.searchsorted(folds.ub, folds.block_id), {k: y - p for k, p in preds.items()}


def boot_std(bi, r):
    """Blok bootstrap ile sapmanın standart sapması (bloklar yeniden örneklenir)."""
    n, s, ss = (np.bincount(bi, weights=w) for w in (np.ones_like(r), r, r * r))
    w = np.random.default_rng(SEED).multinomial(len(n), np.full(len(n), 1 / len(n)), size=N_BOOT)
    N = w @ n
    return np.sqrt((w @ ss) / N - ((w @ s) / N) ** 2)


def main():
    d = load_dataset()
    md = main_date(d)
    cache = INTERIM_DIR / f"unburned_v{PIPELINE_VERSION}_{md}.npz"
    if not cache.exists():
        ref = load_fire_reference(pre_date=PRE_FIRE_DATE, post_date=POST_FIRE_DATE, bbox=BBOX_4326)
        nbr, good = compute_nbr_and_mask(get_sentinel2_items(md, bbox=BBOX_4326), bbox=BBOX_4326)
        nbr, good = align_to_reference(nbr, good, ref.nbr_pre)
        elev, slope, ns = get_terrain_features(target_grid=ref.nbr_pre, bbox=BBOX_4326)
        # analyze_recovery_drivers.py'deki geçerlilik koşullarının aynısı; yalnızca sınıf farklı
        m = (ref.valid.values & good.values & (ref.severity_class == CONTROL_CLASS)
             & np.isfinite(ref.nbr_pre.values) & np.isfinite(nbr.values)
             & np.isfinite(elev) & (elev > -50) & (elev < 3000)
             & np.isfinite(slope) & (slope < 80) & np.isfinite(ns))
        xx, yy = np.meshgrid(ref.nbr_pre.x.values, ref.nbr_pre.y.values)
        np.savez(cache, **dict(zip(KEYS, (a[m] for a in (ref.nbr_pre.values, elev, slope, ns, nbr.values, xx, yy)))))
    with np.load(cache) as f:
        u = {k: f[k] for k in f.files}

    groups = {"yanmış": residuals(d), "yanmamış": residuals(u)}
    rows = []
    for g, src in (("yanmış", d), ("yanmamış", u)):
        y, bi, res = groups[g]
        for model, r in res.items():
            rows.append({
                "alan": g, "model": model, "piksel": len(y),
                f"ort. {TARGET_YEAR} NBR": round(y.mean(), 3),
                "yangın öncesi NBR σ": round(float(src["baseline_vigor"].astype("float64").std()), 4),
                f"{TARGET_YEAR} NBR σ": round(y.std(), 4),
                "sapma σ": round(r.std(), 4),
                "R²": round(1 - np.sum(r ** 2) / np.sum((y - y.mean()) ** 2), 3),
            })
    tab = pd.DataFrame(rows)
    print(f"=== {EVENT.title} — yanmış / yanmamış sapma karşılaştırması ===")
    print(tab.to_string(index=False))
    tab.to_csv(TABLES_DIR / "het_unburned.csv", index=False)
    for model in ("ağaç", "doğrusal"):
        a, b = groups["yanmış"], groups["yanmamış"]
        q = boot_std(a[1], a[2][model]) / boot_std(b[1], b[2][model])
        lo, hi = np.percentile(q, [2.5, 97.5])
        print(f"{model}: sapma σ oranı (yanmış / yanmamış) = {a[2][model].std() / b[2][model].std():.2f}  %95 aralık {lo:.2f}-{hi:.2f}")


if __name__ == "__main__":
    main()