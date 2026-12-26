"""Yangın öncesi referans: olayın baseline_years yazlarının piksel bazında medyan NBR'si."""
import gc
import warnings

import numpy as np
import pandas as pd
import rasterio
import rioxarray
from wildfire.config import (
    BASELINE_YEARS, BBOX_4326, DNBR_TIF, EVENT, INTERIM_DIR, PIPELINE_VERSION,
    PRE_FIRE_BASELINE_TIF, PRE_FIRE_DATE, PRE_PERIOD_LABEL, TABLES_DIR,
)
from wildfire.imagery import align_to_reference, compute_nbr_and_mask, get_dates_in_window
from wildfire.severity import BURNED_CLASSES, CONTROL_CLASS, SEVERITY_LABELS, class_means, classify_severity

DATES_PER_YEAR = 4
MIN_OBS = 3
ROW_CHUNK = 500


def tiles(items):
    return {it.properties.get("s2:mgrs_tile", it.id.split("_")[5]) for it in items}


def main():
    ref = rioxarray.open_rasterio(DNBR_TIF, masked=True).squeeze(drop=True)
    valid = np.isfinite(ref.values)
    severity_class = classify_severity(ref.values)
    n_valid = int(valid.sum())
    print(f"Referans ızgara ({EVENT.title}): {ref.shape[1]} × {ref.shape[0]} piksel, geçerli {n_valid:,}")

    selected = []
    for year in BASELINE_YEARS:
        candidates = [
            (d, items)
            for d, items in get_dates_in_window(
                year,
                start_mmdd=EVENT.season_start,
                end_mmdd=EVENT.season_end,
                bbox=BBOX_4326,
            )
            if len(tiles(items)) >= EVENT.min_tiles
        ]
        candidates.sort(key=lambda c: max(it.properties["eo:cloud_cover"] for it in c[1]))
        chosen = sorted(candidates[:DATES_PER_YEAR], key=lambda c: c[0])
        print(f"{year}: {len(candidates)} uygun tarih, seçilen: {', '.join(str(d) for d, _ in chosen)}")
        selected.extend(chosen)

    if not selected:
        raise RuntimeError(
            f"{EVENT.name} için en az {EVENT.min_tiles} karolu uygun referans tarih bulunamadı."
        )

    stack = np.full((len(selected), n_valid), np.nan, dtype="float32")
    for i, (d, items) in enumerate(selected):
        cache = INTERIM_DIR / f"baseline_v{PIPELINE_VERSION}_{d}.npy"
        if cache.exists():
            stack[i] = np.load(cache)
            print(f"  {d}: önbellekten okundu")
            continue
        print(f"--- {d} okunuyor ---")
        nbr, good = compute_nbr_and_mask(items, bbox=BBOX_4326)
        nbr, good = align_to_reference(nbr, good, ref)
        v = np.where(good.values & np.isfinite(nbr.values), nbr.values, np.nan)[valid].astype("float32")
        np.save(cache, v)
        stack[i] = v
        print(f"  {d}: geçerli piksel oranı %{100 * np.isfinite(v).mean():.1f}")
        del nbr, good, v
        gc.collect()

    n_obs = np.isfinite(stack).sum(axis=0)
    median = np.full(n_valid, np.nan, dtype="float32")
    for start in range(0, n_valid, ROW_CHUNK * ref.shape[1]):
        stop = min(start + ROW_CHUNK * ref.shape[1], n_valid)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            median[start:stop] = np.nanmedian(stack[:, start:stop], axis=0)
    median[n_obs < MIN_OBS] = np.nan
    print(f"\nGözlem sayısı (piksel başına): medyan {np.median(n_obs):.0f}, "
          f"en az {MIN_OBS} gözlemi olan piksel oranı %{100 * np.mean(n_obs >= MIN_OBS):.1f}")

    grid = np.full(ref.shape, np.nan, dtype="float32")
    grid[valid] = median
    with rasterio.open(DNBR_TIF) as src:
        profile = src.profile
    profile.update(dtype="float32", nodata=np.nan, compress="deflate", tiled=True, blockxsize=512, blockysize=512)
    with rasterio.open(PRE_FIRE_BASELINE_TIF, "w", **profile) as dst:
        dst.write(grid, 1)
        dst.update_tags(
            dates=",".join(str(d) for d, _ in selected),
            min_obs=MIN_OBS,
            pipeline_version=PIPELINE_VERSION,
        )

    annual = pd.read_csv(TABLES_DIR / "recovery_timeseries.csv")
    single = annual[annual["donem"] == PRE_PERIOD_LABEL].set_index("siddet_sinifi")["ortalama_nbr"]
    baseline_span = f"{min(BASELINE_YEARS)}-{max(BASELINE_YEARS)}"
    rows = []
    print(f"\nSınıf ortalaması: tek görüntü ({PRE_FIRE_DATE}) ve {baseline_span} yaz medyanı")
    for r in class_means(grid, np.isfinite(grid), severity_class, label="medyan",
                         classes=[CONTROL_CLASS] + list(BURNED_CLASSES)):
        label = SEVERITY_LABELS[r["sinif"]]
        one = float(single.get(label, np.nan))
        rows.append({
            "siddet_sinifi": label,
            "medyan_referans": round(r["ortalama"], 4),
            "tek_goruntu_oncesi": round(one, 4),
            "fark": round(r["ortalama"] - one, 4),
            "kapsama": round(r["kapsama"], 4),
            "n_piksel": r["n_piksel"],
            "tarih_sayisi": len(selected),
            "referans_yillari": baseline_span,
            "oncesi_tarih": PRE_FIRE_DATE,
            "surum": PIPELINE_VERSION,
        })
        print(f"  {label:20s}: medyan {r['ortalama']:.3f}  tek görüntü {one:.3f}  "
              f"fark {r['ortalama'] - one:+.3f}  (kapsama %{100 * r['kapsama']:.1f})")

    out_csv = TABLES_DIR / "prefire_baseline.csv"
    pd.DataFrame(rows).to_csv(out_csv, index=False)
    print(f"\nKaydedildi: {PRE_FIRE_BASELINE_TIF} ve {out_csv}")


if __name__ == "__main__":
    main()