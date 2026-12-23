"""Het iki soruya karşı sınanır: (1) beklenen değer ağaç yerine doğrusal modelle hesaplanırsa
harita değişiyor mu, (2) Het ardışık yıllarda (2025 ve 2026) aynı yerleri gösteriyor mu?"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import r2_score
from wildfire.config import TABLES_DIR
from wildfire.het import load_dataset, condition_matrix, SpatialFolds, oof_predict, oof_with_baseline, spread_ratio

d = load_dataset()
ok = np.isfinite(d["nbr_2025"])
print(f"Tarihler: {d['nbr_2025_date']} ve {d['nbr_2026_date']}; iki yılda da geçerli piksel: {ok.sum():,} / {len(ok):,}")
x, y_c = d["x_coord"][ok], d["y_coord"][ok]
X = condition_matrix(d)[ok]
post = (X[:, 0] - X[:, 4]).astype("float64")
Y = {2025: d["nbr_2025"][ok].astype("float64"), 2026: d["nbr_2026"][ok].astype("float64")}
linear = lambda: make_pipeline(StandardScaler(), LinearRegression())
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
    "ağaç ve doğrusal Het (2026)": (het["ağaç", 2026], het["doğrusal", 2026]),
    "2025 ve 2026 Het (ağaç)": (het["ağaç", 2025], het["ağaç", 2026]),
    "2025 ve 2026 Het (doğrusal)": (het["doğrusal", 2025], het["doğrusal", 2026]),
    "2025 ve 2026 NBR düzeyi": (Y[2025], Y[2026]),
    "2025 ve 2026 NBR artışı": (Y[2025] - post, Y[2026] - post),
}
rows = []
for name, (a, b) in pairs.items():
    for s in (1, 5, 10, 25):
        ca, cb = cells(a, s), cells(b, s)
        row = {"karşılaştırma": name, "ölçek (m)": s * 10, "r": round(np.corrcoef(ca, cb)[0, 1], 3)}
        if "Het" in name:   # geride kalan (Het < -1) hücrelerin ne kadarı ikinci haritada da geride
            low = ca < -1
            row["ikincide de geride (%)"] = round(100 * np.mean(cb[low] < -1), 1)
            row["rastgele beklenen (%)"] = round(100 * np.mean(cb < -1), 1)
        rows.append(row)
tab = pd.DataFrame(rows)
print("\n" + tab.to_string(index=False))
tab.to_csv(TABLES_DIR / "het_model_year.csv", index=False)
