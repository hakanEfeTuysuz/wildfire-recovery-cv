"""Literatürdeki toparlanma göstergeleri (RdNBR, RRI, R80P, YrYr) ve T80."""
import numpy as np
import pandas as pd
import rasterio
from wildfire.config import (
    BASELINE_YEARS, EVENT, PIPELINE_VERSION, POST_PERIOD_LABEL,
    PRE_FIRE_BASELINE_TIF, PRE_FIRE_DATE, PRE_PERIOD_LABEL, TABLES_DIR, TARGET_YEAR,
)
from wildfire.het import load_dataset, main_date, prev_date, prev_nbr, target_nbr
from wildfire.metrics import (
    RECOVERY_TARGET, first_crossing_time, linear_time_to, r80p, rdnbr, rri, yryr,
)
from wildfire.recovery import MIN_POINTS, assess_recovery, recovery_time
from wildfire.severity import BURNED_CLASSES, BURNED_LABELS, CONTROL_LABEL, SEVERITY_LABELS


def indices(pre, v, prev_year_str, target_year_str, years):
    post, y_prev, y_target = v[POST_PERIOD_LABEL], v[prev_year_str], v[target_year_str]
    return {
        "RRI": float(rri(pre, post, y_prev, y_target)),
        "R80P": float(r80p(pre, y_prev, y_target)),
        "YrYr": float(yryr(post, y_target, years=years)),
    }


def main():
    if EVENT.yryr_years <= 0:
        raise ValueError(f"{EVENT.name}: target_year ({TARGET_YEAR}) fire_year ({EVENT.fire_year})'dan büyük olmalı.")

    prev_year = TARGET_YEAR - 1
    prev_year_str, target_year_str = str(prev_year), str(TARGET_YEAR)
    years = EVENT.yryr_years
    baseline_csv = TABLES_DIR / "prefire_baseline.csv"
    baseline_span = f"{min(BASELINE_YEARS)}–{max(BASELINE_YEARS)}"

    annual = pd.read_csv(TABLES_DIR / "recovery_timeseries.csv")
    dense = pd.read_csv(TABLES_DIR / "recovery_timeseries_dense.csv").dropna(subset=["ortalama_nbr"])
    if "surum" not in dense.columns or (dense["surum"] != PIPELINE_VERSION).any():
        print(f"⚠ UYARI: yoğun zaman serisi güncel işleme sürümüyle (v{PIPELINE_VERSION}) üretilmemiş.\n")

    series = {lab: g.set_index("donem")["ortalama_nbr"] for lab, g in annual.groupby("siddet_sinifi")}
    control = series[CONTROL_LABEL]

    baselines = {"tek": {lab: float(s[PRE_PERIOD_LABEL]) for lab, s in series.items()}}
    if baseline_csv.exists():
        b = pd.read_csv(baseline_csv)
        baselines["medyan"] = dict(zip(b["siddet_sinifi"], b["medyan_referans"].astype(float)))
    else:
        print("⚠ prefire_baseline.csv yok; yalnızca tek görüntü referansı kullanılıyor "
              "(build_prefire_baseline.py'yi çalıştırın).\n")
    names = {"tek": f"tek görüntü {PRE_FIRE_DATE}", "medyan": f"{baseline_span} yaz medyanı"}

    rows = []
    print(f"=== Sınıf ortalaması üzerinden göstergeler ({EVENT.title}: y={EVENT.fire_year}, "
          f"y+{years - 1}={prev_year}, y+{years}={TARGET_YEAR}) ===")
    print("    ham: ölçülen NBR; kontrol: yanmamış ormanın referansa göre değişimi çıkarılmış NBR\n")
    for label in BURNED_LABELS:
        v = series[label]
        d = dense[dense["siddet_sinifi"] == label]
        fit = d[d["t_yil"].notna()].sort_values("t_yil")
        t_vals, y_vals = fit["t_yil"].to_numpy(float), fit["ortalama_nbr"].to_numpy(float)
        t_max = float(t_vals.max()) if len(t_vals) else np.nan
        res = assess_recovery(t_vals, y_vals, baselines["tek"][label]) if len(t_vals) >= MIN_POINTS else None

        row = {"siddet_sinifi": label, "son_gozlem_yil": round(t_max, 2)}
        print(label)
        for key, base in baselines.items():
            pre = base[label]
            corrected = v - (control - base[CONTROL_LABEL])
            raw = indices(pre, v, prev_year_str, target_year_str, years)
            ctl = indices(pre, corrected, prev_year_str, target_year_str, years)
            target = RECOVERY_TARGET * pre
            t80_obs = first_crossing_time(t_vals, y_vals, target)
            t80_lin = linear_time_to(res.late_fit, target) if res is not None else np.nan
            t80_model = recovery_time(res.params, target) if res is not None and res.status == "evet" else np.nan
            sfx = "" if key == "tek" else "_medyan"
            row.update({
                f"yangin_oncesi_nbr{sfx}": round(pre, 4),
                f"RRI_ham{sfx}": round(raw["RRI"], 4), f"RRI_kontrol{sfx}": round(ctl["RRI"], 4),
                f"R80P_ham{sfx}": round(raw["R80P"], 4), f"R80P_kontrol{sfx}": round(ctl["R80P"], 4),
                f"T80_gozlenen_yil{sfx}": round(t80_obs, 2), f"T80_dogrusal_yil{sfx}": round(t80_lin, 1),
                f"T80_model_yil{sfx}": round(t80_model, 2),
            })
            if key == "tek":
                row.update({"YrYr_ham": round(raw["YrYr"], 5), "YrYr_kontrol": round(ctl["YrYr"], 5)})
            if np.isfinite(t80_obs):
                t80 = f"gözlemde {t80_obs:.1f}. yılda ulaşıldı"
            else:
                lin = f"~{t80_lin:.1f}. yılda" if np.isfinite(t80_lin) else "hesaplanamıyor"
                t80 = f"{t_max:.1f} yılda ulaşılmadı; doğrusal hızla {lin}"
            print(f"  [{names[key]}] öncesi NBR {pre:.3f}, %80 hedefi {target:.3f}")
            print(f"    RRI ham {raw['RRI']:.3f} / kontrol {ctl['RRI']:.3f}   "
                  f"R80P ham {raw['R80P']:.3f} / kontrol {ctl['R80P']:.3f}   T80: {t80}")
            if np.isfinite(t80_model):
                print(f"    doygunluk modeline göre T80 {t80_model:.1f}. yıl")
        print(f"  YrYr ham {row['YrYr_ham']:+.4f} / kontrol {row['YrYr_kontrol']:+.4f} NBR/yıl\n")
        rows.append(row)

    out_class = TABLES_DIR / "recovery_metrics.csv"
    pd.DataFrame(rows).to_csv(out_class, index=False)

    data = load_dataset()
    try:
        y4 = prev_nbr(data)
    except KeyError:
        raise SystemExit("recovery_dataset.npz içinde bir önceki yıl (nbr_prev) yok; önce analyze_recovery_drivers.py'yi çalıştırın.")
    pre = data["baseline_vigor"].astype("float64")
    dnbr = data["dnbr_value"].astype("float64")
    post = pre - dnbr
    y5 = target_nbr(data)
    sev = data["severity_class"]
    pix = {
        "RdNBR": rdnbr(dnbr, pre),
        "RRI": rri(pre, post, y4, y5),
        "R80P": r80p(pre, y4, y5),
        "YrYr": yryr(post, y5, years=years),
    }
    pre_med = None
    if PRE_FIRE_BASELINE_TIF.exists():
        with rasterio.open(PRE_FIRE_BASELINE_TIF) as src:
            rows_i, cols_i = rasterio.transform.rowcol(src.transform, data["x_coord"], data["y_coord"])
            pre_med = src.read(1)[np.asarray(rows_i), np.asarray(cols_i)].astype("float64")
        pix["RRI_medyan"] = rri(pre_med, post, y4, y5)
        pix["R80P_medyan"] = r80p(pre_med, y4, y5)
        ok = np.isfinite(pre_med)
        print(f"=== Yangın öncesi referanslar (piksel bazında, n = {ok.sum():,}) ===")
        print(f"  r(tek görüntü, medyan) = {np.corrcoef(pre[ok], pre_med[ok])[0, 1]:.3f}; "
              f"fark (medyan − tek) medyanı {np.median(pre_med[ok] - pre[ok]):+.4f}\n")

    print(f"=== Piksel bazında ({prev_year}: {prev_date(data)}, {TARGET_YEAR}: {main_date(data)}) ===")
    print("    medyan [%25–%75]; R80P ≥ 1 olan piksellerin oranı\n")
    pix_rows = []
    for c in BURNED_CLASSES:
        m = sev == c
        row = {"siddet_sinifi": SEVERITY_LABELS[c], "n_piksel": int(m.sum()),
               "nbr_prev_eksik_orani": round(float(np.mean(np.isnan(y4[m]))), 4)}
        parts = []
        for name, v in pix.items():
            q25, q50, q75 = np.nanpercentile(v[m], [25, 50, 75])
            row.update({f"{name}_medyan": round(q50, 4), f"{name}_q25": round(q25, 4), f"{name}_q75": round(q75, 4)})
            parts.append(f"{name} {q50:.3f} [{q25:.3f}–{q75:.3f}]")
        r_one = pix["R80P"][m]
        row["R80P_ulasan_oran"] = round(float(np.mean(r_one[np.isfinite(r_one)] >= 1)), 4)
        line = f"  %80'e dönen piksel oranı: %{100 * row['R80P_ulasan_oran']:.1f} (tek görüntü)"
        if pre_med is not None:
            r_med = pix["R80P_medyan"][m]
            row["R80P_ulasan_oran_medyan"] = round(float(np.mean(r_med[np.isfinite(r_med)] >= 1)), 4)
            row["medyan_referans_eksik_orani"] = round(float(np.mean(np.isnan(pre_med[m]))), 4)
            line += f", %{100 * row['R80P_ulasan_oran_medyan']:.1f} ({baseline_span} medyanı)"
        pix_rows.append(row)
        print(f"{SEVERITY_LABELS[c]}  (n = {m.sum():,}, {prev_year} eksik %{100 * row['nbr_prev_eksik_orani']:.1f})")
        print("  " + "\n  ".join(parts))
        print(line + "\n")

    out_pix = TABLES_DIR / "recovery_metrics_pixels.csv"
    pd.DataFrame(pix_rows).to_csv(out_pix, index=False)
    print(f"Kaydedildi: {out_class} ve {out_pix}")


if __name__ == "__main__":
    main()