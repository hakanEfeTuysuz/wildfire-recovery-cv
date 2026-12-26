"""Yıllık (her yılın en az bulutlu Ağustos görüntüsü) şiddet sınıfı bazında NBR zaman serisi."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from wildfire.config import (
    BBOX_4326, EVENT, FIGURES_DIR, POST_FIRE_DATE, POST_PERIOD_LABEL,
    PRE_FIRE_DATE, PRE_PERIOD_LABEL, TABLES_DIR, TARGET_YEAR,
)
from wildfire.imagery import align_to_reference, compute_nbr_and_mask, find_best_august_date, load_fire_reference
from wildfire.severity import BURNED_CLASSES, CONTROL_CLASS, CONTROL_LABEL, SEVERITY_LABELS, class_means


def main():
    ref = load_fire_reference(pre_date=PRE_FIRE_DATE, post_date=POST_FIRE_DATE, bbox=BBOX_4326)
    nbr_pre, mask_pre, forest_mask = ref.nbr_pre, ref.mask_pre, ref.forest_mask
    severity_labels = SEVERITY_LABELS
    severity_class = ref.severity_class

    records = []

    def mean_nbr_per_class(nbr_array, valid_2d, label):
        for r in class_means(nbr_array.values, valid_2d, severity_class, label=label,
                             classes=[CONTROL_CLASS] + BURNED_CLASSES):
            records.append({"donem": label, "siddet_sinifi": severity_labels[r["sinif"]],
                            "ortalama_nbr": r["ortalama"], "kapsama": round(r["kapsama"], 4)})

    mean_nbr_per_class(nbr_pre, (mask_pre & forest_mask).values, PRE_PERIOD_LABEL)
    mean_nbr_per_class(ref.nbr_post, ref.valid.values, POST_PERIOD_LABEL)

    for year in range(EVENT.fire_year + 1, TARGET_YEAR + 1):
        print(f"=== {year} Ağustos ===")
        best_date, items = find_best_august_date(year, bbox=BBOX_4326)
        if not items:
            print(f"  {year} için uygun (bulutsuz) görüntü bulunamadı, atlanıyor")
            continue
        print(f"  Seçilen tarih: {best_date}")
        nbr_year, mask_year = compute_nbr_and_mask(items, bbox=BBOX_4326)
        nbr_year, mask_year = align_to_reference(nbr_year, mask_year, nbr_pre)
        valid_year = (mask_year & forest_mask).values
        mean_nbr_per_class(nbr_year, valid_year, str(year))

    df = pd.DataFrame(records)
    control = df[df["siddet_sinifi"] == CONTROL_LABEL].set_index("donem")["ortalama_nbr"]
    if PRE_PERIOD_LABEL in control.index:
        drift = (control - control[PRE_PERIOD_LABEL]).reindex(df["donem"]).values
        df["kontrol_sapmasi"] = np.round(drift, 4)
        df["kontrole_gore_nbr"] = df["ortalama_nbr"] - drift
    else:
        print("⚠ Kontrol grubunun yangın öncesi ortalaması hesaplanamadı; düzeltme yapılmadı.")
    out_csv = TABLES_DIR / "recovery_timeseries.csv"
    df.to_csv(out_csv, index=False)
    print(df)

    fig, ax = plt.subplots(figsize=(9, 6))
    for label in [SEVERITY_LABELS[i] for i in BURNED_CLASSES]:
        sub = df[df["siddet_sinifi"] == label]
        ax.plot(sub["donem"], sub["ortalama_nbr"], marker="o", label=label)
    sub = df[df["siddet_sinifi"] == CONTROL_LABEL]
    ax.plot(sub["donem"], sub["ortalama_nbr"], marker="s", color="gray", linestyle="--",
            label=f"{CONTROL_LABEL} (kontrol)")
    ax.axhline(0, color="gray", linestyle="--", linewidth=0.8)
    ax.set_ylabel("Ortalama NBR")
    ax.set_title(f"Yangın Sonrası Toparlanma — {EVENT.title}")
    ax.legend()
    plt.xticks(rotation=45)
    plt.tight_layout()
    out_png = FIGURES_DIR / "recovery_timeseries.png"
    plt.savefig(out_png, dpi=150)
    print(f"Kaydedildi: {out_csv} ve {out_png}")


if __name__ == "__main__":
    main()