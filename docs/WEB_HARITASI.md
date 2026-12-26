# Etkileşimli Web Haritası Teknik Dokümantasyonu

Manavgat 2021 yangın şiddeti ve toparlanma (`Het`) analizinin tarayıcı tabanlı etkileşimli harita arayüzüne nasıl dönüştürüldüğünü, kullanılan veri/döşeme üretim hattını, arayüz bileşenlerini, otomatik yayınlama düzenini ve geliştirme yol haritasını açıklar.

> Proje özetine dönmek için **[README.md](../README.md)**, Python analiz hattı ve istatistiksel yöntem ayrıntıları için **[docs/AYRINTILAR.md](AYRINTILAR.md)** dosyasına bakabilirsiniz.

## İçindekiler

- [Genel bakış ve canlı bağlantı](#genel-bakış-ve-canlı-bağlantı)
- [Mimari ve dosya yapısı](#mimari-ve-dosya-yapısı)
- [Neden ham vektör yerine WebP XYZ döşeme?](#neden-ham-vektör-yerine-webp-xyz-döşeme)
- [Veri hazırlama ve döşeme üretim hattı](#veri-hazırlama-ve-döşeme-üretim-hattı)
  - [Kaynak katmanlar ve eşik doğrulaması](#kaynak-katmanlar-ve-eşik-doğrulaması)
  - [Renk tabloları](#renk-tabloları)
  - [GDAL dönüşüm komutları](#gdal-dönüşüm-komutları)
  - [Karşılaşılan GDAL sorunu ve çözümü](#karşılaşılan-gdal-sorunu-ve-çözümü)
- [Harita altlığı ve kütüphane uyumluluğu](#harita-altlığı-ve-kütüphane-uyumluluğu)
- [Arayüz araçları ve özel katman kontrolleri](#arayüz-araçları-ve-özel-katman-kontrolleri)
- [Analiz paneli ve veri kaynakları](#analiz-paneli-ve-veri-kaynakları)
  - [Kullanılan CSV dosyaları](#kullanılan-csv-dosyaları)
  - [Sekmeler ve teknik ayrıntılar](#sekmeler-ve-teknik-ayrıntılar)
  - [Hariç tutulan CSV dosyaları](#hariç-tutulan-csv-dosyaları)
- [Renk ve veri doğrulama yöntemleri](#renk-ve-veri-doğrulama-yöntemleri)
- [Yerelde çalıştırma](#yerelde-çalıştırma)
- [Otomatik yayınlama ve GitHub Pages](#otomatik-yayınlama-ve-github-pages)
  - [GitHub Actions iş akışı](#github-actions-iş-akışı)
  - [Yetkilendirme ve gitignore notları](#yetkilendirme-ve-gitignore-notları)
- [Bilinen kısıtlamalar](#bilinen-kısıtlamalar)
- [Geliştirme yol haritası](#geliştirme-yol-haritası)
  - [Arayüz iyileştirmeleri ve depo temizliği](#arayüz-iyileştirmeleri-ve-depo-temizliği)
  - [Analiz ve bilimsel görselleştirme](#analiz-ve-bilimsel-görselleştirme)
  - [Yeni yangınlarla çoklu yangın desteği](#yeni-yangınlarla-çoklu-yangın-desteği)
  - [Altyapı ve ölçeklenebilirlik](#altyapı-ve-ölçeklenebilirlik)

---

## Genel bakış ve canlı bağlantı

**Canlı harita:** [https://hakanefetuysuz.github.io/wildfire-recovery-cv/](https://hakanefetuysuz.github.io/wildfire-recovery-cv/)

Web arayüzü herhangi bir arka uç (backend) sunucusu gerektirmeden tamamen statik dosyalarla çalışır. İki ana mekânsal katmanı ve 2021–2026 dönemine ait özet istatistik tablolarını tek ekranda birleştirir:

- **Yanma Şiddeti (30 m):** `manavgat_2021.gpkg` içindeki `siddet_poligonlari` katmanından (45.324 poligon, sınıf `3–6`) üretilen kategorik katman.
- **Toparlanma — Het (100 m):** `toparlanma_100m` katmanından üretilen sürekli koşullu toparlanma sapması (`−5,50` ile `+4,26` arası) katmanı.
- **Analiz Paneli:** `web/data/` altındaki 5 CSV dosyasını (`27,71 KB`) doğrudan tarayıcıda okuyup `Chart.js v4` ile etkileşimli grafik ve tablolara dönüştüren yan panel.

![Canlı haritada Yanma Şiddeti katmanı ve arayüz kontrolleri](webmap/01-canli-harita-siddet.png)
*Şekil 1: OpenFreeMap Positron altlığı üzerinde Yanma Şiddeti (30 m) katmanı, dinamik lejant, saydamlık kaydırıcısı ve harita araçları (Analiz Paneli kapalı).*

![Canlı haritada Toparlanma Het katmanı](webmap/02-harita-het-katmani.png)
*Şekil 2: Aynı görünümde Toparlanma — Het (100 m) katmanı ve `−5,5` – `+4,26` aralığına orantılı renk skalası lejantı.*

---

## Mimari ve dosya yapısı

`qgis2web` eklentisinin oluşturduğu temel Leaflet iskeleti temizlenmiş, ağır vektör verileri (`data/*.js`) çıkarılarak yerine önceden üretilmiş WebP XYZ döşemeleri ve modüler özel kodlar bağlanmıştır. Tüm yollar göreli (`./tiles/`, `./data/`, `./custom_code/`) tanımlandığı için site GitHub Pages alt dizininde (`/wildfire-recovery-cv/`) ek yapılandırma olmadan çalışır.

```text
wildfire-recovery-cv/
├── .github/workflows/
│   └── deploy-webmap.yml          # web/ klasörünü GitHub Pages'e yayınlayan iş akışı
├── ramps/
│   ├── siddet.txt                 # Yanma şiddeti (3–6) RGBA renk tablosu
│   └── het.txt                    # Het (−5.5..4.26) ıraksak RGBA renk tablosu
└── web/
    ├── index.html                 # Leaflet + OpenFreeMap + katman seçici (temizlenmiş)
    ├── css/                       # Leaflet, qgis2web, FontAwesome ve ölçüm aracı stilleri
    ├── js/                        # Leaflet, leaflet-hash, leaflet-measure betikleri
    ├── webfonts/                  # FontAwesome ikon fontları (cetvel/ölçüm ikonu vb.)
    ├── custom_code/
    │   ├── custom.css             # Lejant, saydamlık, koordinat ve dönüş butonu stilleri
    │   ├── custom.js              # Harita kontrolleri ve dinamik lejant mantığı
    │   ├── analytics_panel.css    # Sağdan açılan analiz paneli stilleri
    │   └── analytics_panel.js     # CSV ayrıştırıcı ve Chart.js v4 grafikleri
    ├── data/                      # Analiz panelinin beslendiği 5 CSV (~27,7 KB)
    └── tiles/
        ├── siddet/{z}/{x}/{y}.webp # 30 m kategorik döşemeler (z 9–14)
        └── het/{z}/{x}/{y}.webp    # 100 m sürekli döşemeler (z 9–14)
```

---

## Neden ham vektör yerine WebP XYZ döşeme?

İlk denemede `qgis2web`'in `200 m`'ye küçültülmüş `manavgat_2021_web.gpkg` verisinden ürettiği ham GeoJSON/JS çıktıları (`manavgat_2021_websiddet_web_1.js` + `manavgat_2021_webtoparlanma_200m_2.js`) toplam **~8,96 MB** boyutundaydı. Ayrıca `het` değerlerini doğrudan 5 eşit aralığa bölmek de görsel yorumu bozuyordu:

| Yaklaşım | Boyut / Performans | Temel Sorun / Avantaj |
| :--- | :--- | :--- |
| **Ham vektör JS (`qgis2web`)** | ~8,96 MB (200 m düşürülmüş veri) | Tarayıcı metni tek seferde bellekte ayrıştırır; mobilde donma/yavaş açılma riski (rahat bant 500 KB – 2 MB). |
| **5 eşit aralıklı `het` boyaması** | Aralık `9,76`, adım `1,952` (`−5,50 / −3,55 / −1,60 / +0,36 / +2,31 / +4,26`) | Poligonların büyük kısmı ortada yığılır, uç sınıflar boş kalır. Orta sınıf sıfır etrafında simetrik olmadığı için `durum` etiketleriyle çelişir (`−1,24` *Geride* ile `−0,27` *Beklendiği gibi* aynı renge düşer). |
| **WebP XYZ döşeme (uygulanan)** | **6,40 MB** (tam çözünürlük: 30 m + 100 m) | Tarayıcı yalnızca ekranda görünen birkaç küçük `.webp` parçasını indirir. Hem `8,96 MB` vektörden daha hafiftir hem de tam çözünürlüğü korur. |

Ek olarak `WebP`, şeffaflık (alpha) kanalını desteklediği için `JPEG`'de oluşan siyah kenar sorununu ortadan kaldırır ve `PNG`'ye göre dosya boyutunu belirgin biçimde küçültür.

---

## Veri hazırlama ve döşeme üretim hattı

Dönüşüm Windows'ta QGIS `3.44.15` ile birlikte gelen **OSGeo4W Shell** ortamında **GDAL `3.13.3` ("Iowa City")** kullanılarak yapılmıştır. Akış:

`Vektör (.gpkg)` → `Rasterize (piksel)` → `Color-relief (RGBA)` → `Warp (EPSG:3857)` → `Tile (WebP XYZ)`

### Kaynak katmanlar ve eşik doğrulaması

Önce kaynak dosyanın koordinat sistemi, kapsamı ve öznitelik değerleri kontrol edildi:

```bat
gdalinfo --version
ogrinfo -so manavgat_2021.gpkg siddet_poligonlari
ogrinfo -sql "SELECT DISTINCT sinif, etiket FROM siddet_poligonlari ORDER BY sinif" manavgat_2021.gpkg
ogrinfo -sql "SELECT durum, MIN(het), MAX(het) FROM toparlanma_200m GROUP BY durum" manavgat_2021_web.gpkg
```

Doğrulanan değerler:

- **Koordinat sistemi:** `EPSG:32636` (`WGS 84 / UTM zone 36N`), birim **metre** — piksel boyutları doğrudan metre olarak verilebilir.
- **Kapsam (`siddet_poligonlari`):** `(317330, 4058000) – (388920, 4117800)` ≈ `71,59 km × 59,80 km`. `30 m` çözünürlükte `2386 × 1993` (~4,76 milyon) piksel üretir.
- **Poligon sayısı:** `45.324`.
- **Şiddet sınıfları:** `3` (Düşük şiddet), `4` (Orta-düşük şiddet), `5` (Orta-yüksek şiddet), `6` (Yüksek şiddet).
- **`Het` durum eşikleri (`toparlanma_200m`):**
  - `Geride`: `−5,50` – `−1,01`
  - `Beklendiği gibi`: `−1,00` – `+1,00`
  - `Beklenenden iyi`: `+1,01` – `+4,26`

### Renk tabloları

`ramps/` dizininde tutulan düz metin dosyalarında her satır `değer R G B alpha` biçimindedir (`alpha = 0` şeffaf, `255` opak; `nv` boş/nodata pikselleri görünmez yapar).

**`ramps/siddet.txt`** (kategorik):
```text
3 145 207 96 255
4 254 224 139 255
5 252 141 89 255
6 215 48 39 255
nv 0 0 0 0
```

**`ramps/het.txt`** (ıraksak, ortadaki kontrastı korumak için `±1` ve `±2` ara çapalarıyla):
```text
-5.5 165 0 38 255
-2.0 215 48 39 255
-1.0 252 141 89 255
0.0 245 245 220 255
1.0 145 207 96 255
2.0 26 152 80 255
4.26 0 104 55 255
nv 0 0 0 0
```

> `toparlanma_100m` içinde `−5,5`'ten küçük veya `+4,26`'dan büyük tekil pikseller varsa `gdaldem color-relief` bunları otomatik olarak uç renklere sabitler.

### GDAL dönüşüm komutları

**Yanma Şiddeti (`siddet_poligonlari`, 30 m, kategorik):**
```bat
gdal_rasterize -l siddet_poligonlari -a sinif -tr 30 30 -a_nodata 255 -ot Byte manavgat_2021.gpkg tmp_siddet.tif
gdaldem color-relief tmp_siddet.tif ramps/siddet.txt tmp_siddet_rgba.tif -alpha -nearest_color_entry
gdalwarp -overwrite -t_srs EPSG:3857 -r near tmp_siddet_rgba.tif tmp_siddet_3857.tif
gdal2tiles --xyz -z 9-14 --exclude --tiledriver=WEBP --webp-quality=85 tmp_siddet_3857.tif web\tiles\siddet
```

**Toparlanma (`toparlanma_100m`, 100 m, sürekli `het`):**
```bat
gdal_rasterize -l toparlanma_100m -a het -tr 100 100 -a_nodata -9999 -ot Float32 manavgat_2021.gpkg tmp_het.tif
gdaldem color-relief tmp_het.tif ramps/het.txt tmp_het_rgba.tif -alpha
gdalwarp -overwrite -t_srs EPSG:3857 -r bilinear tmp_het_rgba.tif tmp_het_3857.tif
gdal2tiles --xyz -z 9-14 --exclude --tiledriver=WEBP --webp-quality=85 tmp_het_3857.tif web\tiles\het
```

Kritik bayrak tercihleri:
- **`-a_nodata 255` / `-9999`:** Şiddette `0` koduyla çakışmaması için `255`, negatif `het` değerleriyle çakışmaması için `−9999` seçildi.
- **`-nearest_color_entry` ve `-r near`:** Yalnızca kategorik şiddet katmanında kullanıldı; sınıf renklerinin yeniden örneklemede birbirine karışıp sahte ara renkler üretmesini engeller.
- **`-r bilinear`:** Sürekli `het` değerlerinde yumuşak renk geçişi sağlar.
- **`--xyz`:** Leaflet'in beklediği `{z}/{x}/{y}` sırasını üretir (aksi hâlde TMS olarak Y ekseni ters çıkar).
- **`--exclude`:** Tamamen boş şeffaf karoları diske yazmayarak dosya sayısını düşürür.
- **`-z 9-14`:** Manavgat ölçeği için yeterli detay ve makul dosya sayısı üretir. Leaflet tarafında `maxNativeZoom: 14` + `maxZoom: 18` ile daha yakına inildiğinde `404` yerine `z14` karoları büyütülür.

### Karşılaşılan GDAL sorunu ve çözümü

GDAL `3.13.3` sürümünde `gdal2tiles` arka planda yeni `gdal.alg.raster.tile` motoruna yönlendirilir. Çıktı yolu POSIX eğik çizgi ve sondaki `/` ile (`web/tiles/het/`) verildiğinde Windows'ta şu hata alındı:

```text
RuntimeError: tile: Cannot create output directory web/tiles/het/
```

Sondaki eğik çizgiyi kaldırıp Windows ters bölü çizgisi (`web\tiles\siddet`, `web\tiles\het`) kullanmak sorunu çözdü. Benzer bir dizin hatası tekrarlanırsa `--legacy` bayrağı veya Türkçe karakter/boşluk içermeyen geçici bir dizin (ör. `C:\tiles_tmp\`) yedek çözüm olarak kullanılabilir.

---

## Harita altlığı ve kütüphane uyumluluğu

İlk yerel doğrulamalarda standart OpenStreetMap raster döşemeleri kullanıldı; ancak OSM altlığındaki orman yeşili ve sembol yoğunluğu, özellikle yanık şiddeti ve `Het` katmanlarındaki yeşil-turuncu tonlarla karışarak okunabilirliği düşürüyordu. Ayrıca canlı yayında OSM genel döşeme sunucularına doğrudan yoğun istek atmak bloklanma riski taşır.

![OSM altlığı ile ilk yerel test görüntüsü](webmap/03-altlik-karsilastirma-osm.png)
*Şekil 3: İlk test aşamasında OpenStreetMap altlığı; yeşil orman alanları ve yoğun simgeler yangın katmanıyla görsel olarak çakışıyordu. OpenFreeMap Positron (Şekil 1–2) bu gürültüyü ortadan kaldırdı.*

Bu nedenle **OpenFreeMap (`Positron`)** vektör altlığına (`https://tiles.openfreemap.org/styles/positron`) geçildi:
- API anahtarı gerektirmez.
- Sade açık gri arka planı sayesinde kırmızı, turuncu ve yeşil veri katmanlarını net biçimde öne çıkarır.

**Önemli sürüm uyumluluğu notu:** OpenFreeMap'in resmi Leaflet dokümantasyonu `npm`/Vite projelerine ve klasik global `<script>` (UMD) desteğini bırakan **MapLibre GL JS v6** sürümüne göre yazılmıştır. `qgis2web` çıktısı düz `<script>` etiketleriyle çalıştığı için v6 doğrudan kullanılamaz. Bu yüzden UMD uyumlu sürüm çifti sabitlendi:

- CSS: `https://unpkg.com/maplibre-gl@5/dist/maplibre-gl.css`
- JS (sıra önemlidir):
  1. `https://unpkg.com/maplibre-gl@5/dist/maplibre-gl.js` *(v5 hattı, `5.24.0`)*
  2. `https://cdn.jsdelivr.net/npm/@maplibre/maplibre-gl-leaflet@0.1.4/leaflet-maplibre-gl.js`

Altlık `pane: 'tilePane'` (`z-index: 200`) ve `interactive: false` ile eklendi; WebP katmanları ise özel `dataPane` (`z-index: 350`) üzerinde tutularak altlığın veri katmanlarını örtmesi engellendi. `L.maplibreGL` telif bilgisini Leaflet'e otomatik taşımadığı için `attribution: 'OpenFreeMap © OpenMapTiles Data from OpenStreetMap'` satırı açıkça yazıldı.

---

## Arayüz araçları ve özel katman kontrolleri

`web/index.html` dosyasına müdahale etmeden tüm harita araçları `web/custom_code/custom.css` ve `custom.js` içinde modüler olarak tanımlandı:

- **Radyo düğmeli katman seçici (sağ üst):** `L.control.layers` ile `Yanma Şiddeti (30m)` ve `Toparlanma — Het (100m)` tek seferde yalnızca biri görünür olacak şekilde yapılandırıldı (üst üste binip renk çamurlaşması önlenir).
- **Dinamik lejant ve katlama butonu (sağ alt):** `baselayerchange` olayında metin yerine doğrudan katman nesnesi (`e.layer === hetLayer`) kontrol edilir. `Het` renk çubuğundaki duraklar `−5,5..+4,26` aralığındaki gerçek konumlarına göre orantılı yerleştirildi:
  - `−5,5`: `%0` · `−2,0`: `%35,86` · `−1,0`: `%46,11` · `0,0`: `%56,35` · `+1,0`: `%66,60` · `+2,0`: `%76,84` · `+4,26`: `%100`
- **Senkron saydamlık kaydırıcısı (`0–100%`, adım `5`, varsayılan `85%`):** İki katmana birden uygulanır, böylece katman geçişinde ayar kaybolmaz. `disableClickPropagation` ve `disableScrollPropagation` ile sürüklerken haritanın kayması engellenir.
- **Yangın alanına dönüş (`⌂`) butonu (sol üst):** `fitBounds` ile ilk açılış sınırlarına (`[36.75198, 31.17087] – [37.09812, 31.77672]`) geri döndürür.
- **Canlı imleç koordinatı ve metrik ölçek çubuğu (sol alt):** `600 px` altındaki mobil ekranlarda yer kazanmak için koordinat kutusu otomatik gizlenir.
- **URL konum takibi ve ölçüm aracı:** `leaflet-hash` (`#zoom/lat/lng`) ve `leaflet-measure` (metre/kilometre, m²/hektar).

---

## Analiz paneli ve veri kaynakları

Haritanın mekânsal çıktısını zaman boyutu ve istatistiksel tanı özetleriyle tamamlamak için `web/custom_code/analytics_panel.css` ve `analytics_panel.js` eklendi. Panel `Chart.js v4` (CDN) kullanır; sağdan kayarak açılır (`Escape` tuşuyla veya `×` ile kapanır).

### Kullanılan CSV dosyaları

`outputs/tables/` altındaki 20 CSV'nin tamamı yerine ilk sürüm için çekirdek **5 dosya** (`28.377` bayt ≈ **`27,71 KB`**) `web/data/` içine kopyalandı:

| Dosya | Boyut | Satır | Paneldeki görevi |
| :--- | :---: | :---: | :--- |
| `recovery_timeseries_dense.csv` | 24,30 KB | 295 | 75 gözlem tarihi (2021–2026, sürüm 3) için sınıf bazlı ortalama NBR çizgi grafiği ve piksel kapsaması. |
| `recovery_metrics.csv` | 806 B | 4 | Ham vs. kontrol düzeltmeli `RRI`, `R80P`, `YrYr` ve doğrusal `T80` (uygun olanlarda medyan seçeneğiyle). |
| `recovery_time.csv` | 846 B | 4 | Geç dönem eğimine dayalı doğrusal toparlanma süresi (`8,1–8,9 yıl`) ve üstel model güvenilirlik durumu. |
| `het_comparison.csv` | 432 B | 4 | `Het` ile klasik göstergelerin koşul bağımlılığı (`max \|r\|` ve mekânsal CV `R²`). |
| `het_h1_test.csv` | 1.411 B | 24 | `1000 m` / `3000 m` blok boyutlarında *2026 NBR düzeyi* ve *NBR artışı* için `R²` karşılaştırması. |

Tüm dosyalar UTF-8, BOM'suz ve tırnak içi virgül içermeyen düz yapıdadır. `parseCSV` fonksiyonu `.split(/\r?\n/)` kullandığı için Windows (`CRLF`) ve Linux (`LF`) satır sonu dönüşümlerinden etkilenmez.

### Sekmeler ve teknik ayrıntılar

1. **Zaman Serisi:** `2021-07-20` (yangın öncesi) satırı ham dosyada `2021-08-14`'ten sonra yer alır ve `t_yil` değeri boştur; arayüz tarihleri kronolojik sıralar ve bu noktanın açılıp kapatılmasına izin verir. `Orta-düşük` ve `Orta-yüksek` sınıflarında 1'er (`2024-07-24`), `Yüksek` sınıfta 3 eksik tarih (`2023-08-09`, `2024-07-24`, `2025-08-18`) bulunduğundan çizgide kopma olmaması için `spanGaps: true` kullanıldı. Alttaki tabloda üstel `model_toparlanma_yil` değerinin 4 sınıfta da boş (tavan `A` doygunluğa ulaşmadı veya plato belirlenemedi) olduğu açıkça not edilir.
2. **Metrikler:** `T80_gozlenen_yil` ve `T80_model_yil` henüz boş olduğundan yalnızca `T80_dogrusal_yil` gösterilir. `YrYr` için medyan sütunu olmadığından o metrik seçildiğinde medyan kutucuğu otomatik devre dışı kalır.
3. **Het & H1:** `Het` göstergesinde `max |r| = 0,035` ve mekânsal CV `R² = −0,386` iken ham NBR artışında `r(dNBR) = 0,888` ve CV `R² = 0,848` olduğu yatay çubuk grafik ve renk tonlamalı korelasyon matrisiyle özetlenir. Alt bölümde blok boyutu (`1000 m` / `3000 m`) ve hedef değişken seçilerek doğrusal model ile sığ ağaç modeli kıyaslanır.

Sekme veya filtre her değiştiğinde `mountChart` önceki grafik örneğini `.destroy()` ederek `"Canvas is already in use"` bellek/çizim hatasını önler.

![Analiz Paneli Zaman Serisi sekmesi](webmap/04-analiz-paneli-zaman-serisi.png)
*Şekil 4: Zaman Serisi sekmesi; ortalama NBR eğrisi, eksik nokta bilgilendirmesi ve doğrusal toparlanma süresi tablosu.*

![Analiz Paneli Metrikler sekmesi](webmap/05-analiz-paneli-metrikler.png)
*Şekil 5: Metrikler sekmesi; ham ve kontrol düzeltmeli toparlanma göstergeleri karşılaştırması.*

![Analiz Paneli Het ve H1 sekmesi](webmap/06-analiz-paneli-het-h1.png)
*Şekil 6: Het & H1 sekmesi; koşul bağımlılığı yatay çubuk grafiği, korelasyon tablosu ve H1 testi sonuçları.*

### Hariç tutulan CSV dosyaları

İlk sürümü sade tutmak için `outputs/tables/` altındaki diğer 15 dosya web paketine alınmamıştır:
- **İleride "Tanı / Detay" sekmesine eklenebilir (11 dosya):** `curve_comparison.csv`, `prefire_baseline.csv`, `het_skill_curve.csv`, `het_reliability.csv`, `het_unburned.csv`, `het_scales.csv`, `het_model_year.csv`, `het_diagnostics.csv`, `het_h1_difference.csv`, `het_illumination_scales.csv`, `het_illumination_skill.csv`.
- **Dahil edilmeyecek (4 dosya):** `recovery_timeseries.csv` (`_dense` dosyasının tekrarı), `performance.csv` ve `performance_dense_date.csv` (yalnızca kod çalışma süresi/bellek ölçümleri), `recovery_metrics_pixels.csv` (web arayüzü için gerekli olmayan küçük yardımcı çıktı).

---

## Renk ve veri doğrulama yöntemleri

Üretilen WebP döşemelerinin tersleme, kayma veya renk eşleme hatası içermediğini doğrulamak için 4 adımlı kontrol uygulanır:

1. **Referans görsel karşılaştırması:** `outputs/figures/het_map.png` ile web haritasındaki `Het` katmanının kızıl/yeşil yoğunluk kümelerinin (ör. kuzeydeki kızıl yamalar ile merkez ve doğudaki koyu yeşil kümeler) konumca örtüşmesi kontrol edilir.
2. **Noktasal koordinat – QGIS eşleşmesi:** Tarayıcı konsolunda (F12) `map.on('click', e => console.log(e.latlng.lng.toFixed(5) + ', ' + e.latlng.lat.toFixed(5)));` çalıştırılarak koyu kızıl ve koyu yeşil birer nokta alınır. QGIS'te `toparlanma_100m` katmanı `EPSG:4326` görünümünde açılıp **Kimlik Göster (Identify)** ile aynı noktada kızıl için `het < −1`, yeşil için `het > +1` olduğu doğrulanır.
3. **İstatistiksel tutarlılık:** Öznitelik tablosunda `het < −2` ve `het > +2` filtreleriyle iki uç grubun `nbr_2026` dağılımlarının beklenen yönde ayrıştığı gözlenir.
4. **Uydu görüntüsü bağlam kontrolü:** Aynı uç noktaların güncel uydu görüntüsünde kayaç, yol, tarla veya yapılaşma gibi doğal olmayan yüzey değişimlerinden kaynaklanıp kaynaklanmadığı incelenir.

---

## Yerelde çalıştırma

Tarayıcı güvenlik kısıtları (`CORS`) nedeniyle `web/index.html` dosyasına doğrudan çift tıklamak CSV dosyalarının `fetch()` ile okunmasını engeller. `web/` klasöründe yerel bir HTTP sunucusu başlatılmalıdır:

```bash
cd web
python -m http.server 8000
```

Ardından tarayıcıda `http://localhost:8000` adresini açın. Stil veya betik değişikliklerinden sonra önbelleği atlamak için `Ctrl + F5` kullanın.

---

## Otomatik yayınlama ve GitHub Pages

### GitHub Actions iş akışı

`.github/workflows/deploy-webmap.yml` dosyası, `master` dalına `web/**` veya iş akışı dosyasının kendisini etkileyen bir `push` geldiğinde (ya da `workflow_dispatch` ile elle tetiklendiğinde) çalışır. Ağır bir QGIS/Docker ortamına ihtiyaç duymaz; yalnızca hazır statik `web/` klasörünü yayınlar:

- **İzinler:** `contents: read`, `pages: write`, `id-token: write`.
- **Eşzamanlılık:** `concurrency.group: "pages"` ve `cancel-in-progress: false` (üst üste gelen dağıtımların yarıda kesilmesini önler).
- **Yayın öncesi doğrulama adımı:**
  - `web/` toplam boyutunun `900 MB` altında olduğunu (GitHub Pages sıkıştırılmamış sınırı `1 GB`),
  - `web/index.html` ve `web/custom_code/` içinde unutulmuş `file:///` yolu bulunmadığını,
  - `web/tiles/` altında `0` baytlık bozuk döşeme olmadığını kontrol eder.
- **Eylemler:** `actions/checkout@v4` → `actions/upload-pages-artifact@v3` (`path: web`) → `actions/deploy-pages@v4`.

### Yetkilendirme ve gitignore notları

- **Repo sahibi ayarı:** `Settings → Pages → Build and deployment → Source: GitHub Actions` seçimi yalnızca repo sahibi (**Admin**) tarafından yapılabilir. Kişisel GitHub depolarında işbirlikçilere (`Write` yetkisi) `Admin` verilemez; bu ayar bir kez açıldıktan sonra `Write` yetkili her `push` otomatik yayınlanır.
- **`.gitignore` kuralları:** Ağır ham CBS dosyalarının yanlışlıkla depoya girmemesi için aşağıdaki kalıplar eklenmiştir:
  ```gitignore
  *.gpkg
  *.tif
  *.tiff
  qgis2web_*/
  ```
- **Satır sonu uyarısı:** Windows Git istemcisi CSV dosyaları eklenirken `"LF will be replaced by CRLF"` uyarısı verebilir; veri ve tarayıcı tarafındaki `parseCSV` etkilenmez.

---

## Bilinen kısıtlamalar

- **Alt bilgi (attribution) çakışması:** Analiz Paneli açıkken sağ alttaki `OpenFreeMap` / `Leaflet` atıf yazısı panelin altında kısmen kesilmektedir (panel kapalıyken tam görünür).
- **Zaman ekseni aralığı:** `Chart.js` zaman serisi eksenini tarih bazlı ölçek yerine eşit aralıklı kategori olarak dizdiği için yoğun gözlem bulunan 2025–2026 dönemleri eksende daha geniş yer kaplar.
- **Tıklama popup'ı yok:** Döşemeler önceden üretilmiş görsel WebP karoları olduğundan tekil bir hücreye tıklayıp `het`, `nbr_2026` veya `alan_ha` değerlerini görmek şimdilik mümkün değildir.
- **Dış CDN bağımlılığı:** `Chart.js v4`, `MapLibre GL JS v5` ve `@maplibre/maplibre-gl-leaflet` dış CDN üzerinden yüklenir.
- **Uydu altlığı yok:** OpenFreeMap yalnızca vektör harita stilleri sunar; yüksek çözünürlüklü uydu görüntüsü altlığı henüz eklenmemiştir.
- **Tek yangın kapsamı:** Arayüz şu an yalnızca Manavgat 2021 sabit sınırlarına (`FIRE_BOUNDS`) ve tek bir veri dizinine göre yapılandırılmıştır.

---

## Geliştirme yol haritası

### Arayüz iyileştirmeleri ve depo temizliği

- [ ] Analiz Paneli açıldığında sağ alttaki `OpenFreeMap © OpenMapTiles Data from OpenStreetMap` atfını sola kaydırarak kesilmeyi tamamen gidermek.
- [ ] `web/layers/`, `web/legend/`, `web/README.txt` artıklarını ve `gdal2tiles`'ın `tiles/` içinde bıraktığı yardımcı önizleme dosyalarını (`leaflet.html`, `mapml.mapml`, `openlayers.html`, `stacta.json`) temizlemek.
- [ ] Zaman serisi grafiğini gerçek tarih ölçeğine (`time` / sayısal `t_yil` ekseni) taşıyarak gözlem yoğunluğunu görsel olarak daha doğru yansıtmak.
- [ ] İsteğe bağlı uydu altlığı seçeneği eklemek (tokenlı Esri World Imagery veya kendi üretilmiş Sentinel-2 RGB WebP döşemeleri).
- [ ] Küçük ekranlarda (mobil) analiz paneli açma butonunun ve alt lejantın birbirini örtmeyeceği düzeni iyileştirmek.
- [ ] Tekil hücre/bölge bilgilerini görmek için hafif bir özet GeoJSON katmanı üzerinden tıklama popup'ları eklemek (veya COG/PMTiles ile piksel sorgulama).

### Analiz ve bilimsel görselleştirme

- [ ] `outputs/tables/` altındaki 11 ek tanı CSV'si (`curve_comparison.csv`, `prefire_baseline.csv`, `het_skill_curve.csv`, `het_reliability.csv`, `het_unburned.csv`, `het_scales.csv`, `het_model_year.csv`, `het_diagnostics.csv`, `het_h1_difference.csv`, `het_illumination_scales.csv`, `het_illumination_skill.csv`) için ayrı bir **Tanı / Doğrulama** sekmesi eklemek.
- [ ] `outputs/figures/` içindeki statik şekilleri (ör. `het_variogram.png`, `recovery_vs_baseline_vigor.png`) panel içinde açılabilir önizleme (modal) ile bağlamak.
- [ ] `toparlanma_100m` katmanında `het < −1` / `het > +1` uç noktalar için QGIS + uydu görüntüsü doğrulama örneklerini bu belgeye eklemek.
- [ ] Yöntem ve sınırlılıklar (su/bulut maskeleme, +1000 Sentinel-2 ofset düzeltmesi, saha doğrulama eksikliği) için panel içine kısa bir "Hakkında / Yöntem" sekmesi koymak.
- [ ] Ziyaretçilerin haritada incelenen istatistik özetlerini ve aktif katmanın renk tablosunu doğrudan CSV/PNG olarak indirebilmesini sağlamak.

### Yeni yangınlarla çoklu yangın desteği

- [ ] Proje yapısını tek yangın sabitlerinden kurtarıp merkezi bir yapılandırma dosyasına (`web/data/fires.json`: yangın adı, yıl, `bounds`, `tiles` yolları, CSV yolları, özet metrikler, `het` eşikleri) taşımak.
- [ ] Arayüze yangın seçici menü (dropdown) ekleyerek harita sınırlarını, WebP döşeme katmanlarını ve Analiz Paneli grafiklerini tek tıkla seçilen yangına göre güncellemek.
- [ ] 2021 **Marmaris** yangını çıktıları üretildiğinde döşemelerini ve özet CSV'lerini web arayüzüne entegre etmek.
- [ ] 2021 **Bodrum** yangını çıktıları üretildiğinde döşemelerini ve özet CSV'lerini web arayüzüne entegre etmek.
- [ ] 2021 **Köyceğiz** yangını çıktıları üretildiğinde döşemelerini ve özet CSV'lerini web arayüzüne entegre etmek.
- [ ] İleride eklenecek farklı yıl ve bölgelerdeki yangınlar için manuel GDAL komutları yerine parametreli bir üretim betiği (`scripts/5_export/build_web_tiles.py` veya `.sh`/`.bat`) hazırlamak.
- [ ] Her yangın için `siddet`/`het` renk ölçeklerinin tutarlı ve birbirleriyle kıyaslanabilir kalmasını sağlayan ortak renk standardı doğrulama adımı eklemek.
- [ ] Çoklu yangın modunda yangınlar arası karşılaştırma grafiği (ör. Manavgat vs. Marmaris vs. Bodrum vs. Köyceğiz için `RRI`, `R80P`, `T80` ve `Het` dağılımı) oluşturmak.
- [ ] Yangın adını URL hash/parametre yapısına (`?fire=manavgat-2021#11/36.90/31.46`) ekleyerek doğrudan belirli bir yangına bağlantı paylaşılabilir hâle getirmek.

### Altyapı ve ölçeklenebilirlik

- [ ] Yeni yangınlar eklendikçe her klasörde `3.000` dosya sınırını ve GitHub Pages `1 GB` limitini aşmamak için döşeme sayısını/boyutunu CI adımında otomatik denetlemek.
- [ ] Toplam döşeme boyutu büyürse `tiles/` klasörünü Git deposu dışına taşıyıp **PMTiles** veya harici nesne depolama (ör. Cloudflare R2 / S3) mimarisine geçmek.
- [ ] `Chart.js`, `MapLibre GL JS` ve `maplibre-gl-leaflet` dosyalarını `web/vendor/` altında yerel olarak barındırma seçeneğini değerlendirerek dış CDN kesintilerine karşı dayanıklılık sağlamak.
- [ ] Depoya `.gitattributes` (`*.csv text eol=lf`, `*.sh text eol=lf`) ekleyerek platformlar arası satır sonu uyarılarını ortadan kaldırmak.
- [ ] GitHub depo ana sayfasında **About → Website** alanına canlı URL'yi eklemek ve `README.md` içine kısa bir görsel önizleme + bu belgeye bağlantı bırakmak.