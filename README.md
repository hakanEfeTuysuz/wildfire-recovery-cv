# 🔥🌲 Uydu Görüntüleriyle Orman Yangını Sonrası Toparlanma Takibi
### Satellite-Based Post-Wildfire Vegetation Recovery Tracking — Manavgat 2021

Sentinel-2 uydu görüntülerinden yangının etkilediği alanı ve yanık şiddetini belirleyen, 2021-2026 arasındaki bitki örtüsü toparlanmasını izleyen ve beklenenden farklı toparlanan alanları **Het (Koşullu Toparlanma Sapması)** göstergesiyle haritalayan, tamamen Python ile yazılmış bir uzaktan algılama çalışması.

> **Not (Aralık 2026):** `outputs/` altındaki tüm sonuçlar, radyometrik ofset ve diğer düzeltmelerden sonra (`PIPELINE_VERSION = 3`) bütün 2022–2026 görüntüleri yeniden indirilip işlenerek **yeniden üretilmiştir**. Düzeltme öncesi sürümle farklar [Bulgular](#bulgular) bölümünde belirtilmiştir.

---

## İçindekiler

- [Amaç](#amaç)
- [Veri Kaynakları](#veri-kaynakları)
- [Temel İndeksler: NBR, dNBR ve Het](#temel-i̇ndeksler-nbr-dnbr-ve-het)
- [Yöntem](#yöntem)
- [Proje Yapısı](#proje-yapısı)
- [Kurulum](#kurulum)
- [Kullanım](#kullanım)
- [Testler](#testler)
- [Şemalar](#şemalar)
- [Çıktılar](#çıktılar)
- [Bulgular](#bulgular)
- [Önemli Düzeltme: Sentinel-2 Radyometrik Ofset](#️-önemli-düzeltme-sentinel-2-radyometrik-ofset)
- [Sınırlılıklar](#sınırlılıklar)
- [Planlanan Geliştirmeler](#planlanan-geliştirmeler)
- [Veri Atfı ve Lisans](#veri-atfı-ve-lisans)

---

## Amaç

Bu çalışma, 2021 yılında gerçekleşen **Manavgat/Gündoğmuş orman yangınını** vaka çalışması olarak ele alır ve şu sorulara yanıt arar:

1. Yangının etkilediği alan ve şiddet dağılımı nedir; bu sonuç resmi verilerle ne ölçüde örtüşmektedir?
2. Toparlanma düzeyini belirleyen temel faktör yangının şiddeti midir, yoksa yangın öncesi bitki yoğunluğu ve arazinin kendi özellikleri midir?
3. Bu koşullar ayıklandıktan sonra kalan toparlanma sapması (**Het**) anlamlı, tekrarlanabilir ve mekansal olarak yapılı bir örüntü taşımakta mıdır?
4. Etkilenen alanların yangın öncesi duruma dönmesi ne kadar sürmektedir?

## Veri Kaynakları

Hazır/etiketlenmiş bir veri seti kullanılmaz. Ham çok bantlı görüntüler, belirlenen tarih ve koordinatlar için **Microsoft Planetary Computer STAC API** üzerinden doğrudan çekilir; bulut/su maskeleme, arazi örtüsü filtrelemesi, mozaikleme ve indeks hesaplamaları bu depodaki kodla yapılır.

| Kaynak | Kullanım amacı | Çözünürlük |
|---|---|---|
| Sentinel-2 L2A (B08, B12, SCL) | NBR hesabı, bulut/su/gölge maskesi | 10 m / 20 m |
| ESA WorldCover 2020 | Orman (10) ve çalılık/maki (20) maskesi | 10 m |
| Copernicus DEM GLO-30 | Yükseklik, eğim, yamaç yönü, gölgeleme | 30 m |

Çalışma alanı: `BBOX = [30.95, 36.65, 31.75, 37.20]` (boylam/enlem, WGS84), UTM 36N (EPSG:32636) ızgarasında işlenir.

*Veri erişimi için önce Google Earth Engine değerlendirilmiş, ücretsiz kullanım için dahi ön ödeme talep edilmesi nedeniyle Microsoft Planetary Computer tercih edilmiştir.*

## Temel İndeksler: NBR, dNBR ve Het

**NBR (Normalized Burn Ratio)** — yakın kızılötesi (NIR, B08) ve kısa dalga kızılötesi (SWIR2, B12) bantlarından hesaplanır. Sağlıklı bitki örtüsünde yüksek, yanmış alanda düşüktür:

```
NBR = (NIR − SWIR2) / (NIR + SWIR2)
```

**dNBR (differenced NBR)** — yangın öncesi ve sonrası NBR farkı; yanık şiddetinin ölçüsüdür (Key & Benson, 2006). Sınıflandırmada USGS eşikleri kullanılır:

| dNBR aralığı | Sınıf |
|---|---|
| < −0,25 | Yüksek yeniden büyüme |
| −0,25 – −0,10 | Düşük yeniden büyüme |
| −0,10 – 0,10 | Yanmamış |
| 0,10 – 0,27 | Düşük şiddet |
| 0,27 – 0,44 | Orta-düşük şiddet |
| 0,44 – 0,66 | Orta-yüksek şiddet |
| > 0,66 | Yüksek şiddet |

```
dNBR = NBR(yangın öncesi) − NBR(yangın sonrası)
```

**Het (Koşullu Toparlanma Sapması)** — bir pikselin gözlenen NBR düzeyinin, benzer koşullardaki (yangın öncesi NBR, yükseklik, eğim, kuzey-güney eğimi, dNBR) alanlardan **beklenen** NBR değerinden standartlaştırılmış sapması:

```
Het = (NBR_gözlenen − NBR_beklenen) / σ
```

- **Het > 0**: benzer koşullara göre beklenenden iyi toparlanıyor
- **Het < 0**: beklenenin gerisinde kalıyor

Beklenen değer, komşu pikseller arasındaki benzerlikten kaynaklanan bilgi sızıntısını önlemek için **tamponlu mekansal blok çapraz doğrulaması** (out-of-fold tahmin; test bloğu ve 8 komşusu eğitimden çıkarılır) ile kestirilir. σ için üç varyant incelenir: genel standart sapma (Het-z), koşullu ölçek modeli (Het-σ) ve koşullu kantillerden persentil (Het-P).

## Yöntem

1. **dNBR ve şiddet:** 20.07.2021 (öncesi) ve 14.08.2021 (sonrası) görüntülerinden dNBR hesaplanır, USGS eşikleriyle sınıflandırılır.
2. **Maskeleme:** SCL sınıflarıyla bulut, gölge, su, kar ve nodata; WorldCover ile orman/maki dışı alanlar (tarım, yerleşim vb.) dışlanır.
3. **Doğrulama:** Yanık orman alanı resmi istatistikle (Tarım ve Orman Bakanlığı) karşılaştırılır.
4. **Zaman serisi:** Her yıl için en az bulutlu Ağustos görüntüsü (yıllık seri) ve 15 Temmuz – 15 Eylül penceresindeki tüm bulutsuz görüntüler (yoğun seri) şiddet sınıfı bazında özetlenir.
5. **Toparlanma sürücüleri:** Yangın öncesi NBR, dNBR ve arazi özelliklerinin toparlanmayla ilişkisi sınıf içi korelasyonlarla incelenir.
6. **Tahmin modeli:** Doğrusal regresyon ve Random Forest; naif rastgele piksel ayrımı ile tamponlu mekansal blok ayrımı karşılaştırılır.
7. **Het göstergesi:** Gradient boosting ile mekansal OOF beklenen değer; bilinen toparlanma göstergeleriyle (ham NBR artışı, göreli toparlanma oranı, ham düzey) koşullara bağımlılık açısından karşılaştırma.
8. **Het tanılamaları:** Kantil kalibrasyonu, varyogram, yama analizi, blok boyutu duyarlılığı, konformal kalibrasyon (CQR), beceri eğrisi, aynı yazın farklı tarihleri arasında test-tekrar test güvenilirliği, ölçek ayrıştırması ve aydınlanma (güneş geometrisi) kontrolü.
9. **Kontrol grubu:** Aynı tarihlerde yanmamış (dNBR −0,1…0,1) orman/maki piksellerinin NBR'si ölçülür; kontrolün yangın öncesine göre değişimi yangından bağımsız yıllar arası farkları (kuraklık, fenoloji, görüntü tarihi) gösterir ve yıllık seriden çıkarılarak `kontrole_gore_nbr` elde edilir.
10. **Toparlanma süresi:** Yoğun seriye doygunluk modeli `NBR(t) = A − (A − N₀)·e^(−t/τ)` uydurulur. Model üç açıdan sınanır (τ veya A sınırına dayandı mı; model "doydu" derken ilk yıldan sonraki gözlenen artış sürüyor mu); geçemezse modelin süresi raporlanmaz. Her durumda ilk yıldan sonraki (t ≥ 1,5 yıl) doğrusal artış hızı ve bu hızla yangın öncesine dönüş süresi verilir.
11. **Literatür göstergeleri ve T80:** RdNBR (Miller ve Thode 2007), RRI, R80P ve YrYr (Kennedy vd. 2012; Frazier vd. 2018) hem sınıf ortalamalarından (ham ve kontrol düzeltmeli) hem piksel bazında hesaplanır. Yangın yılı y = 2021, y+4 = 2025, y+5 = 2026'dır. T80, NBR'nin yangın öncesi düzeyin %80'ine ilk ulaştığı süredir; gözlemde ulaşılmadıysa ilk yıldan sonraki doğrusal hızla kestirilir. Tanımlar `src/wildfire/metrics.py` içindedir.
12. **CBS çıktısı:** Şiddet poligonları (yanmış alan içindeki 0,25 ha'dan küçük sınıf lekeleri komşu sınıfa katılmış) ve 100 m hücrelerde Het ile toparlanma göstergeleri bir GeoPackage dosyasına yazılır.
13. **Alternatif yangın öncesi referans:** 2018–2020 yazlarının (15 Temmuz – 15 Eylül) her birinden iki karonun da bulunduğu en az bulutlu 4 tarih, toplam 12 görüntü seçilir. Piksel bazında medyan NBR hesaplanır (en az 3 geçerli gözlem şartıyla). Bu medyan, RRI, R80P ve T80'de tek görüntüye (20.07.2021) alternatif referans olarak kullanılır. dNBR ve şiddet sınıfları değişmez, çünkü dNBR yangına yakın tek bir öncesi/sonrası görüntü çiftiyle tanımlıdır.

## Proje Yapısı

```
wildfire-recovery-cv/
├── src/wildfire/                    # Ortak kod (kurulabilir paket)
│   ├── config.py                    # Dosya yolları, çalışma alanı (BBOX), referans tarihler, PIPELINE_VERSION
│   ├── severity.py                  # USGS dNBR şiddet eşikleri, etiketleri, renkleri
│   ├── imagery.py                   # STAC erişimi, ofset düzeltmesi, maskeleme, mozaikleme, DEM, load_fire_reference()
│   ├── het.py                       # Het için mekansal katlar, OOF tahmin, persentil ve tanılama yardımcıları
│   ├── recovery.py                  # Doygunluk eğrisi, toparlanma süresi ve model yeterlilik kontrolleri
│   └── metrics.py                   # RdNBR, RRI, R80P, YrYr ve T80 yardımcıları
├── scripts/                         # Çalıştırılan betikler (aşama sırasıyla)
│   ├── run_pipeline.py              # Bütün adımları sırayla çalıştırır, süre/CPU/bellek ölçer
│   ├── benchmark_dense_date.py      # Yoğun serinin tarih başına maliyetini ölçer
│   ├── list_scenes.py               # (keşif) bölgedeki uygun görüntüleri listeler
│   ├── 1_severity/
│   │   ├── compute_dnbr.py          # dNBR hesabı → GeoTIFF + önizleme
│   │   └── classify_severity.py     # USGS şiddet sınıfları ve alan istatistiği
│   ├── 2_timeseries/
│   │   ├── build_timeseries.py      # Yıllık (Ağustos) NBR zaman serisi
│   │   ├── build_dense_timeseries.py# Yoğun (tüm bulutsuz yaz görüntüleri) seri, kaldığı yerden devam eder
│   │   ├── build_prefire_baseline.py# 2018–2020 yaz medyanı: alternatif yangın öncesi referans
│   │   └── estimate_recovery_time.py# Doygunluk eğrisi ile toparlanma süresi
│   ├── 3_drivers/
│   │   ├── analyze_recovery_drivers.py # Toparlanma sürücüleri + model veri setinin (npz) üretimi
│   │   ├── model_recovery.py        # LR / RF, naif vs. mekansal blok doğrulama
│   │   └── recovery_metrics.py      # RdNBR / RRI / R80P / YrYr ve T80
│   ├── 4_het/
│   │   ├── het_method.py            # Het göstergesi, karşılaştırma tablosu ve harita
│   │   ├── het_diagnostics.py       # Het-z / Het-σ / Het-P, kalibrasyon, varyogram, yamalar
│   │   ├── het_calibration.py       # Blok boyutu duyarlılığı ve konformal kalibrasyon
│   │   ├── het_skill.py             # Model türü × blok boyutu beceri eğrisi, iç içe σ
│   │   ├── het_reliability.py       # Aynı yazın farklı tarihleri arasında güvenilirlik
│   │   ├── het_scales.py            # Het'in ölçek bileşenleri ve tekrarlanabilirliği
│   │   └── het_illumination.py      # Güneş geometrisi / gölgeleme etkisinin kontrolü
│   └── 5_export/
│       └── export_geopackage.py     # Şiddet poligonları ve 100 m Het/gösterge hücreleri → GeoPackage
├── tests/                           # pytest birim testleri (ağ gerektirmez)
├── docs/diagrams/                   # Mimari, veri akış ve UML şemaları (.dot kaynak, .png/.svg)
├── data/interim/                    # Büyük ara veriler: dNBR ve medyan referans GeoTIFF'leri, npz'ler, NBR önbellekleri (git'e eklenmez)
├── outputs/
│   ├── figures/                     # Haritalar ve grafikler (.png)
│   ├── tables/                      # Sonuç tabloları (.csv)
│   ├── logs/                        # Uzun süren analizlerin konsol çıktıları (.txt)
│   └── gis/                         # GeoPackage (QGIS/ArcGIS ile açılır)
├── pyproject.toml                   # Paket tanımı ve bağımlılıklar
├── requirements.txt                 # pip install -r ile paketi bağımlılıklarıyla kurar
├── requirements-dev.txt             # + geliştirme araçları (pytest)
└── README.md
```

## Kurulum

Python 3.10+ önerilir.

```bash
git clone https://github.com/hakanEfeTuysuz/wildfire-recovery-cv.git
cd wildfire-recovery-cv
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt   # bağımlılıkları ve src/wildfire paketini (editable) kurar
```

Planetary Computer verileri için API anahtarı gerekmez (imzalı URL'ler `planetary-computer` paketi tarafından otomatik alınır). İnternet bağlantısı gereklidir.

## Kullanım

Paket kurulduktan sonra betikler **herhangi bir dizinden** çalıştırılabilir; tüm okuma/yazma yolları `src/wildfire/config.py` içinde depo köküne göre tanımlıdır. Önerilen sıra ve bağımlılıklar:

```bash
# 1) Yanık alanı ve şiddet
python scripts/1_severity/compute_dnbr.py               # → data/interim/dnbr_manavgat_2021.tif
python scripts/1_severity/classify_severity.py          # dnbr .tif dosyasını kullanır

# 2) Zaman serileri ve toparlanma süresi
python scripts/2_timeseries/build_timeseries.py
python scripts/2_timeseries/build_dense_timeseries.py   # uzun sürer; kesilirse kaldığı yerden devam eder
python scripts/2_timeseries/build_prefire_baseline.py   # 12 görüntü (~22 dk); kesilirse kaldığı yerden devam eder
python scripts/2_timeseries/estimate_recovery_time.py   # yoğun seriyi kullanır

# 3) Toparlanma sürücüleri ve tahmin modeli
python scripts/3_drivers/analyze_recovery_drivers.py    # → data/interim/recovery_dataset.npz
python scripts/3_drivers/model_recovery.py
python scripts/3_drivers/recovery_metrics.py            # yıllık/yoğun seri ve npz'yi kullanır

# 4) Het göstergesi ve tanılamaları (hepsi recovery_dataset.npz kullanır)
python scripts/4_het/het_method.py
python scripts/4_het/het_diagnostics.py
python scripts/4_het/het_calibration.py
python scripts/4_het/het_skill.py
python scripts/4_het/het_reliability.py                 # ek tarihleri indirir ve data/interim'e önbelleğe alır
python scripts/4_het/het_scales.py                      # het_reliability.py önbelleğine ihtiyaç duyar
python scripts/4_het/het_illumination.py

# 5) CBS çıktısı (het_method.py'nin piksel çıktısını kullanır)
python scripts/5_export/export_geopackage.py            # → outputs/gis/manavgat_2021.gpkg
```

Tüm adımları tek komutla, sırayla ve ölçümlü çalıştırmak için:

```bash
python scripts/run_pipeline.py                            # tüm adımlar
python scripts/run_pipeline.py --from het_method          # bir adımdan başlayarak
python scripts/run_pipeline.py --skip build_dense_timeseries
```

Her adımın konsol çıktısı `outputs/logs/<adım>.txt` dosyasına; süre, CPU süresi ve en yüksek bellek kullanımı `outputs/tables/performance.csv` dosyasına yazılır. Bir adım hata verirse çalıştırma durur.

## Testler

```bash
pip install -r requirements-dev.txt
pytest
```

Birim testleri ağ erişimi gerektirmez; uzak okuma fonksiyonları sahte verilerle değiştirilir ve paket birkaç saniyede biter. Testler şunları sınar:
- **severity:** USGS eşikleri ve sınır değerler, NaN pikseller, kapsama eşiği, kontrol sınıfı seçimi.
- **imagery:** işleme sürümüne ve tarihe göre ofset kararı, ofsetin uygulanıp sıfırda kırpılması, sınıflandırma bandına ofset uygulanmaması, 403 benzeri hatalarda artan beklemeyle yeniden deneme, NBR formülü, SCL nodata maskesi, kapsama dışı piksellerin hizalamadan sonra geçersiz kalması.
- **het:** her pikselin tek bir kata düşmesi, test bloğu ve 3×3 komşularının eğitimden çıkarılması, küçük blok hatası, OOF tahmin, beceri skoru referansı, kantilden persentil, yayılım oranı, NaN'a dayanıklı düzleştirme, sürüm uyarısı.
- **recovery:** analitik dönüş süresi, bilinen parametrelerin geri kazanılması, doğrusal artışın model süresi olarak raporlanmaması, gerçek platonun tanınması, sınıra dayanan tavanın işaretlenmesi.
- **metrics:** RdNBR'nin literatür ölçeği ve küçük paydanın sınırlanması, RRI/R80P'nin y+4 ve y+5'in büyüğünü kullanması ve eksik yılı tolere etmesi, kayıp yoksa tanımsız olması, YrYr, T80 için eşik geçiş zamanının ara değerlenmesi, anlamsız veya azalan trendde süre verilmemesi.

Testlerin eski hataları yakaladığı, hatalar koda geçici olarak geri konularak doğrulanmıştır (SCL nodata, maske dolgusu, ofset, tampon bölge, kapsama eşiği).

## Şemalar

`docs/diagrams/` klasöründe Graphviz kaynakları (`.dot`) ve çıktıları (`.png`, `.svg`) bulunur; `docs/diagrams/render.sh` ile yeniden üretilir (Graphviz gerekir).

| Şema | Dosya |
|---|---|
| Sistem mimarisi (blok şeması) | `architecture` |
| Veri akış şeması, düzey 0 (bağlam) | `dfd_level0` |
| Veri akış şeması, düzey 1 | `dfd_level1` |
| UML sınıf ve paket şeması | `uml_classes` |
| UML aktivite şeması (yoğun seri, devam ve yeniden deneme) | `uml_activity_dense` |

**Ölçülen süre ve bellek** (`outputs/tables/performance.csv`; 16 çekirdekli CPU, 15 GB RAM, ev internet bağlantısı, Aralık 2026):

| Adım | Süre | CPU süresi | Tepe bellek | Ağ |
|---|---|---|---|---|
| compute_dnbr | 1,8 dk | 0,6 dk | 5,6 GB | evet |
| classify_severity | 8 s | 10 s | 3,2 GB | evet* |
| build_timeseries | 22,7 dk*** | 1,7 dk | 3,2 GB | evet |
| build_dense_timeseries (73 tarih) | ~2–3 sa (tarih başına 1,6–2,6 dk) | — | 2,5 GB | evet |
| build_prefire_baseline (12 tarih) | 22 dk | 1,9 dk | 2,9 GB | evet |
| estimate_recovery_time | 1 s | 4 s | 0,2 GB | hayır |
| analyze_recovery_drivers (2026 + 2025) | 3,9 dk | 0,8 dk | 3,4 GB | evet |
| model_recovery | 5,4 dk | 82 dk | 2,4 GB | hayır |
| recovery_metrics | 2 s | 4 s | 0,7 GB | hayır |
| het_method | 0,8 dk | 9 dk | 1,1 GB | hayır |
| het_diagnostics | 3,0 dk | 29 dk | 2,5 GB | hayır |
| het_calibration | 3,9 dk | 40 dk | 0,9 GB | hayır |
| het_skill | 3,8 dk | 41 dk | 1,0 GB | hayır |
| het_reliability | 1,0 dk** | 9 dk | 1,6 GB | evet |
| het_scales | 1,1 dk | 9 dk | 2,1 GB | hayır |
| het_illumination | 1,3 dk | 7,5 dk | 2,7 GB | evet |
| export_geopackage | 8 s | 11 s | 1,5 GB | hayır |

\* yalnızca yerel GeoTIFF'i okur; \** ek tarihler önbellekten okundu (ilk çalıştırmada indirme süresi eklenir); \*\*\* ölçüm sırasında bağlantı kesintileri yaşandı, normal koşulda daha kısadır.

- **Darboğaz ağ.** İndirme yapan adımlarda CPU süresi duvar saatinin %7–32'si kadardır; süre büyük ölçüde görüntü okumayı bekleyerek geçer. Yoğun seride bir tarihin işlenmesinin %98'i bant okumadır (`outputs/tables/performance_dense_date.csv`: okuma 96–151 s, hizalama 1,5 s, sınıf ortalamaları 1 s).
- **Hesaplama adımları çok çekirdekli çalışır.** Model ve Het adımlarında CPU süresi duvar saatinin 5–14 katıdır (Random Forest ve gradient boosting paralel).
- **En yüksek bellek** 5,6 GB'tır (compute_dnbr); diğer adımlar en fazla 3,2 GB kullanır; 8 GB RAM'li bir bilgisayar yeterli olmalıdır.
- Yoğun seri dışında bütün pipeline yaklaşık 50 dakikada biter.
- **Tekrarlanabilirlik:** Pipeline (yoğun seri hariç) Aralık 2026'da baştan yeniden çalıştırıldığında bütün tablo ve şekiller bir önceki çalıştırmayla bayt bayt aynı çıkmıştır. Veri setine 2025 NBR'si eklendikten sonra yeniden çalıştırılan model ve Het çıktıları da değişmemiştir.

`build_dense_timeseries.py` kaldığı yerden devam eder; geçici ağ hatası alan tarihler yeniden çalıştırıldığında tamamlanır. Okuma hatalarında artan beklemeyle (5, 15, 45, 135, 300 s) 6 kez yeniden denenir.

## Çıktılar

| Dosya | Üreten betik | İçerik |
|---|---|---|
| `figures/dnbr_preview.png` | compute_dnbr | dNBR haritası (orman+maki) |
| `figures/severity_classified.png` | classify_severity | Şiddet sınıfları haritası |
| `tables/recovery_timeseries.csv`, `figures/recovery_timeseries.png` | build_timeseries | Sınıf bazında yıllık ortalama NBR, yanmamış kontrol grubu ve kontrole göre düzeltilmiş NBR |
| `tables/recovery_timeseries_dense.csv` | build_dense_timeseries | Sınıf bazında tarih-tarih ortalama NBR |
| `tables/prefire_baseline.csv` | build_prefire_baseline | Sınıf bazında 2018–2020 medyanı ile tek görüntü (20.07.2021) karşılaştırması |
| `tables/recovery_time.csv`, `figures/recovery_curves.png` | estimate_recovery_time | Doygunluk modeli, model yeterlilik kontrolleri, geç dönem doğrusal trendi |
| `figures/recovery_vs_baseline_vigor.png` | analyze_recovery_drivers | Yangın öncesi NBR – toparlanma ilişkisi |
| `tables/recovery_metrics.csv`, `tables/recovery_metrics_pixels.csv` | recovery_metrics | RRI, R80P, YrYr (sınıf ortalaması: ham ve kontrol düzeltmeli), T80; piksel bazında RdNBR/RRI/R80P/YrYr dağılımı |
| `tables/het_comparison.csv`, `figures/het_map.png` | het_method | Göstergelerin koşullara bağımlılığı, Het haritası |
| `tables/het_diagnostics.csv`, `figures/het_variogram.png` | het_diagnostics | Yayılım eşitliği, mekansal yapı |
| `tables/het_skill_curve.csv`, `logs/het_skill.txt` | het_skill | Beceri eğrisi (txt: konsol çıktısı) |
| `tables/het_reliability.csv` | het_reliability | Tarihler arası güvenilirlik |
| `tables/het_scales.csv`, `logs/het_scales.txt` | het_scales | Ölçek bileşenleri |
| `tables/het_illumination_*.csv`, `logs/het_illumination.txt` | het_illumination | Aydınlanma değişkenlerinin katkısı |
| `gis/manavgat_2021.gpkg` | export_geopackage | `siddet_poligonlari` ve `toparlanma_100m` katmanları (EPSG:32636) |

Tüm yollar `outputs/` altındadır. `data/interim/` içindeki dNBR GeoTIFF, `recovery_dataset.npz` ve `nbr_cache_*.npy` dosyaları büyük oldukları için depoya eklenmez (`.gitignore`).

## Bulgular

Sayılar Aralık 2026 tarihli yeniden çalıştırmaya aittir. Yoğun seride 78 aday tarihten 73'ü kullanılmış; 5 tarih (2022-08-04, 2022-08-09, 2024-08-23, 2024-09-07, 2025-08-03) sınıf kapsaması %50'nin altında kaldığı için çıkarılmıştır.

**Yanık alanı.** Tahmini yanık orman alanı ≈ **40.656 ha** olup resmi olarak bildirilen rakamın (56.663 ha) yaklaşık **%72**'sine karşılık gelir. Fark büyük ölçüde maskelemeden kaynaklanır: yalnızca orman/maki pikselleri sayılır, bulutlu/gölgeli pikseller ve tarım alanları dışlanır. Bu sonuç yalnızca 2021 görüntülerine dayandığı için düzeltmeden etkilenmemiştir.

**Toparlanma seyri.** Yıllık Ağustos görüntülerinde sınıf ortalaması NBR:

| | Yanmamış (kontrol) | Düşük | Orta-düşük | Orta-yüksek | Yüksek |
|---|---|---|---|---|---|
| Yangın öncesi (07/2021) | 0,292 | 0,288 | 0,316 | 0,337 | 0,440 |
| Yangın sonrası (08/2021) | 0,313 | 0,099 | −0,035 | −0,207 | −0,424 |
| 2022 | 0,320 | 0,067 | 0,004 | −0,016 | −0,032 |
| 2023 | 0,322 | 0,094 | 0,077 | 0,099 | 0,137 |
| 2024 | 0,317 | 0,090 | 0,082 | 0,108 | 0,154 |
| 2025 | 0,334 | 0,124 | 0,125 | 0,151 | 0,202 |
| 2026 | 0,356 | 0,178 | 0,183 | 0,213 | 0,265 |

- Yanık sınıflarının hiçbiri beş yılda yangın öncesi düzeye dönmemiştir. 2026'da ham NBR yangın öncesinin %58–63'ündedir.
- Yanmamış kontrol de bu sürede 0,292'den 0,356'ya yükselmiştir; artışın çoğu 2025–2026'dadır. Bu yükseliş yangından bağımsızdır (yıllar arası iklim/fenoloji ya da görüntü tarihi farkı). Kontrolün değişimi çıkarıldığında 2026 düzeyi yangın öncesinin yalnızca **%38–46**'sına iner. Yani son iki yılda ham seride görülen hızlanmanın önemli bir kısmı toparlanma değil, bölge genelindeki koşullardır.
- Ofset düzeltmesinden önceki sürüm 2023–2026 NBR değerlerini %30–45 düşük gösteriyordu (ör. yüksek şiddet 2026: 0,181 → 0,265).

**Toparlanma süresi.** Doygunluk modeli hiçbir sınıfta güvenilir bir süre vermemektedir (`tables/recovery_time.csv`):
- Düşük ve orta-düşük şiddette modelin tavanı (A) üst sınırına dayanmıştır; yani gözlem aralığında doygunluk yoktur. Modelin önceki sürümünün bu sınıflar için verdiği "~9–11 yıl" bu yüzden anlamsızdır.
- Orta-yüksek ve yüksek şiddette model tavanı yangın öncesinin altında çıkar (0,24 ve 0,26). Ancak ilk yıldan sonra NBR anlamlı biçimde artmayı sürdürmektedir (+0,041 ve +0,045 NBR/yıl, p < 10⁻²⁶). Bu tavan, ilk yıldaki hızlı yeşerme sıçramasına uyan modelin biçiminden gelir, veriden değil. Daha önce raporlanan **"yangın öncesinin altında plato" bulgusu desteklenmemektedir**; büyük ölçüde ofset hatasının ürünüydü.
- İlk yıldan sonraki doğrusal hızla, ham seride bütün sınıflar yangın öncesine yangından ~8–9 yıl sonra ulaşır. Bu bir alt sınırdır: kontrol grubunun yükselişi hesaba katılınca ve artış yavaşlarsa süre daha uzundur. Beş yıllık veri gerçek doygunluk düzeyini belirlemeye yetmemektedir.

**Literatür göstergeleri ve T80** (`tables/recovery_metrics.csv`, `tables/recovery_metrics_pixels.csv`). Sınıf ortalamaları üzerinden, y+4 = 2025 ve y+5 = 2026:

| Şiddet | RRI ham / kontrol | R80P ham / kontrol | YrYr ham (NBR/yıl) | T80 (doğrusal kestirim) | %80'e dönen piksel |
|---|---|---|---|---|---|
| Düşük | 0,42 / 0,17 | 0,77 / 0,49 | +0,016 | ~6,7 yıl | %36 |
| Orta-düşük | 0,62 / 0,47 | 0,72 / 0,47 | +0,044 | ~6,8 yıl | %29 |
| Orta-yüksek | 0,77 / 0,67 | 0,79 / 0,55 | +0,084 | ~6,4 yıl | %33 |
| Yüksek | 0,80 / 0,73 | 0,75 / 0,57 | +0,138 | ~7,0 yıl | %23 |

Yangın öncesi referans olarak 2018–2020 yaz medyanı kullanıldığında (`tables/prefire_baseline.csv`):

| Şiddet | Öncesi NBR: tek görüntü → medyan | RRI ham / kontrol | R80P ham / kontrol | T80 (doğrusal kestirim) | %80'e dönen piksel |
|---|---|---|---|---|---|
| Düşük | 0,288 → 0,309 | 0,37 / 0,17 | 0,72 / 0,52 | ~7,3 yıl | %33 |
| Orta-düşük | 0,316 → 0,347 | 0,57 / 0,45 | 0,66 / 0,48 | ~7,4 yıl | %26 |
| Orta-yüksek | 0,337 → 0,372 | 0,73 / 0,64 | 0,71 / 0,55 | ~7,1 yıl | %27 |
| Yüksek | 0,440 → 0,479 | 0,76 / 0,71 | 0,69 / 0,57 | ~7,7 yıl | %18 |

- Hiçbir sınıf beş yılda yangın öncesi düzeyin %80'ine ulaşmamıştır (R80P < 1). T80 gözlenemediği için ilk yıldan sonraki doğrusal hızla kestirilmiştir; ham seriye dayandığından bir alt sınırdır.
- RRI ve YrYr şiddet arttıkça yükselir: yüksek şiddette kaybedilen NBR daha büyük olduğu için kaybın daha büyük kesri geri gelmiş görünür. Bu iki gösterge yanık şiddetine güçlü biçimde bağlıdır; Het'in giderdiği bağımlılık tam da budur.
- Yanmamış kontrol grubunun yükselişi çıkarıldığında R80P 0,47–0,57'ye, düşük şiddette RRI 0,42'den 0,17'ye düşer.
- Piksel bazında RdNBR medyanları (×1000 ölçeğinde) şiddet sınıflarıyla tutarlıdır: 369, 633, 950, 1340.
- **Referans seçimi sonucu değiştiriyor.** 20.07.2021 görüntüsü bütün sınıflarda 2018–2020 medyanından 0,015–0,039 NBR düşüktür (yanmamış ormanda +0,015; 2021 yazının kuraklığı ve görüntü tarihiyle tutarlı). Medyan referansla ham R80P 0,66–0,72'ye iner, T80 ~7,1–7,7 yıla çıkar. Yani tek görüntü referansı toparlanmayı olduğundan biraz iyi gösterir. Kontrol düzeltmeli R80P ise iki referansta yakındır (0,47–0,57 ve 0,48–0,57), çünkü kontrol grubu da aynı referansla düzeltilir. Piksel bazında iki referans arasındaki korelasyon r = 0,895'tir.

**CBS çıktısı** (`gis/manavgat_2021.gpkg`, depoda değil, `export_geopackage.py` ile ~8 sn'de üretilir). `siddet_poligonlari` katmanında 45.324 poligon vardır; yanmış alan içindeki 0,25 ha'dan küçük sınıf lekeleri komşu sınıfa katılmış, toplam 40.656 ha korunmuştur. `toparlanma_100m` katmanında 55.445 hücre vardır; hücrelerin %10,0'unda ortalama Het < −1 (benzerlerine göre geride), %11,4'ünde Het > +1'dir.

**Toparlanma sürücüleri.** Şiddet sınıfı içinde 2026 NBR düzeyi en çok yangın öncesi bitki yoğunluğuyla ilişkilidir (r = 0,48–0,58). Yangın öncesi NBR'si yüksek alanlar mutlak düzeyde daha yükseğe çıkar. Ama yangından sonraki NBR artışları, düşük, orta-düşük ve orta-yüksek şiddette daha küçüktür (yangın öncesi NBR ile artış arasında r = −0,47…−0,57); yüksek şiddette ilişki zayıf ve pozitiftir (r = +0,21).

**Tahmin modeli.** 2026 NBR'si yangın öncesi NBR, dNBR ve arazi değişkenleriyle tahmin edilmiştir. Rastgele piksel ayrımında R² = 0,34 (doğrusal) ve 0,41 (Random Forest) elde edilir; mekansal otokorelasyon tamponlu blok doğrulamayla giderildiğinde 0,29 ve 0,30'a düşer. Koşullar toparlanma düzeyindeki değişkenliğin yaklaşık üçte birini açıklar. Random Forest önem sıralaması: yangın öncesi NBR 0,69, yükseklik 0,19, kuzey-güney eğim 0,05, dNBR 0,04, eğim 0,03. Blok boyutu büyüdükçe (5 km) derin ağaç modellerinin becerisi hızla düşer, doğrusal model daha sağlamdır.

**Het göstergesi.** Het, tek bir tarih içindeki pikselleri birbiriyle karşılaştırdığı için ofset düzeltmesinden ve yıllar arası farklardan neredeyse etkilenmemiştir; bütün tanılama sonuçları önceki sürümle ±0,01 içinde aynıdır.
- Ham toparlanma (NBR artışı) koşullarla büyük ölçüde açıklanır (dNBR ile r = 0,89). Het ise koşullardan neredeyse bağımsızdır (bütün koşullarla |r| ≤ 0,035).
- Aynı yazın farklı tarihleri arasında Het'in tekrarlanabilirliği yüksektir (r = 0,91–0,93). Yani ölçüm gürültüsü değil, kalıcı bir sinyal taşır.
- Artık varyansın %47'si 50 m – 1 km ölçeğindedir ve bu bileşen tarihler arasında en tekrarlanabilir olanlardandır (r = 0,94).
- Koşullu ölçek kullanan Het-σ, yayılımı koşul grupları arasında eşitler (σ max/min = 1,02–1,13; Het-z için 1,14–1,51).
- Beklenen değer modelinin mekansal CV R²'si 0,31'dir. Ham %10–%90 aralığı %71 kapsar (hedef %80); konformal düzeltmeyle rastgele bloklarda %79'a, batıdan doğuya aktarımda %75'e çıkar.

| | |
|---|---|
| ![dNBR](outputs/figures/dnbr_preview.png) | ![Şiddet](outputs/figures/severity_classified.png) |
| ![Zaman serisi](outputs/figures/recovery_timeseries.png) | ![Toparlanma eğrileri](outputs/figures/recovery_curves.png) |
| ![Sürücüler](outputs/figures/recovery_vs_baseline_vigor.png) | ![Het haritası](outputs/figures/het_map.png) |

## ⚠️ Önemli Düzeltme: Sentinel-2 Radyometrik Ofset

ESA, **işleme sürümü (processing baseline) 04.00** ile birlikte (25 Ocak 2022'den itibaren üretilen ve sonradan yeniden işlenen ürünler) Sentinel-2 L2A yansıma değerlerine **+1000 DN** ofset eklemiştir (`BOA_ADD_OFFSET = −1000`). Planetary Computer veriyi bu haliyle sunar. Ofset düzeltilmezse:

```
NBR_hatalı = (NIR − SWIR) / (NIR + SWIR + 2000)
```

olur; payda yapay olarak büyür ve 2022 sonrası NBR değerleri sıfıra doğru sıkışır (tipik bitki örtüsünde ~%30-35 küçülme). Bu durum 2021 (ofsetsiz) ile sonraki yılların karşılaştırılmasını sistematik olarak bozar ve örneğin "toparlanmanın yangın öncesi düzeyin altında platoya ulaşması" gibi bir sonucu kısmen ya da tamamen yapay olarak üretebilir.

`src/wildfire/imagery.py` artık her karo için `s2:processing_baseline` özelliğini okuyup gerekiyorsa ofseti mozaiklemeden önce uygular. Eski önbelleklerin yanlışlıkla yeniden kullanılmaması için `PIPELINE_VERSION` eklenmiştir: `build_dense_timeseries.py` eski sürümlü CSV'yi `data/interim/` altına yedekleyip baştan başlar, `het_reliability.py` önbellek dosyalarını sürüm numarasıyla adlandırır.

Aynı güncellemede ayrıca şu hatalar düzeltilmiştir:
- SCL nodata pikselleri (`masked=True` ile NaN olan) "geçerli" sayılıyordu; maskeye `notnull` koşulu eklendi.
- Boolean maskeler yeniden örneklenirken kapsama dışı pikseller varsayılan nodata değeri (255) ile doldurulup geçerli görünüyordu; `align_to_reference()` yardımcı fonksiyonu eklendi.
- Yangın sonrası görüntü, yangın öncesi ızgaraya açıkça hizalanmıyordu.
- `model_recovery.py` içindeki `fillna(False)`, yeni pandas sürümlerinde object dtype bırakıp `~` operatörünü bozabiliyordu.
- `requirements.txt` eksikti (pandas, scikit-learn, xarray, pyproj yoktu) ve kullanılmayan ağır paketler (torch, plotly, scikit-image) içeriyordu.
- Şiddet eşikleri ve etiketleri tek bir yerde (`src/wildfire/severity.py`) toplandı.

Sonraki inceleme (Kasım 2026, `PIPELINE_VERSION = 3`):
- Zaman serilerinde bir tarih, bir şiddet sınıfının ortalamasına yalnızca o sınıfın piksellerinin en az %50'si o tarihte geçerliyse katılır (`MIN_CLASS_COVERAGE`). Önceden 50 piksel (sınıfın ~%0,05'i) yetiyordu; kısmen bulutlu ya da eksik karolu tarihler, sınıfın küçük ve temsili olmayan bir parçasının ortalamasını tam görüntü gibi seriye ekliyordu. CSV'lere `kapsama` ve `n_piksel` sütunları eklendi.
- `estimate_recovery_time.py` ve Het betikleri, girdileri güncel işleme sürümüyle üretilmemişse uyarı verir (`recovery_dataset.npz` artık sürüm bilgisini saklar).
- `het_reliability.py`: ek tarihlerin mozaiği dışında kalan noktalar, en yakın sınır pikselinin değerini almak yerine geçersiz sayılır.
- Toparlanma süresi, başlangıç düzeyi yangın öncesinin üstündeyse (formül tanımsız) artık hesaplanmaz; ana tarih ek tarihlerden biriyle çakışırsa o tarih güvenilirlik analizinden çıkarılır; `SpatialFolds` kimlik kodlamasının bozulacağı çok küçük blok boyutlarında hata verir.

## Sınırlılıklar

- Tek bir yangın olayı incelenmiştir; bulguların genellenebilirliği henüz sınanmamıştır.
- NBR bir vekil göstergedir; tür kompozisyonu, biyokütle veya ağaç örtüsünü doğrudan ölçmez. Çalılık/maki hızlı yeşerip NBR'yi orman yeniden oluşmadan yükseltebilir.
- Tarihler arası fenoloji, güneş geometrisi ve atmosferik koşul farkları zaman serisine gürültü katar.
- Kontrol grubu yangın sahnesi içindeki yanmamış piksellerdir; yangın kenarı etkileri ya da yanık alandan farklı arazi koşulları taşıyabilir. Kontrol düzeltmesi şimdilik yalnızca yıllık seriye uygulanmıştır, yoğun seriye ve toparlanma süresi kestirimine uygulanmamıştır.
- Müdahale (ağaçlandırma, tahliye), toprak ve mikro-iklim gibi önemli faktörler modelde yoktur; açıklanamayan varyansın büyük kısmı bunlara bağlı olabilir.
- Birim testleri çekirdek fonksiyonları kapsar; uçtan uca (gerçek veriyle) doğrulama, pipeline'ın yeniden çalıştırılıp çıktıların karşılaştırılmasıyla yapılır.

## Planlanan Geliştirmeler

- **Genellenebilirlik testi:** Yöntemin 2021'in diğer büyük yangınlarına (Marmaris, Bodrum, Köyceğiz) uygulanması.
- **Kümeleme analizi:** Toparlanma hızına göre bölgelerin gruplandırılması.
- Komut satırı parametreleri (tarih, bölge) ve yapılandırma dosyası.
- Lojistik toparlanma eğrisi ve interaktif harita paneli.

## Yöntemsel Not

İlk aşamada toparlanma örüntülerinin kümeleme yöntemleriyle gruplandırılması planlanmıştı. Analiz ilerledikçe daha belirgin bir soru ortaya çıktı: toparlanmayı belirleyen yangın şiddeti mi, arazi özellikleri mi? Bu soru denetimli regresyonla daha doğrudan test edilebildiği için yöntem bu yönde genişletildi; kümeleme ileriki çalışmalara bırakıldı.

## Kaynaklar

- Key, C. H., & Benson, N. C. (2006). *Landscape Assessment (LA): Sampling and Analysis Methods.* USDA Forest Service, RMRS-GTR-164-CD.
- ESA (2022). *Sentinel-2 Processing Baseline 04.00 — introduction of BOA_ADD_OFFSET.*
- Miller, J. D., & Thode, A. E. (2007). Quantifying burn severity in a heterogeneous landscape with a relative version of the delta Normalized Burn Ratio (dNBR). *Remote Sensing of Environment*, 109(1), 66–80.
- Kennedy, R. E. et al. (2012). Spatial and temporal patterns of forest disturbance and regrowth within the area of the Northwest Forest Plan. *Remote Sensing of Environment*, 122, 117–133.
- Frazier, R. J. et al. (2018). Analyzing spatial and temporal variability in short-term rates of post-fire vegetation return from Landsat time series. *Remote Sensing of Environment*, 205, 32–45.
- Roberts, D. R. et al. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography*, 40(8).

## Veri Atfı ve Lisans

Copernicus Sentinel verisi içerir (Microsoft Planetary Computer üzerinden işlenmiştir). ESA WorldCover © ESA WorldCover project ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Copernicus DEM © DLR/Airbus.

Kod MIT lisansı ile sunulmaktadır.
