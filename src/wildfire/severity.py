"""USGS dNBR yanık şiddeti sınıfları (Key & Benson, 2006)."""
import numpy as np

SEVERITY_BOUNDS = [-0.25, -0.1, 0.1, 0.27, 0.44, 0.66]
SEVERITY_LABELS = [
    "Yüksek yeniden büyüme", "Düşük yeniden büyüme", "Yanmamış",
    "Düşük şiddet", "Orta-düşük şiddet", "Orta-yüksek şiddet", "Yüksek şiddet",
]
SEVERITY_COLORS = ["#0b6623", "#66bb6a", "#fff9c4", "#ffd54f", "#ff8a65", "#e53935", "#7b0000"]
BURNED_CLASSES = [3, 4, 5, 6]  # sadece gerçekten yanmış sınıflar
BURNED_LABELS = [SEVERITY_LABELS[i] for i in BURNED_CLASSES]
# Kontrol: yanmamış (dNBR -0.1..0.1) orman/maki pikselleri. Aynı tarihlerdeki NBR'leri,
# yangından bağımsız yıllar arası farkları (kuraklık, fenoloji, tarih, atmosfer) gösterir.
CONTROL_CLASS = 2
CONTROL_LABEL = SEVERITY_LABELS[CONTROL_CLASS]


def classify_severity(dnbr_values):
    """dNBR dizisini USGS sınıflarına ayırır; NaN pikseller -1 olur (int8: tam bölge
    rasterinde int64'e göre ~8 kat daha az bellek)."""
    dnbr_values = np.asarray(dnbr_values)
    cls = np.digitize(dnbr_values, SEVERITY_BOUNDS).astype(np.int8)
    return np.where(np.isnan(dnbr_values), np.int8(-1), cls)


# Bir tarihin bir şiddet sınıfının ortalamasına katılması için, sınıf piksellerinin
# en az bu oranının o tarihte geçerli (bulutsuz, kapsama içinde) olması gerekir.
# Aksi halde ortalama, sınıfın küçük ve temsili olmayan bir parçasından hesaplanır;
# tarihler arasında ölçülen alan değiştikçe seri yapay olarak sıçrar.
MIN_CLASS_COVERAGE = 0.5


def class_means(values, valid_2d, severity_class, min_coverage=MIN_CLASS_COVERAGE, label="",
                classes=BURNED_CLASSES):
    """``classes`` içindeki (varsayılan: yanmış) her şiddet sınıfı için geçerli piksellerin ortalamasını döndürür.

    Dönüş: [{"sinif": idx, "ortalama": float, "n_piksel": int, "kapsama": float}, ...]
    Kapsaması ``min_coverage`` altında kalan sınıflar atlanır (ekrana yazılır).
    """
    values = np.asarray(values)
    rows = []
    for idx in classes:
        in_class = severity_class == idx
        n_class = int(in_class.sum())
        if n_class == 0:
            continue
        ok = in_class & valid_2d & np.isfinite(values)
        n_ok = int(ok.sum())
        coverage = n_ok / n_class
        if coverage < min_coverage:
            print(f"    [atlandı] {label} {SEVERITY_LABELS[idx]}: kapsama %{100 * coverage:.0f} "
                  f"(< %{100 * min_coverage:.0f})")
            continue
        rows.append({"sinif": idx, "ortalama": float(values[ok].mean()), "n_piksel": n_ok, "kapsama": coverage})
    return rows
