"""Literatürde kullanılan yanık şiddeti ve toparlanma göstergeleri.

Bütün NBR değerleri ölçeklenmemiş (−1…1) kabul edilir. Yangın yılı ``y`` için
"yangın sonrası" ``y`` yılındaki referans görüntü, ``y+N-1`` ve ``y+N`` ise
sırasıyla önceki ve hedef analiz yıllarının yazlarıdır (ör. 2021 yangını ve
2026 hedef yılı için N = 5, yani 2025 ve 2026 yazları).

- RdNBR (Miller ve Thode 2007): yangın öncesi bitki yoğunluğuna göre göreli dNBR.
  Özgün tanımda NBR ve dNBR 1000 ile çarpılmış olarak kullanılır:
  RdNBR = dNBR / sqrt(|NBR_önce / 1000|). Ölçeklenmemiş NBR ile bu,
  1000·dNBR / sqrt(|NBR_önce|) demektir; literatürdeki eşiklerle aynı birimi vermesi için
  bu biçim kullanılır. |NBR_önce| < 0,001 ise payda 0,001 alınır.
- RRI, R80P, YrYr (Frazier vd. 2018; Kennedy vd. 2012):
    RRI  = (max(NBR_y+N-1, NBR_y+N) − NBR_y) / (NBR_önce − NBR_y)   kaybın geri gelen oranı
    R80P = max(NBR_y+N-1, NBR_y+N) / (0,8 · NBR_önce)                ≥ 1: önceki düzeyin %80'ine dönüldü
    YrYr = (NBR_y+N − NBR_y) / N                                     yıllık ortalama artış (çağıran betik years geçer)
- T80: NBR'nin yangın öncesi düzeyin %80'ine ilk ulaştığı süre (yıl).
"""
import numpy as np

RDNBR_MIN_ABS_PRE = 0.001
RECOVERY_TARGET = 0.8    # R80P ve T80: yangın öncesi düzeyin bu oranı
YRYR_YEARS = 5


def rdnbr(dnbr, nbr_pre):
    """Göreli dNBR (×1000 ölçeğinde, Miller ve Thode 2007)."""
    dnbr = np.asarray(dnbr, dtype="float64")
    denom = np.sqrt(np.maximum(np.abs(np.asarray(nbr_pre, dtype="float64")), RDNBR_MIN_ABS_PRE))
    return 1000.0 * dnbr / denom


def _late_max(nbr_y4, nbr_y5):
    """Ardışık iki yılın (y+N-1 ve y+N) büyüğü; biri eksikse (NaN) diğeri kullanılır."""
    y4 = np.asarray(nbr_y4, dtype="float64")
    y5 = np.asarray(nbr_y5, dtype="float64")
    return np.where(np.isnan(y4), y5, np.where(np.isnan(y5), y4, np.maximum(y4, y5)))


def rri(nbr_pre, nbr_post, nbr_y4, nbr_y5):
    """Toparlanma oranı: yangınla kaybedilen NBR'nin y+N-1 / y+N döneminde geri gelen kesri.
    Kayıp yoksa (NBR_önce ≤ NBR_sonra) tanımsızdır (NaN)."""
    pre = np.asarray(nbr_pre, dtype="float64")
    post = np.asarray(nbr_post, dtype="float64")
    loss = pre - post
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(loss > 0, (_late_max(nbr_y4, nbr_y5) - post) / loss, np.nan)


def r80p(nbr_pre, nbr_y4, nbr_y5, target=RECOVERY_TARGET):
    """Hedef dönem (y+N-1 / y+N) NBR'sinin yangın öncesi düzeyin %80'ine oranı. NBR_önce ≤ 0 ise NaN."""
    pre = np.asarray(nbr_pre, dtype="float64")
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(pre > 0, _late_max(nbr_y4, nbr_y5) / (target * pre), np.nan)


def yryr(nbr_post, nbr_y5, years=YRYR_YEARS):
    """Yangından sonraki ``years`` yılın ortalama yıllık NBR artışı."""
    return (np.asarray(nbr_y5, dtype="float64") - np.asarray(nbr_post, dtype="float64")) / years


def first_crossing_time(t_vals, y_vals, target):
    """y'nin target'a ilk ulaştığı t. Ulaşılan noktayla bir önceki nokta arasında doğrusal
    ara değer kullanılır; ilk gözlem zaten hedefteyse onun zamanı döner. Ulaşılmadıysa NaN."""
    t = np.asarray(t_vals, dtype="float64")
    y = np.asarray(y_vals, dtype="float64")
    order = np.argsort(t)
    t, y = t[order], y[order]
    hit = np.flatnonzero(y >= target)
    if hit.size == 0:
        return np.nan
    i = hit[0]
    if i == 0:
        return float(t[0])
    t0, t1, y0, y1 = t[i - 1], t[i], y[i - 1], y[i]
    return float(t0 + (target - y0) * (t1 - t0) / (y1 - y0))


def linear_time_to(late_fit, target, alpha=0.05):
    """Doğrusal trend (scipy linregress sonucu) target düzeyine hangi t'de ulaşır?
    Trend anlamlı biçimde artmıyorsa NaN."""
    if late_fit is None or late_fit.slope <= 0 or late_fit.pvalue >= alpha:
        return np.nan
    return float((target - late_fit.intercept) / late_fit.slope)