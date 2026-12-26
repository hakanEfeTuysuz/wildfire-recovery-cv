"""Test-tekrar test güvenilirliği: aynı yazın farklı tarihlerinde Het'in tekrarlanabilirliği.
Ek tarihleri indirip data/interim/<olay> altında önbelleğe alır (het_scales.py de kullanır)."""
from itertools import combinations
import numpy as np
import pandas as pd
import xarray as xr
from wildfire.config import BBOX_4326, EVENT, TABLES_DIR, TARGET_YEAR, nbr_cache_path
from wildfire.het import (
    SpatialFolds, condition_matrix, extra_dates, load_dataset,
    main_date, oof_predict, target_nbr,
)
from wildfire.imagery import compute_nbr_and_mask, get_sentinel2_items


def main():
    d = load_dataset()
    dates = extra_dates(d)
    if not dates:
        print(f"{EVENT.name} için ek tarih (extra_dates) tanımlı değil; güvenilirlik testi atlanıyor.")
        return

    main_dt = main_date(d)
    x_c, y_c = d["x_coord"], d["y_coord"]
    X = condition_matrix(d)
    dnbr = d["dnbr_value"].astype("float64")
    post = d["baseline_vigor"].astype("float64") - dnbr

    series = {main_dt: target_nbr(d)}
    xs, ys = xr.DataArray(x_c, dims="p"), xr.DataArray(y_c, dims="p")

    for date in dates:
        cache = nbr_cache_path(date)
        if cache.exists():
            series[date] = np.load(cache).astype("float64")
            print(f"{date}: önbellekten okundu")
            continue
        print(f"--- {date} indiriliyor ---")
        nbr, good = compute_nbr_and_mask(get_sentinel2_items(date, bbox=BBOX_4326), bbox=BBOX_4326)
        sel = nbr.sel(x=xs, y=ys, method="nearest")
        off = np.maximum(np.abs(sel.x.values - x_c), np.abs(sel.y.values - y_c))
        print(f"    koordinat sapması: medyan {np.median(off):.1f} m, en büyük {off.max():.1f} m")
        # Yarım pikselden uzak eşleşmeler mozaik dışı sayılır.
        res = abs(float(nbr.rio.resolution()[0]))
        ok = good.sel(x=xs, y=ys, method="nearest").values.astype(bool) & (off <= res / 2)
        v = np.where(ok & np.isfinite(sel.values), sel.values, np.nan).astype("float32")
        np.save(cache, v)
        series[date] = v.astype("float64")

    valid = np.ones(len(x_c), dtype=bool)
    for v in series.values():
        valid &= np.isfinite(v)
    print(f"Tüm tarihlerde geçerli piksel ({EVENT.title}): {int(valid.sum()):,} / {len(valid):,}")

    folds = SpatialFolds(x_c[valid], y_c[valid])
    Xs, dn, po = X[valid], dnbr[valid], post[valid]
    het, ham, level = {}, {}, {}
    for dt, v in series.items():
        print(f"beklenen NBR modeli: {dt}")
        vs = v[valid]
        r = vs - oof_predict(folds, Xs, vs)
        het[dt] = r / r.std()
        ham[dt] = vs - po
        level[dt] = vs

    ix = np.rint((x_c[valid] - x_c.min()) / 10).astype(np.int64)
    iy = np.rint((y_c.max() - y_c[valid]) / 10).astype(np.int64)
    Wc = int(ix.max()) + 1

    def block_means(v, s):
        cid = (iy // s) * (Wc // s + 1) + (ix // s)
        cnt = np.bincount(cid)
        tot = np.bincount(cid, weights=v)
        ok = cnt >= max(1, int(0.5 * s * s))
        return tot[ok] / cnt[ok]

    pairs = list(combinations(series.keys(), 2))
    rows = []
    for name, store in [("Het", het), ("Ham toparlanma", ham), (f"{TARGET_YEAR} NBR düzeyi", level)]:
        for s in (1, 5, 10, 25):   # 10 m, 50 m, 100 m, 250 m
            rs = [np.corrcoef(block_means(store[a], s), block_means(store[b], s))[0, 1] for a, b in pairs]
            rows.append({"gösterge": name, "ölçek (m)": s * 10, "tarihler arası ortalama r": round(float(np.mean(rs)), 3)})
    tab = pd.DataFrame(rows)
    print("\n=== Test-tekrar test güvenilirliği (aynı yaz, farklı tarihler) ===")
    print(tab.to_string(index=False))
    out_csv = TABLES_DIR / "het_reliability.csv"
    tab.to_csv(out_csv, index=False)
    print(f"\nKaydedildi: {out_csv}")


if __name__ == "__main__":
    main()