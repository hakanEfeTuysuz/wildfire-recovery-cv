"""Yoğun zaman serisine doygunluk eğrisi uydurarak şiddet sınıfı bazında toparlanma süresi kestirimi."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from wildfire.config import EVENT, FIGURES_DIR, PIPELINE_VERSION, TABLES_DIR
from wildfire.recovery import LATE_START, MIN_POINTS, assess_recovery, model
from wildfire.severity import BURNED_LABELS


def main():
    df = pd.read_csv(TABLES_DIR / "recovery_timeseries_dense.csv")
    df = df.dropna(subset=["ortalama_nbr"])
    if "surum" not in df.columns or (df["surum"] != PIPELINE_VERSION).any():
        print(f"⚠ UYARI: yoğun zaman serisi güncel işleme sürümüyle (v{PIPELINE_VERSION}) üretilmemiş; "
              "sonuçlar eski (ör. ofset düzeltmesi öncesi) veriye dayanıyor olabilir. "
              "Önce build_dense_timeseries.py'yi çalıştırın.\n")

    severity_order = BURNED_LABELS
    colors = dict(zip(severity_order, ["tab:blue", "tab:orange", "tab:green", "tab:red"]))

    fig, ax = plt.subplots(figsize=(10, 7))
    rows = []
    for label in severity_order:
        sub = df[df["siddet_sinifi"] == label]
        if sub["t_yil"].notna().sum() < MIN_POINTS:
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

        res = assess_recovery(t_vals, y_vals, nbr_pre)
        if res is None:
            print(f"{label}: eğri uydurulamadı\n")
            continue
        A, tau, N0 = res.params
        late_fit, problems = res.late_fit, res.problems

        print(f"{label}  (n={len(t_vals)}, yangın öncesi NBR={nbr_pre:.3f}, son gözlem t={t_max:.1f} yıl)")
        print(f"  model: A={A:.3f}  tau={tau:.2f} yıl  N0={N0:.3f}")
        print(f"  → {res.verdict}")
        print(f"  └─ {res.late_str}\n")
        rows.append({
            "siddet_sinifi": label, "n_tarih": len(t_vals), "yangin_oncesi_nbr": round(nbr_pre, 4),
            "A": round(A, 4), "tau_yil": round(tau, 3), "N0": round(N0, 4),
            "model_guvenilir": res.status,
            "sorunlar": "; ".join(problems),
            "model_toparlanma_yil": round(res.t_model, 2),
            "gec_donem_egim_yil": round(late_fit.slope, 5) if late_fit is not None else np.nan,
            "gec_donem_p": late_fit.pvalue if late_fit is not None else np.nan,
            "dogrusal_toparlanma_yil": round(res.t_linear, 1),
        })

        ax.scatter(t_vals, y_vals, color=colors[label], s=15, alpha=0.6, label=f"{label} (gözlem, n={len(t_vals)})")
        t_plot = np.linspace(0, t_max if problems else 15, 200)
        ax.plot(t_plot, model(res.params, t_plot), color=colors[label], linestyle=":" if problems else "--", alpha=0.8)
        if late_fit is not None:
            tl = np.array([LATE_START, t_max])
            ax.plot(tl, late_fit.intercept + late_fit.slope * tl, color=colors[label], linewidth=2, alpha=0.9)
        ax.axhline(nbr_pre, color=colors[label], linestyle=":", alpha=0.3)

    out_csv = TABLES_DIR / "recovery_time.csv"
    pd.DataFrame(rows).to_csv(out_csv, index=False)

    ax.axvline(LATE_START, color="gray", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Yangından itibaren geçen yıl")
    ax.set_ylabel("Ortalama NBR")
    ax.set_title(f"Toparlanma eğrileri — {EVENT.title}\n"
                 "noktalı: doygunluk modeli, kalın: ilk yıldan sonraki doğrusal trend "
                 "(soluk yatay çizgiler: yangın öncesi düzey)", fontsize=10)
    ax.legend(fontsize=8)
    plt.tight_layout()
    out_png = FIGURES_DIR / "recovery_curves.png"
    plt.savefig(out_png, dpi=150)
    print(f"Kaydedildi: {out_csv} ve {out_png}")


if __name__ == "__main__":
    main()