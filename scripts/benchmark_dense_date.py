"""Yoğun zaman serisinin tarih başına maliyetini ölçer.

    WILDFIRE_EVENT=manavgat python scripts/benchmark_dense_date.py --year 2025 --n 3
"""
import argparse
import gc
import resource
import time

import pandas as pd

from wildfire.config import BBOX_4326, EVENT, POST_FIRE_DATE, PRE_FIRE_DATE, TABLES_DIR, TARGET_YEAR
from wildfire.imagery import align_to_reference, compute_nbr_and_mask, get_dates_in_window, load_fire_reference
from wildfire.severity import class_means


def rss_peak_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=TARGET_YEAR - 1)
    ap.add_argument("--n", type=int, default=3, help="ölçülecek tarih sayısı")
    args = ap.parse_args()

    t = time.perf_counter()
    ref = load_fire_reference(pre_date=PRE_FIRE_DATE, post_date=POST_FIRE_DATE, bbox=BBOX_4326)
    t_ref = time.perf_counter() - t
    print(f"Referans ({EVENT.title}: {PRE_FIRE_DATE}/{POST_FIRE_DATE} + WorldCover): "
          f"{t_ref:.1f} s, tepe bellek {rss_peak_mb():.0f} MB")

    t = time.perf_counter()
    dates = get_dates_in_window(
        args.year, start_mmdd=EVENT.season_start, end_mmdd=EVENT.season_end, bbox=BBOX_4326
    )
    t_search = time.perf_counter() - t
    print(f"{args.year} yaz penceresi araması: {len(dates)} tarih, {t_search:.1f} s")

    rows = [{"asama": "referans_yukleme", "tarih": "", "karo": "", "sure_s": round(t_ref, 1),
             "tepe_bellek_mb": round(rss_peak_mb())}]
    for date, items in dates[:args.n]:
        timings = {}
        t = time.perf_counter()
        nbr, mask = compute_nbr_and_mask(items, bbox=BBOX_4326)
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