"""Yoğun zaman serisi: her yılın olay penceresindeki tüm bulutsuz görüntüler.
Uzun sürer; kesilirse kaldığı tarihten devam eder."""
import gc
import os
from datetime import date, timedelta
import numpy as np
import pandas as pd
from wildfire.config import (
    BBOX_4326, EVENT, INTERIM_DIR, PIPELINE_VERSION,
    POST_FIRE_DATE, PRE_FIRE_DATE, TABLES_DIR, TARGET_YEAR,
)
from wildfire.imagery import align_to_reference, compute_nbr_and_mask, get_dates_in_window, load_fire_reference
from wildfire.severity import SEVERITY_LABELS, class_means


def append_rows(rows, out_path):
    if not rows:
        return
    df_chunk = pd.DataFrame(rows)
    write_header = not os.path.exists(out_path)
    df_chunk.to_csv(out_path, mode="a", header=write_header, index=False)


def main():
    out_path = TABLES_DIR / "recovery_timeseries_dense.csv"
    t0_date = date.fromisoformat(POST_FIRE_DATE)
    first_post_date = t0_date + timedelta(days=1)
    first_post_mmdd = first_post_date.strftime("%m-%d")

    if os.path.exists(out_path):
        existing = pd.read_csv(out_path)
        if "surum" not in existing.columns or (existing["surum"] != PIPELINE_VERSION).any():
            backup = INTERIM_DIR / f"{out_path.stem}_eski_{date.today()}.csv"
            os.replace(out_path, backup)
            print(f"Mevcut dosya eski bir işleme sürümüne ait; {backup} olarak yedeklendi, baştan başlanıyor")
            existing = pd.DataFrame(columns=["tarih", "ortalama_nbr"])
        done_dates = set(existing.dropna(subset=["ortalama_nbr"])["tarih"].astype(str).unique())
        bad_dates = set(existing["tarih"].astype(str).unique()) - done_dates
        if bad_dates:
            print(f"{len(bad_dates)} tarih önceki çalıştırmada bozuk (NaN) veri bırakmış, yeniden denenecek")
    else:
        done_dates = set()

    ref = load_fire_reference(pre_date=PRE_FIRE_DATE, post_date=POST_FIRE_DATE, bbox=BBOX_4326)
    nbr_pre, mask_pre, forest_mask = ref.nbr_pre, ref.mask_pre, ref.forest_mask
    severity_class = ref.severity_class

    def build_rows(nbr_values, valid_2d, tarih, t_yil):
        return [
            {"tarih": tarih, "t_yil": t_yil, "siddet_sinifi": SEVERITY_LABELS[r["sinif"]],
             "ortalama_nbr": r["ortalama"], "n_piksel": r["n_piksel"], "kapsama": round(r["kapsama"], 4),
             "surum": PIPELINE_VERSION}
            for r in class_means(nbr_values, valid_2d, severity_class, label=tarih)
        ]

    if str(t0_date) not in done_dates:
        append_rows(build_rows(ref.nbr_post.values, ref.valid.values, str(t0_date), 0.0), out_path)
        done_dates.add(str(t0_date))
    if PRE_FIRE_DATE not in done_dates:
        append_rows(build_rows(nbr_pre.values, (mask_pre & forest_mask).values, PRE_FIRE_DATE, np.nan), out_path)
        done_dates.add(PRE_FIRE_DATE)

    for year in range(t0_date.year, TARGET_YEAR + 1):
        if year == t0_date.year:
            if first_post_date.year > t0_date.year:
                continue
            start = max(EVENT.season_start, first_post_mmdd)
        else:
            start = EVENT.season_start
        if start > EVENT.season_end:
            continue

        print(f"--- {year} yaz penceresi ({start} - {EVENT.season_end}) taranıyor ---")
        date_items = get_dates_in_window(
            year, start_mmdd=start, end_mmdd=EVENT.season_end, bbox=BBOX_4326
        )
        print(f"  {len(date_items)} uygun tarih bulundu")
        for d, items in date_items:
            tarih_str = str(d)
            if tarih_str in done_dates:
                print(f"  {d} zaten işlenmiş, atlanıyor")
                continue
            t_yil = (d - t0_date).days / 365.25
            if t_yil <= 0:
                continue
            print(f"  {d} işleniyor (t={t_yil:.2f} yıl, {len(items)} görüntü)")
            nbr_d = mask_d = valid_d = None
            try:
                nbr_d, mask_d = compute_nbr_and_mask(items, bbox=BBOX_4326)
                nbr_d, mask_d = align_to_reference(nbr_d, mask_d, nbr_pre)
                valid_d = (mask_d & forest_mask).values
                append_rows(build_rows(nbr_d.values, valid_d, tarih_str, t_yil), out_path)
                done_dates.add(tarih_str)
            except Exception as e:
                print(f"  [UYARI] {d} işlenemedi, atlanıyor: {type(e).__name__}: {str(e)[:200]}")
                continue
            finally:
                nbr_d = mask_d = valid_d = None
                gc.collect()

    print(f"\nBitti. Tüm sonuçlar {out_path} dosyasında birikti.")
    final_df = pd.read_csv(out_path)
    print(final_df.groupby("siddet_sinifi")["t_yil"].count())


if __name__ == "__main__":
    main()