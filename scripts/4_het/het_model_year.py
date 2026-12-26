"""Het iki soruya karşı sınanır: (1) beklenen değer ağaç yerine doğrusal modelle hesaplanırsa
harita değişiyor mu, (2) Het ardışık yıllarda (y+N-1 ve y+N) aynı yerleri gösteriyor mu?"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from wildfire.config import EVENT, TABLES_DIR, TARGET_YEAR
from wildfire.het import (
    SpatialFolds, condition_matrix, load_dataset, main_date,
    oof_predict, oof_with_baseline, prev_date, prev_nbr, spread_ratio, target_nbr,
)


def linear():
    return make_pipeline(StandardScaler(), LinearRegression())


def main():
    prev_year, target_year = TARGET_YEAR - 1, TARGET_YEAR
    d = load_dataset()
    y_prev_all = prev_nbr(d)
    y_target_all = target_nbr(d)
    ok = np.isfinite(y_prev_all) & np.isfinite(y_target_all)
    print(f"Olay: {EVENT.title} — tarihler: {prev_date(d)} ve {main_date(d)}; "
          f"iki yılda da geçerli piksel: {ok.sum():,} / {len(ok):,}")

    x, y_c = d["x_coord"][ok], d["y_coord"][ok]
    X = condition_matrix(d)[ok]
    post = (X[:, 0] - X[:, 4]).astype("float64")
    Y = {prev_year: y_prev_all[ok], target_year: y_target_all[ok]}
    folds = SpatialFolds(x, y_c)

    het = {}
    for year, y in Y.items():
        for name, p in (("ağaç", oof_predict(folds, X, y)), ("doğrusal", oof_with_baseline(folds, X, y, linear)[0])):
            r = y - p
            het[name, year] = r / r.std()
            print(f"{year} {name:9s} R²={r2_score(y, p):.3f}  yayılım oranı (yangın öncesi NBR / yükseklik / dNBR): "
                  + " / ".join(f"{spread_ratio(het[name, year], X[:, j]):.2f}" for j in (0, 1, 4))
                  + f"  en büyük |r|={max(abs(np.corrcoef(X[:, j], r)[0, 1]) for j in range(5)):.3f}")

    ix = np.rint((x - x.min()) / 10).astype(np.int64)
    iy = np.rint((y_c.max() - y_c) / 10).astype(np.int64)
    W = int(ix.max()) + 1

    def cells(v, s):
        """s x s piksellik hücre ortalamaları (en az yarısı dolu hücreler)."""
        cid = (iy // s) * (W // s + 1) + ix // s
        n = np.bincount(cid)
        keep = n >= max(1, int(0.5 * s * s))
        return np.bincount(cid, weights=v)[keep] / n[keep]

    pairs = {
        f"ağaç ve doğrusal Het ({target_year})": (het["ağaç", target_year], het["doğrusal", target_year]),
        f"{prev_year} ve {target_year} Het (ağaç)": (het["ağaç", prev_year], het["ağaç", target_year]),
        f"{prev_year} ve {target_year} Het (doğrusal)": (het["doğrusal", prev_year], het["doğrusal", target_year]),
        f"{prev_year} ve {target_year} NBR düzeyi": (Y[prev_year], Y[target_year]),
        f"{prev_year} ve {target_year} NBR artışı": (Y[prev_year] - post, Y[target_year] - post),
    }
    rows = []
    for name, (a, b) in pairs.items():
        for s in (1, 5, 10, 25):
            ca, cb = cells(a, s), cells(b, s)
            row = {"karşılaştırma": name, "ölçek (m)": s * 10, "r": round(np.corrcoef(ca, cb)[0, 1], 3)}
            if "Het" in name:
                low = ca < -1
                row["ikincide de geride (%)"] = round(100 * np.mean(cb[low] < -1), 1)
                row["rastgele beklenen (%)"] = round(100 * np.mean(cb < -1), 1)
            rows.append(row)
    tab = pd.DataFrame(rows)
    print("\n" + tab.to_string(index=False))
    tab.to_csv(TABLES_DIR / "het_model_year.csv", index=False)


if __name__ == "__main__":
    main()