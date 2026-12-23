"""Doygunluk eğrisi ile S biçimli (lojistik) eğrinin yoğun seride AICc ve BIC ile karşılaştırılması.
İki eğri de aynı noktalara, aynı ölçütle (düz en küçük kareler) uydurulur.
Lojistik: NBR(t) = L + (A - L) / (1 + exp(-k (t - tm))); alt düzey L gerekir, çünkü NBR negatif başlar."""
import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from scipy.special import expit
from wildfire.config import TABLES_DIR
from wildfire.recovery import model as saturation, LATE_START
from wildfire.severity import BURNED_LABELS


def logistic(p, t):
    L, A, k, tm = p
    return L + (A - L) * expit(k * (t - tm))


CURVES = {   # model, alt sınır, üst sınır, başlangıç noktaları
    "doygunluk": (saturation, [-1, 0.15, -1], [1, 50, 1],
                  [[a, tau, -0.2] for a in (0.2, 0.5) for tau in (0.3, 1, 3, 10)]),
    "lojistik": (logistic, [-3, -1, 0.05, -10], [0.5, 1, 30, 10],
                 [[-0.4, a, k, tm] for a in (0.2, 0.5) for k in (0.5, 2, 6) for tm in (0, 0.7, 2)]),
}
df = pd.read_csv(TABLES_DIR / "recovery_timeseries_dense.csv").dropna(subset=["ortalama_nbr"])
rows = []
for label in BURNED_LABELS:
    s = df[df["siddet_sinifi"] == label]
    pre = float(s[s["t_yil"].isna()]["ortalama_nbr"].iloc[0])
    s = s[s["t_yil"].notna()].sort_values("t_yil")
    t, y = s["t_yil"].to_numpy(float), s["ortalama_nbr"].to_numpy(float)
    n, late = len(t), t >= LATE_START
    for name, (f, lo, hi, starts) in CURVES.items():
        fits = [least_squares(lambda p: f(p, t) - y, p0, bounds=(lo, hi), x_scale="jac", max_nfev=5000) for p0 in starts]
        best = min(fits, key=lambda r: r.cost)
        e = f(best.x, t) - y
        k = len(best.x) + 1                    # + hata varyansı
        ll = n * np.log(np.mean(e ** 2))
        A = best.x[0] if name == "doygunluk" else best.x[1]
        rows.append({"şiddet": label, "eğri": name, "n": n, "RMSE": round(np.sqrt(np.mean(e ** 2)), 4),
                     "AICc": ll + 2 * k + 2 * k * (k + 1) / (n - k - 1), "BIC": ll + k * np.log(n),
                     "tavan A": round(A, 3), "yangın öncesi": round(pre, 3),
                     "sınırda": bool(np.any(np.isclose(best.x, lo, atol=1e-3) | np.isclose(best.x, hi, atol=1e-3))),
                     "geç dönem eğimi, eğri": round(np.polyfit(t[late], f(best.x, t[late]), 1)[0], 4),
                     "geç dönem eğimi, gözlem": round(np.polyfit(t[late], y[late], 1)[0], 4),
                     "ardışık kalıntı r": round(np.corrcoef(e[:-1], e[1:])[0, 1], 2),
                     "parametreler": np.round(best.x, 3).tolist()})
tab = pd.DataFrame(rows)
for c in ("AICc", "BIC"):
    tab["Δ" + c] = (tab[c] - tab.groupby("şiddet")[c].transform("min")).round(1)
    tab[c] = tab[c].round(1)
print(tab.to_string(index=False))
tab.to_csv(TABLES_DIR / "curve_comparison.csv", index=False)
