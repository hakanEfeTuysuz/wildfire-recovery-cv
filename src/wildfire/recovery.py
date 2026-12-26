"""Toparlanma süresi: doygunluk eğrisi NBR(t) = A - (A - N0)·exp(-t/tau) ve yeterlilik kontrolleri.

Doygunluk modeli, ilk yıldaki hızlı yeşerme sıçramasının ardından süren yavaş artışı
temsil edemeyebilir: hızlı sıçramayı yakalamak için küçük bir tau seçip sonrasını
"plato" sanabilir. Bu yüzden uydurma üç açıdan sınanır; biri başarısızsa modelin süresi
raporlanmaz, yerine ilk yıldan sonraki dönemin doğrusal hızıyla kaba bir kestirim verilir:
  1. tau, sınırlarına dayanmış mı (doygunluk ya hiç yok ya da hemen olmuş)?
  2. tavan A, sınırına dayanmış mı (gözlem aralığında doygunluk yok)?
  3. Model gözlem sonunda "doydu" derken son yıllarda anlamlı bir artış sürüyor mu?
"""
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import linregress

TAU_BOUNDS = (0.15, 50)
A_BOUNDS = (-1, 1)
BOUND_TOLERANCE = 0.05
LATE_START = 1.5        # yıl: ilk yılın hızlı yeşerme sıçramasından sonraki dönem
MIN_LATE_POINTS = 6
PLATEAU_RATIO = 0.25    # modelin geç dönem eğimi gözlenenin bu oranından azsa çelişki var
MIN_POINTS = 4          # eğri uydurmak için gereken en az tarih sayısı


def model(params, t):
    A, tau, N0 = params
    return A - (A - N0) * np.exp(-np.asarray(t) / tau)


def model_slope(params, t):
    A, tau, N0 = params
    return (A - N0) / tau * np.exp(-np.asarray(t) / tau)


def _residuals(params, t, y):
    return model(params, t) - y


def fit_saturation(t_vals, y_vals, nbr_pre, nbr_t0):
    """Birkaç başlangıç tau değeriyle sağlam (soft_l1) en küçük kareler; en düşük maliyetli sonuç."""
    best = None
    for tau0 in [0.3, 0.7, 1.5, 3.0, 6.0, 10.0]:
        p0 = [max(nbr_pre, nbr_t0 + 0.05), tau0, nbr_t0]
        try:
            result = least_squares(
                _residuals, p0, args=(t_vals, y_vals),
                bounds=([A_BOUNDS[0], TAU_BOUNDS[0], -1], [A_BOUNDS[1], TAU_BOUNDS[1], 1]),
                loss="soft_l1", f_scale=0.05,
            )
        except Exception:
            continue
        if best is None or result.cost < best.cost:
            best = result
    return best


def recovery_time(params, nbr_pre):
    """Modelin yangın öncesi düzeye ulaştığı t; ulaşmıyorsa (A <= nbr_pre veya N0 >= nbr_pre) NaN."""
    A, tau, N0 = params
    if A <= nbr_pre or N0 >= nbr_pre or A <= N0:
        return np.nan
    return float(-tau * np.log((A - nbr_pre) / (A - N0)))


def model_recovery_time(result, nbr_pre, n_obs, n_samples=3000, seed=42):
    """Doygunluk modelinden yangın öncesine dönüş süresi ve Monte Carlo %90 aralığı (metin olarak)."""
    t_recover = recovery_time(result.x, nbr_pre)
    out = f"~{t_recover:.1f} yıl (yangından itibaren)"
    try:
        dof = max(n_obs - 3, 1)
        cov = (2 * result.cost / dof) * np.linalg.inv(result.jac.T @ result.jac)
        samples = np.random.default_rng(seed).multivariate_normal(result.x, cov, size=n_samples)
        t_samples = [recovery_time(s, nbr_pre) for s in samples if s[1] > 0]
        t_samples = np.array([t for t in t_samples if np.isfinite(t)])
        never_pct = 100 * (1 - len(t_samples) / n_samples)
        if len(t_samples) > 200:
            lo, hi = np.percentile(t_samples, [5, 95])
            out += f"  [%90 aralık: {lo:.0f}-{hi:.0f} yıl]"
        if never_pct > 15:
            out += f"  ⚠ %{never_pct:.0f} kırılgan"
    except np.linalg.LinAlgError:
        pass
    return t_recover, out


@dataclass
class RecoveryAssessment:
    """Bir şiddet sınıfı için doygunluk modeli, yeterlilik kontrolleri ve geç dönem trendi."""
    params: np.ndarray
    status: str                     # "evet" (model güvenilir), "hayır", "belirsiz"
    verdict: str
    late_str: str
    problems: list = field(default_factory=list)
    t_model: float = np.nan         # modelden yangın öncesine dönüş süresi (yalnız güvenilirse)
    t_linear: float = np.nan        # geç dönem doğrusal hızıyla dönüş süresi
    late_fit: object = None


def assess_recovery(t_vals, y_vals, nbr_pre=None):
    """Doygunluk eğrisini uydurur ve yeterlilik kontrollerinden geçirir; uydurulamazsa None.

    t_vals: yangından itibaren yıl; y_vals: sınıf ortalaması NBR; nbr_pre: yangın öncesi düzey.
    """
    t_vals = np.asarray(t_vals, dtype=float)
    y_vals = np.asarray(y_vals, dtype=float)
    order = np.argsort(t_vals)
    t_vals, y_vals = t_vals[order], y_vals[order]
    nbr_t0 = y_vals[0]
    if nbr_pre is None:
        nbr_pre = nbr_t0

    # Geç dönem (ilk yılın sıçramasından sonra) doğrusal trendi: modelden bağımsız kontrol.
    late = t_vals >= LATE_START
    late_fit = linregress(t_vals[late], y_vals[late]) if late.sum() >= MIN_LATE_POINTS else None
    late_rising = late_fit is not None and late_fit.slope > 0 and late_fit.pvalue < 0.05

    result = fit_saturation(t_vals, y_vals, nbr_pre, nbr_t0)
    if result is None:
        return None
    A, tau, N0 = result.x

    problems = []
    if tau > TAU_BOUNDS[1] * (1 - BOUND_TOLERANCE) or tau < TAU_BOUNDS[0] * (1 + BOUND_TOLERANCE):
        problems.append(f"tau ({tau:.2f} yıl) sınırına dayandı")
    if A > A_BOUNDS[1] * (1 - BOUND_TOLERANCE):
        problems.append(f"tavan A ({A:.3f}) sınırına dayandı — gözlem aralığında doygunluk yok")
    if late_rising:
        # Modelin tahminlerine, gözlemlere uygulanan doğrusal uydurmanın aynısı uygulanır;
        # model doğruysa iki eğim yakın olmalıdır. (Tek bir andaki model eğimiyle
        # karşılaştırmak, hızlı doyan dışbükey eğrilerde yanlış alarm verebilir.)
        model_late = linregress(t_vals[late], model(result.x, t_vals[late])).slope
        if model_late < PLATEAU_RATIO * late_fit.slope:
            problems.append(f"model ilk yıldan sonra {model_late:+.4f} NBR/yıl artış öngörüyor (neredeyse "
                            f"doymuş) ama gözlenen artış {late_fit.slope:+.4f} NBR/yıl")

    t_model = t_linear = np.nan
    status = "hayır" if problems else "evet"
    if problems:
        verdict = "doygunluk modeli GÜVENİLİR DEĞİL: " + "; ".join(problems)
    elif N0 >= nbr_pre:
        verdict = f"başlangıç düzeyi (N0={N0:.3f}) zaten yangın öncesinin ({nbr_pre:.3f}) üstünde — süre tanımsız"
    elif A > nbr_pre:
        t_model, verdict = model_recovery_time(result, nbr_pre, len(t_vals))
    elif late_rising:
        # Model mevcut çok yıllık veriye uyabilir ama tavanı esasen ilk yılın sıçramasından belirlenir;
        # artış sürerken "yangın öncesinin altında plato" sonucu veriden değil model biçiminden gelir.
        problems.append("tavan yangın öncesinin altında ama artış sürüyor: plato veriyle belirlenemiyor")
        status = "belirsiz"
        verdict = (f"BELİRSİZ: model tavanı (A={A:.3f}) yangın öncesinin ({nbr_pre:.3f}) altında buluyor, "
                   f"ancak ilk yıldan sonra artış anlamlı biçimde sürüyor; mevcut veri doygunluk "
                   "düzeyini belirlemeye yetmiyor — plato bulgusu desteklenmiyor")
    else:
        verdict = (f"tavan (A={A:.3f}) < yangın öncesi ({nbr_pre:.3f}) ve ilk yıldan sonra anlamlı artış yok "
                   "→ toparlanma yangın öncesinin altında duraklamış görünüyor")

    if late_rising:
        t_linear = float((nbr_pre - late_fit.intercept) / late_fit.slope)
        late_str = (f"ilk yıldan sonra (t ≥ {LATE_START}) doğrusal artış {late_fit.slope:+.4f} NBR/yıl "
                    f"(p={late_fit.pvalue:.1e}); bu hızla yangın öncesine ~{t_linear:.0f}. yılda "
                    "ulaşılır (artış yavaşlarsa daha geç)")
    elif late_fit is not None:
        late_str = (f"ilk yıldan sonra anlamlı artış yok ({late_fit.slope:+.4f} NBR/yıl, "
                    f"p={late_fit.pvalue:.2f}) — toparlanma duraklamış olabilir")
    else:
        late_str = "ilk yıldan sonrası için yeterli gözlem yok"

    return RecoveryAssessment(params=result.x, status=status, verdict=verdict, late_str=late_str,
                              problems=problems, t_model=t_model, t_linear=t_linear, late_fit=late_fit)
