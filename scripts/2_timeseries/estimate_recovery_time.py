"""Yoğun zaman serisine doygunluk eğrisi NBR(t) = A - (A - N0)·exp(-t/tau) uydurarak
şiddet sınıfı bazında toparlanma süresi kestirimi.

Doygunluk modeli, ilk yıldaki hızlı yeşerme sıçramasının ardından süren yavaş artışı
temsil edemeyebilir: hızlı sıçramayı yakalamak için küçük bir tau seçip sonrasını
"plato" sanabilir. Bu yüzden uydurma üç açıdan sınanır; biri başarısızsa modelin süresi
raporlanmaz, yerine ilk yıldan sonraki dönemin doğrusal hızıyla kaba bir kestirim verilir:
  1. tau, sınırlarına dayanmış mı (doygunluk ya hiç yok ya da hemen olmuş)?
  2. tavan A, sınırına dayanmış mı (gözlem aralığında doygunluk yok)?
  3. Model gözlem sonunda "doydu" derken son yıllarda anlamlı bir artış sürüyor mu?
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import least_squares
from scipy.stats import linregress
from wildfire.config import FIGURES_DIR, TABLES_DIR, PIPELINE_VERSION
from wildfire.severity import BURNED_LABELS

df = pd.read_csv(TABLES_DIR / "recovery_timeseries_dense.csv")
df = df.dropna(subset=["ortalama_nbr"])
if "surum" not in df.columns or (df["surum"] != PIPELINE_VERSION).any():
    print(f"⚠ UYARI: yoğun zaman serisi güncel işleme sürümüyle (v{PIPELINE_VERSION}) üretilmemiş; "
          "sonuçlar eski (ör. ofset düzeltmesi öncesi) veriye dayanıyor olabilir. "
          "Önce build_dense_timeseries.py'yi çalıştırın.\n")

severity_order = BURNED_LABELS
colors = dict(zip(severity_order, ["tab:blue", "tab:orange", "tab:green", "tab:red"]))

TAU_BOUNDS = (0.15, 50)
A_BOUNDS = (-1, 1)
BOUND_TOLERANCE = 0.05
LATE_START = 1.5        # yıl: ilk yılın hızlı yeşerme sıçramasından sonraki dönem
MIN_LATE_POINTS = 6
PLATEAU_RATIO = 0.25    # model eğimi gözlenen geç dönem eğiminin bu oranından azsa çelişki var


def model(params, t):
    A, tau, N0 = params
    return A - (A - N0) * np.exp(-t / tau)


def model_slope(params, t):
    A, tau, N0 = params
    return (A - N0) / tau * np.exp(-t / tau)


def residuals(params, t, y):
    return model(params, t) - y


def fit_saturation(t_vals, y_vals, nbr_pre, nbr_t0):
    best = None
    for tau0 in [0.3, 0.7, 1.5, 3.0, 6.0, 10.0]:
        p0 = [max(nbr_pre, nbr_t0 + 0.05), tau0, nbr_t0]
        try:
            result = least_squares(
                residuals, p0, args=(t_vals, y_vals),
                bounds=([A_BOUNDS[0], TAU_BOUNDS[0], -1], [A_BOUNDS[1], TAU_BOUNDS[1], 1]),
                loss="soft_l1", f_scale=0.05,
            )
        except Exception:
            continue
        if best is None or result.cost < best.cost:
            best = result
    return best


def model_recovery_time(result, nbr_pre, n_obs):
    """Doygunluk modelinden yangın öncesine dönüş süresi ve Monte Carlo %90 aralığı."""
    A, tau, N0 = result.x
    t_recover = -tau * np.log((A - nbr_pre) / (A - N0))
    out = f"~{t_recover:.1f} yıl (yangından itibaren)"
    try:
        dof = max(n_obs - 3, 1)
        cov = (2 * result.cost / dof) * np.linalg.inv(result.jac.T @ result.jac)
        samples = np.random.default_rng(42).multivariate_normal([A, tau, N0], cov, size=3000)
        t_samples, never = [], 0
        for As, taus, N0s in samples:
            if As <= nbr_pre or taus <= 0 or As <= N0s:
                never += 1
                continue
            t_samples.append(-taus * np.log((As - nbr_pre) / (As - N0s)))
        if len(t_samples) > 200:
            lo, hi = np.percentile(t_samples, [5, 95])
            out += f"  [%90 aralık: {lo:.0f}-{hi:.0f} yıl]"
        if 100 * never / len(samples) > 15:
            out += f"  ⚠ %{100 * never / len(samples):.0f} kırılgan"
    except np.linalg.LinAlgError:
        pass
    return t_recover, out


fig, ax = plt.subplots(figsize=(10, 7))
rows = []
for label in severity_order:
    sub = df[df["siddet_sinifi"] == label]
    if sub["t_yil"].notna().sum() < 4:
        print(f"{label}: yeterli gözlem yok (en az 4 tarih gerekir), atlanıyor\n")
        continue
    nbr_pre = float(sub[sub["t_yil"].isna()]["ortalama_nbr"].iloc[0]) if sub["t_yil"].isna().any() else None
    fit_sub = sub[sub["t_yil"].notna()].sort_values("t_yil")
    t_vals = fit_sub["t_yil"].values.astype(float)
    y_vals = fit_sub["ortalama_nbr"].values.astype(float)
    nbr_t0 = y_vals[0]
    if nbr_pre is None:
        nbr_pre = nbr_t0
    t_max = float(t_vals.max())

    # Geç dönem (ilk yılın sıçramasından sonra) doğrusal trendi: modelden bağımsız kontrol.
    late = t_vals >= LATE_START
    late_fit = linregress(t_vals[late], y_vals[late]) if late.sum() >= MIN_LATE_POINTS else None
    late_rising = late_fit is not None and late_fit.slope > 0 and late_fit.pvalue < 0.05

    result = fit_saturation(t_vals, y_vals, nbr_pre, nbr_t0)
    if result is None:
        print(f"{label}: eğri uydurulamadı\n")
        continue
    A, tau, N0 = result.x

    problems = []
    if tau > TAU_BOUNDS[1] * (1 - BOUND_TOLERANCE) or tau < TAU_BOUNDS[0] * (1 + BOUND_TOLERANCE):
        problems.append(f"tau ({tau:.2f} yıl) sınırına dayandı")
    if A > A_BOUNDS[1] * (1 - BOUND_TOLERANCE):
        problems.append(f"tavan A ({A:.3f}) sınırına dayandı — gözlem aralığında doygunluk yok")
    if late_rising:
        t_mid = float(np.median(t_vals[late]))
        if model_slope(result.x, t_mid) < PLATEAU_RATIO * late_fit.slope:
            problems.append(f"model {t_mid:.1f}. yılda neredeyse doymuş diyor (eğim "
                            f"{model_slope(result.x, t_mid):+.4f}/yıl) ama gözlenen artış {late_fit.slope:+.4f}/yıl")

    t_model = t_linear = np.nan
    if problems:
        verdict = "doygunluk modeli GÜVENİLİR DEĞİL: " + "; ".join(problems)
    elif N0 >= nbr_pre:
        verdict = f"başlangıç düzeyi (N0={N0:.3f}) zaten yangın öncesinin ({nbr_pre:.3f}) üstünde — süre tanımsız"
    elif A > nbr_pre:
        t_model, verdict = model_recovery_time(result, nbr_pre, len(t_vals))
    elif late_rising:
        # Model 5 yıllık veriye uyabilir ama tavanı esasen ilk yılın sıçramasından belirlenir;
        # artış sürerken "yangın öncesinin altında plato" sonucu veriden değil model biçiminden gelir.
        problems.append("tavan yangın öncesinin altında ama artış sürüyor: plato veriyle belirlenemiyor")
        verdict = (f"BELİRSİZ: model tavanı (A={A:.3f}) yangın öncesinin ({nbr_pre:.3f}) altında buluyor, "
                   f"ancak ilk yıldan sonra artış anlamlı biçimde sürüyor; mevcut veri doygunluk "
                   "düzeyini belirlemeye yetmiyor — plato bulgusu desteklenmiyor")
    else:
        verdict = (f"tavan (A={A:.3f}) < yangın öncesi ({nbr_pre:.3f}) ve ilk yıldan sonra anlamlı artış yok "
                   "→ toparlanma yangın öncesinin altında duraklamış görünüyor")

    if late_rising:
        t_linear = (nbr_pre - late_fit.intercept) / late_fit.slope
        late_str = (f"ilk yıldan sonra (t ≥ {LATE_START}) doğrusal artış {late_fit.slope:+.4f} NBR/yıl "
                    f"(p={late_fit.pvalue:.1e}); bu hızla yangın öncesine ~{t_linear:.0f}. yılda "
                    "ulaşılır (artış yavaşlarsa daha geç)")
    elif late_fit is not None:
        late_str = (f"ilk yıldan sonra anlamlı artış yok ({late_fit.slope:+.4f} NBR/yıl, "
                    f"p={late_fit.pvalue:.2f}) — toparlanma duraklamış olabilir")
    else:
        late_str = "ilk yıldan sonrası için yeterli gözlem yok"

    print(f"{label}  (n={len(t_vals)}, yangın öncesi NBR={nbr_pre:.3f}, son gözlem t={t_max:.1f} yıl)")
    print(f"  model: A={A:.3f}  tau={tau:.2f} yıl  N0={N0:.3f}")
    print(f"  → {verdict}")
    print(f"  └─ {late_str}\n")
    rows.append({
        "siddet_sinifi": label, "n_tarih": len(t_vals), "yangin_oncesi_nbr": round(nbr_pre, 4),
        "A": round(A, 4), "tau_yil": round(tau, 3), "N0": round(N0, 4),
        "model_guvenilir": "evet" if not problems else ("belirsiz" if verdict.startswith("BELİRSİZ") else "hayır"),
        "sorunlar": "; ".join(problems),
        "model_toparlanma_yil": round(t_model, 2),
        "gec_donem_egim_yil": round(late_fit.slope, 5) if late_fit is not None else np.nan,
        "gec_donem_p": late_fit.pvalue if late_fit is not None else np.nan,
        "dogrusal_toparlanma_yil": round(t_linear, 1),
    })

    ax.scatter(t_vals, y_vals, color=colors[label], s=15, alpha=0.6, label=f"{label} (gözlem, n={len(t_vals)})")
    t_plot = np.linspace(0, t_max if problems else 15, 200)
    ax.plot(t_plot, model(result.x, t_plot), color=colors[label], linestyle=":" if problems else "--", alpha=0.8)
    if late_fit is not None:
        tl = np.array([LATE_START, t_max])
        ax.plot(tl, late_fit.intercept + late_fit.slope * tl, color=colors[label], linewidth=2, alpha=0.9)
    ax.axhline(nbr_pre, color=colors[label], linestyle=":", alpha=0.3)

out_csv = TABLES_DIR / "recovery_time.csv"
pd.DataFrame(rows).to_csv(out_csv, index=False)

ax.axvline(LATE_START, color="gray", linewidth=0.8, linestyle="--")
ax.set_xlabel("Yangından itibaren geçen yıl")
ax.set_ylabel("Ortalama NBR")
ax.set_title("Toparlanma eğrileri — noktalı: doygunluk modeli, kalın: ilk yıldan sonraki doğrusal trend\n"
             "(soluk yatay çizgiler: yangın öncesi düzey)", fontsize=10)
ax.legend(fontsize=8)
plt.tight_layout()
out_png = FIGURES_DIR / "recovery_curves.png"
plt.savefig(out_png, dpi=150)
print(f"Kaydedildi: {out_csv} ve {out_png}")
