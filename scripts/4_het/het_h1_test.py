"""H1 sınaması: yangın öncesi NBR + arazi bilgisi, yalnızca yanık şiddetini (dNBR) kullanan
modelden daha iyi tahmin ediyor mu? Aynı katlar ve aynı pikseller; blok bootstrap ile
R² farkının %95 aralığı. İki hedef: 2026 NBR düzeyi (H1'in hedefi) ve NBR artışı."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from wildfire.config import TABLES_DIR
from wildfire.het import load_dataset, condition_matrix, SpatialFolds, oof_with_baseline, SEED

BLOCK_SIZES = (1000, 3000)
N_BOOT = 1000

d = load_dataset()
X = condition_matrix(d)          # yangın öncesi NBR, yükseklik, eğim, K-G eğim, dNBR
level = d["nbr_2026"].astype("float64")
# NBR artışı = 2026 − yangın sonrası; yangın sonrası = yangın öncesi − dNBR
TARGETS = {"2026 NBR düzeyi": level,
           "NBR artışı": level - (X[:, 0].astype("float64") - X[:, 4])}
SETS = {"yalnızca şiddet": [4], "yangın öncesi NBR + arazi": [0, 1, 2, 3], "beş koşul": [0, 1, 2, 3, 4]}
MODELS = {
    "Doğrusal": lambda: make_pipeline(StandardScaler(), LinearRegression()),
    "Sığ ağaç": lambda: HistGradientBoostingRegressor(
        max_iter=100, learning_rate=0.1, max_depth=3, random_state=SEED),
}


def boot_diff(block_idx, y, pa, pb):
    """R²(a) − R²(b) için %95 aralık; yeniden örnekleme birimi mekansal bloktur."""
    s = lambda v: np.bincount(block_idx, weights=v)
    n, sy, syy = s(np.ones_like(y)), s(y), s(y * y)
    dsse = s((y - pb) ** 2) - s((y - pa) ** 2)
    rng = np.random.default_rng(SEED)
    w = rng.multinomial(len(n), np.full(len(n), 1 / len(n)), size=N_BOOT)
    sst = w @ syy - (w @ sy) ** 2 / (w @ n)
    return np.percentile((w @ dsse) / sst, [2.5, 97.5])


rows, diffs = [], []
for block in BLOCK_SIZES:
    folds = SpatialFolds(d["x_coord"], d["y_coord"], block=block)
    bi = np.searchsorted(folds.ub, folds.block_id)
    for tname, y in TARGETS.items():
        sst = np.sum((y - y.mean()) ** 2)
        for mname, mk in MODELS.items():
            pred = {s: oof_with_baseline(folds, X[:, c], y, mk)[0] for s, c in SETS.items()}
            r2 = {s: 1 - np.sum((y - p) ** 2) / sst for s, p in pred.items()}
            rows += [{"blok (m)": block, "hedef": tname, "model": mname, "koşullar": s,
                      "R²": round(v, 3)} for s, v in r2.items()]
            a, b = "yangın öncesi NBR + arazi", "yalnızca şiddet"
            lo, hi = boot_diff(bi, y, pred[a], pred[b])
            diffs.append({"blok (m)": block, "hedef": tname, "model": mname,
                          "R² farkı (öncesi+arazi − şiddet)": round(r2[a] - r2[b], 3),
                          "%95 alt": round(lo, 3), "%95 üst": round(hi, 3)})
res, dif = pd.DataFrame(rows), pd.DataFrame(diffs)
print(res.pivot_table(index=["hedef", "blok (m)", "model"], columns="koşullar", values="R²").to_string())
print("\nR² farkı ve blok bootstrap aralığı")
print(dif.to_string(index=False))
res.to_csv(TABLES_DIR / "het_h1_test.csv", index=False)
dif.to_csv(TABLES_DIR / "het_h1_difference.csv", index=False)
