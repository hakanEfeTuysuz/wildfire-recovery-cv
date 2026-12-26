"""Sonuçları CBS yazılımlarında (QGIS, ArcGIS) açılabilecek bir GeoPackage'a aktarır."""
import geopandas as gpd
import numpy as np
import rasterio
import shapely
from rasterio.features import shapes, sieve
from wildfire.config import DNBR_TIF, EVENT, GIS_DIR, HET_PIXELS, UTM_CRS
from wildfire.het import load_dataset, prev_nbr, target_nbr
from wildfire.metrics import r80p, rdnbr, rri, yryr
from wildfire.severity import BURNED_CLASSES, SEVERITY_LABELS, classify_severity

MIN_PATCH_HA = 0.25
CELL = 100            # m
MIN_CELL_PIXELS = 10  # bundan az geçerli pikseli olan hücreler atlanır


def main():
    if EVENT.yryr_years <= 0:
        raise ValueError(f"{EVENT.name}: target_year ({EVENT.target_year}) fire_year ({EVENT.fire_year})'dan büyük olmalı.")

    out = GIS_DIR / f"{EVENT.name}_{EVENT.fire_year}.gpkg"
    if out.exists():
        out.unlink()

    # --- 1. Şiddet poligonları ---
    with rasterio.open(DNBR_TIF) as src:
        dnbr = src.read(1)
        transform = src.transform
        pixel_ha = abs(src.res[0] * src.res[1]) / 10000

    classes = classify_severity(dnbr).astype("int16")
    burned = np.where(np.isin(classes, BURNED_CLASSES), classes, 0).astype("int16")
    min_pixels = int(round(MIN_PATCH_HA / pixel_ha))
    burned = sieve(burned, size=min_pixels, connectivity=8, mask=burned > 0)

    geoms, values = [], []
    for geom, value in shapes(burned, mask=burned > 0, transform=transform, connectivity=8):
        geoms.append(shapely.geometry.shape(geom))
        values.append(int(value))
    severity = gpd.GeoDataFrame(
        {"sinif": values, "etiket": [SEVERITY_LABELS[v] for v in values]}, geometry=geoms, crs=UTM_CRS)
    severity["alan_ha"] = (severity.area / 10000).round(3)
    severity.to_file(out, layer="siddet_poligonlari", driver="GPKG")

    print(f"siddet_poligonlari ({EVENT.title}): {len(severity):,} poligon (yanmış alan içinde < {MIN_PATCH_HA:g} ha "
          "sınıf lekeleri komşu sınıfa katıldı)")
    for c in BURNED_CLASSES:
        part = severity[severity["sinif"] == c]
        print(f"  {SEVERITY_LABELS[c]:20s}: {len(part):>7,} poligon  {part['alan_ha'].sum():>10,.0f} ha")
    print(f"  toplam yanmış alan: {severity['alan_ha'].sum():,.0f} ha")

    # --- 2. 100 m toparlanma hücreleri ---
    data = load_dataset()
    with np.load(HET_PIXELS) as hf:
        het_file = {k: hf[k] for k in hf.files}
    x, y = data["x_coord"], data["y_coord"]
    if not (np.array_equal(het_file["x_coord"], x) and np.array_equal(het_file["y_coord"], y)):
        raise SystemExit("het_pixels.npz recovery_dataset.npz ile uyuşmuyor; önce het_method.py'yi çalıştırın.")

    pre = data["baseline_vigor"].astype("float64")
    dn = data["dnbr_value"].astype("float64")
    post = pre - dn
    try:
        y4 = prev_nbr(data)
    except KeyError:
        y4 = np.full_like(pre, np.nan)
    y5 = target_nbr(data)
    fields = {
        "het": het_file["het"].astype("float64"),
        "nbr_target": y5,
        "rdnbr": rdnbr(dn, pre),
        "rri": rri(pre, post, y4, y5),
        "r80p": r80p(pre, y4, y5),
        "yryr": yryr(post, y5, years=EVENT.yryr_years),
    }

    cx = np.floor(x / CELL).astype(np.int64)
    cy = np.floor(y / CELL).astype(np.int64)
    cells, inverse = np.unique(np.column_stack([cx, cy]), axis=0, return_inverse=True)
    inverse = inverse.ravel()
    n_cells = len(cells)
    count = np.bincount(inverse, minlength=n_cells)

    table = {"n_piksel": count}
    for name, v in fields.items():
        ok = np.isfinite(v)
        s = np.bincount(inverse[ok], weights=v[ok], minlength=n_cells)
        n = np.bincount(inverse[ok], minlength=n_cells)
        table[name] = np.where(n > 0, s / np.maximum(n, 1), np.nan).round(4)

    sev = data["severity_class"]
    class_counts = np.stack([np.bincount(inverse[sev == c], minlength=n_cells) for c in BURNED_CLASSES])
    dominant = np.array(BURNED_CLASSES)[class_counts.argmax(axis=0)]
    table["baskin_sinif"] = dominant
    table["baskin_etiket"] = [SEVERITY_LABELS[c] for c in dominant]

    keep = count >= MIN_CELL_PIXELS
    x0, y0 = cells[:, 0] * CELL, cells[:, 1] * CELL
    grid = gpd.GeoDataFrame(
        {k: np.asarray(v)[keep] for k, v in table.items()},
        geometry=shapely.box(x0[keep], y0[keep], x0[keep] + CELL, y0[keep] + CELL), crs=UTM_CRS)
    grid.to_file(out, layer="toparlanma_100m", driver="GPKG")

    print(f"\ntoparlanma_100m: {len(grid):,} hücre (en az {MIN_CELL_PIXELS} geçerli piksel; "
          f"{int((~keep).sum()):,} hücre atlandı)")
    print(f"  Het < −1 (benzerlerine göre geride) hücre oranı: %{100 * np.mean(grid['het'] < -1):.1f}")
    print(f"  Het > +1 (benzerlerinden iyi) hücre oranı:       %{100 * np.mean(grid['het'] > 1):.1f}")
    print(f"\nKaydedildi: {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()