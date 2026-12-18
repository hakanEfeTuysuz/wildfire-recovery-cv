"""Yoğun zaman serisinin tarih başına maliyetini ölçer (build_dense_timeseries.py'nin
tamamlanmış bir seride iş yapmadan bitmesi nedeniyle ayrı ölçülür).

    python scripts/benchmark_dense_date.py --year 2025 --n 3

Her tarih için: STAC araması, bant okuma + NBR/maske, referans ızgaraya hizalama ve
sınıf ortalamaları ayrı ayrı zamanlanır. Sonuç outputs/tables/performance_dense_date.csv.
Çıktı CSV'leri (yoğun seri) değiştirilmez.
"""
import argparse
import gc
import resource
import time

import pandas as pd

from wildfire.config import TABLES_DIR
from wildfire.imagery import align_to_reference, compute_nbr_and_mask, get_dates_in_window, load_fire_reference
from wildfire.severity import class_means


def rss_peak_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2025)
    ap.add_argument("--n", type=int, default=3, help="ölçülecek tarih sayısı")
    args = ap.parse_args()

    t = time.perf_counter()
    ref = load_fire_reference()
    t_ref = time.perf_counter() - t
    print(f"Referans (2021 öncesi/sonrası + WorldCover): {t_ref:.1f} s, tepe bellek {rss_peak_mb():.0f} MB")

    t = time.perf_counter()
    dates = get_dates_in_window(args.year)
    t_search = time.perf_counter() - t
    print(f"{args.year} yaz penceresi araması: {len(dates)} tarih, {t_search:.1f} s")

    rows = [{"asama": "referans_yukleme", "tarih": "", "karo": "", "sure_s": round(t_ref, 1),
             "tepe_bellek_mb": round(rss_peak_mb())}]
    for date, items in dates[:args.n]:
        timings = {}
        t = time.perf_counter()
        nbr, mask = compute_nbr_and_mask(items)
        timings["okuma_nbr_maske"] = time.perf_counter() - t
        t = time.perf_counter()
        nbr, mask = align_to_reference(nbr, mask, ref.nbr_pre)
        timings["hizalama"] = time.perf_counter() - t
        t = time.perf_counter()
        class_means(nbr.values, (mask & ref.forest_mask).values, ref.severity_class, label=str(date))
        timings["sinif_ortalamalari"] = time.perf_counter() - t
        nbr = mask = None
        gc.collect()
        total = sum(timings.values())
        print(f"{date} ({len(items)} karo): toplam {total:.1f} s  " +
              "  ".join(f"{k}={v:.1f}s" for k, v in timings.items()) + f"  tepe bellek {rss_peak_mb():.0f} MB")
        for k, v in list(timings.items()) + [("toplam", total)]:
            rows.append({"asama": k, "tarih": str(date), "karo": len(items), "sure_s": round(v, 1),
                         "tepe_bellek_mb": round(rss_peak_mb())})

    out = TABLES_DIR / "performance_dense_date.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Kaydedildi: {out}")


if __name__ == "__main__":
    main()
