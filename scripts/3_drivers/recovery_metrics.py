"""Literatürdeki toparlanma göstergeleri (RdNBR, RRI, R80P, YrYr) ve T80.

Ağ erişimi gerektirmez. Girdiler:
  - outputs/tables/recovery_timeseries.csv       (yıllık seri; ham ve kontrol düzeltmeli)
  - outputs/tables/recovery_timeseries_dense.csv (yoğun seri; T80 için)
  - data/interim/recovery_dataset.npz             (piksel bazında; analyze_recovery_drivers.py)
Tanımlar: src/wildfire/metrics.py.
"""
import numpy as np
import pandas as pd
from wildfire.config import TABLES_DIR, PIPELINE_VERSION
from wildfire.het import load_dataset
from wildfire.metrics import (
    RECOVERY_TARGET, first_crossing_time, linear_time_to, r80p, rdnbr, rri, yryr,
)
from wildfire.recovery import MIN_POINTS, assess_recovery, recovery_time
from wildfire.severity import BURNED_CLASSES, BURNED_LABELS, SEVERITY_LABELS

YEAR_4, YEAR_5 = "2025", "2026"


def class_indices(sub, column):
    """Bir sınıfın yıllık serisinden RRI, R80P, YrYr (sınıf ortalaması üzerinden)."""
    v = sub.set_index("donem")[column]
    pre, post, y4, y5 = v["2021_oncesi"], v["2021_sonrasi"], v[YEAR_4], v[YEAR_5]
    return {"RRI": float(rri(pre, post, y4, y5)), "R80P": float(r80p(pre, y4, y5)),
            "YrYr": float(yryr(post, y5))}


# --- 1. Sınıf ortalaması üzerinden göstergeler (yıllık seri) ---
annual = pd.read_csv(TABLES_DIR / "recovery_timeseries.csv")
dense = pd.read_csv(TABLES_DIR / "recovery_timeseries_dense.csv").dropna(subset=["ortalama_nbr"])
if "surum" not in dense.columns or (dense["surum"] != PIPELINE_VERSION).any():
    print(f"⚠ UYARI: yoğun zaman serisi güncel işleme sürümüyle (v{PIPELINE_VERSION}) üretilmemiş.\n")

rows = []
print(f"=== Sınıf ortalaması üzerinden göstergeler (y = 2021, y+4 = {YEAR_4}, y+5 = {YEAR_5}) ===")
print("    ham: ölçülen NBR; kontrol: yanmamış ormandaki yıllar arası değişim çıkarılmış NBR\n")
for label in BURNED_LABELS:
    sub = annual[annual["siddet_sinifi"] == label]
    raw = class_indices(sub, "ortalama_nbr")
    ctl = class_indices(sub, "kontrole_gore_nbr")
    nbr_pre = float(sub.set_index("donem").loc["2021_oncesi", "ortalama_nbr"])
    target = RECOVERY_TARGET * nbr_pre

    # --- 2. T80 (yoğun seri, ham NBR) ---
    d = dense[dense["siddet_sinifi"] == label]
    fit = d[d["t_yil"].notna()].sort_values("t_yil")
    t_vals, y_vals = fit["t_yil"].to_numpy(float), fit["ortalama_nbr"].to_numpy(float)
    t80_obs = first_crossing_time(t_vals, y_vals, target)
    t80_lin = t80_model = np.nan
    if len(t_vals) >= MIN_POINTS:
        res = assess_recovery(t_vals, y_vals, nbr_pre)
        if res is not None:
            t80_lin = linear_time_to(res.late_fit, target)
            if res.status == "evet":
                t80_model = recovery_time(res.params, target)

    t_max = float(t_vals.max()) if len(t_vals) else np.nan
    print(f"{label}  (yangın öncesi NBR = {nbr_pre:.3f}, %80 hedefi = {target:.3f})")
    print(f"  RRI  ham {raw['RRI']:.3f}   kontrol {ctl['RRI']:.3f}")
    print(f"  R80P ham {raw['R80P']:.3f}   kontrol {ctl['R80P']:.3f}   (≥ 1: %80'e dönüldü)")
    print(f"  YrYr ham {raw['YrYr']:+.4f}  kontrol {ctl['YrYr']:+.4f} NBR/yıl")
    if np.isfinite(t80_obs):
        print(f"  T80: gözlemde {t80_obs:.1f}. yılda ulaşıldı")
    else:
        lin = f"{t80_lin:.1f}. yılda" if np.isfinite(t80_lin) else "hesaplanamıyor"
        print(f"  T80: gözlem süresinde ({t_max:.1f} yıl) ulaşılmadı; "
              f"ilk yıldan sonraki doğrusal hızla ~{lin} (ham NBR)")
    if np.isfinite(t80_model):
        print(f"       doygunluk modeline göre {t80_model:.1f}. yıl")
    print()
    rows.append({
        "siddet_sinifi": label, "yangin_oncesi_nbr": round(nbr_pre, 4),
        "RRI_ham": round(raw["RRI"], 4), "RRI_kontrol": round(ctl["RRI"], 4),
        "R80P_ham": round(raw["R80P"], 4), "R80P_kontrol": round(ctl["R80P"], 4),
        "YrYr_ham": round(raw["YrYr"], 5), "YrYr_kontrol": round(ctl["YrYr"], 5),
        "T80_gozlenen_yil": round(t80_obs, 2), "T80_dogrusal_yil": round(t80_lin, 1),
        "T80_model_yil": round(t80_model, 2), "son_gozlem_yil": round(t_max, 2),
    })

out_class = TABLES_DIR / "recovery_metrics.csv"
pd.DataFrame(rows).to_csv(out_class, index=False)

# --- 3. Piksel bazında göstergeler ---
data = load_dataset()
if "nbr_2025" not in data:
    raise SystemExit("recovery_dataset.npz içinde nbr_2025 yok; önce analyze_recovery_drivers.py'yi çalıştırın.")
pre = data["baseline_vigor"].astype("float64")
dnbr = data["dnbr_value"].astype("float64")
post = pre - dnbr
y4 = data["nbr_2025"].astype("float64")
y5 = data["nbr_2026"].astype("float64")
sev = data["severity_class"]
pix = {
    "RdNBR": rdnbr(dnbr, pre),
    "RRI": rri(pre, post, y4, y5),
    "R80P": r80p(pre, y4, y5),
    "YrYr": yryr(post, y5),
}
print(f"=== Piksel bazında (2025: {data.get('nbr_2025_date', '?')}, 2026: {data.get('nbr_2026_date', '?')}) ===")
print("    medyan [%25–%75]; R80P ≥ 1 olan piksellerin oranı\n")
pix_rows = []
for c in BURNED_CLASSES:
    m = sev == c
    row = {"siddet_sinifi": SEVERITY_LABELS[c], "n_piksel": int(m.sum()),
           "nbr_2025_eksik_orani": round(float(np.mean(np.isnan(y4[m]))), 4)}
    parts = []
    for name, v in pix.items():
        q25, q50, q75 = np.nanpercentile(v[m], [25, 50, 75])
        row.update({f"{name}_medyan": round(q50, 4), f"{name}_q25": round(q25, 4), f"{name}_q75": round(q75, 4)})
        parts.append(f"{name} {q50:.3f} [{q25:.3f}–{q75:.3f}]")
    reached = r80p(pre[m], y4[m], y5[m])
    row["R80P_ulasan_oran"] = round(float(np.nanmean(reached >= 1)), 4)
    pix_rows.append(row)
    print(f"{SEVERITY_LABELS[c]}  (n = {m.sum():,}, 2025 eksik %{100 * row['nbr_2025_eksik_orani']:.1f})")
    print("  " + "\n  ".join(parts))
    print(f"  %80'e dönen piksel oranı: %{100 * row['R80P_ulasan_oran']:.1f}\n")

out_pix = TABLES_DIR / "recovery_metrics_pixels.csv"
pd.DataFrame(pix_rows).to_csv(out_pix, index=False)
print(f"Kaydedildi: {out_class} ve {out_pix}")
