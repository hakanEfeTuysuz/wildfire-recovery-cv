# 🔥🌲 Uydu Görüntüleriyle Orman Yangını Sonrası Toparlanma Takibi

### Satellite-Based Post-Wildfire Vegetation Recovery Tracking — Manavgat and Marmaris 2021

2021 Manavgat ve Marmaris yangınlarında yanan ormanların sonraki beş yılda nasıl toparlandığını Sentinel-2 uydu görüntüleriyle inceleyen bir Python projesi. Projenin yeni önerisi **Het (Koşullu Toparlanma Sapması)** göstergesi: Het, her alanı kendisine benzeyen alanlarla karşılaştırır ve "bu alan benzerlerine göre beklenenden iyi mi, kötü mü toparlanıyor?" sorusuna cevap verir.

> Teknik ayrıntılar (yöntem adımları, bütün komutlar, testler, performans ölçümleri, bulguların tam hâli, düzeltilen hatalar) **[docs/AYRINTILAR.md](docs/AYRINTILAR.md)** dosyasındadır.
>
> 🗺️ **Canlı etkileşimli harita:** [hakanefetuysuz.github.io/wildfire-recovery-cv](https://hakanefetuysuz.github.io/wildfire-recovery-cv/)
>
> Haritanın kullanım kılavuzu, teknik ayrıntıları ve planlanan iyileştirmeleri **[docs/WEB_HARITASI.md](docs/WEB_HARITASI.md)** dosyasındadır.

## İçindekiler

- [Kısaca sonuçlar](#kısaca-sonuçlar)
- [Ne soruyoruz?](#ne-soruyoruz)
- [Nasıl çalışıyor?](#nasıl-çalışıyor)
- [Bulgular](#bulgular)
- [Etkileşimli web haritası](#etkileşimli-web-haritası)
- [Kurulum ve kullanım](#kurulum-ve-kullanım)
- [Proje yapısı](#proje-yapısı)
- [Sınırlılıklar ve sıradaki işler](#sınırlılıklar-ve-sıradaki-işler)
- [Kaynaklar](#kaynaklar)
- [Veri atfı ve lisans](#veri-atfı-ve-lisans)

---

## Kısaca sonuçlar

Aksi yazılmadıkça sayılar Manavgat'a ait; Marmaris'in sonuçları [ayrı bir bölümde](#marmaris).

- Yanan orman ve maki alanı yaklaşık **40.656 ha**. Bu, Gebze Teknik Üniversitesi'nin aynı yangın için bildirdiği 56.663 hektarın %72'si. Fark, tarım ve yerleşim alanlarını saymamamızdan kaynaklanıyor olabilir.
- Beş yıl sonra (2026) hiçbir yanık sınıfı yangın öncesi düzeye dönmedi. Yanmamış ormanda da görülen genel artış çıkarıldığında bitki örtüsü yangın öncesinin yalnızca **%38–46**'sında.
- Yangın öncesi düzeyin %80'ine dönüş (T80) bugünkü hız korunursa yangından yaklaşık **6,4–7,7 yıl** sonra gerçekleşecek.
- Bir alanın **bugün ne kadar yeşil olduğunu** en çok yangından önceki bitki örtüsü, **yangından beri ne kadar yeşerdiğini** ise yanık şiddeti açıklıyor.
- **Het** yangın şiddeti ve araziden neredeyse bağımsız (|r| ≤ 0,035) ve tutarlı: aynı yazın farklı günlerinde r = 0,91–0,93, 2025 ile 2026 arasında r = 0,88–0,91.
- **Marmaris:** Het, ikinci yangında da koşullardan neredeyse bağımsız (|r| ≤ 0,045) ve yıldan yıla tutarlı (r = 0,92–0,96).
- Sonuçlar iki yangına ait ve sahada doğrulanmadı. Het "buraya bakmaya değer" der, nedenini söylemez.

## Ne soruyoruz?

Büyük bir yangından sonra "orman geri geliyor mu?" sorusuna sahada cevap vermek zordur: alan çok geniştir ve değişim yıllar sürer. Uydu aynı yeri birkaç günde bir görüntülediği için bu süreci baştan sona izlemeye imkân verir.

Ama yalnızca "ne kadar yeşerdi?" diye bakmak yanıltıcı olabilir. Ağır yanan bir alan çok şey kaybettiği için çok şey kazanmış görünür; yangından önce sık orman olan bir yer de seyrek makilikten farklı toparlanır. Bu yüzden alanları **kendi benzerleriyle** karşılaştırıyoruz. Cevap aradığımız sorular:

1. Yangın ne kadar alanı, hangi şiddette etkiledi?
2. Toparlanmayı belirleyen yangının şiddeti mi, yoksa yangın öncesi bitki örtüsü ve arazi mi?
3. Bu koşullar hesaba katıldıktan sonra beklenenden iyi ya da kötü toparlanan alanlar var mı (Het)?
4. Alanların yangın öncesi duruma dönmesi ne kadar sürer?

## Nasıl çalışıyor?

Hazır bir veri seti kullanılmıyor. Bütün veriler **Microsoft Planetary Computer** üzerinden kodla çekiliyor:

| Veri                                     | Ne için                                                  |
| ---------------------------------------- | --------------------------------------------------------- |
| Sentinel-2 L2A görüntüleri (10–20 m) | Bitki örtüsü ölçümü (NBR), bulut ve gölge maskesi |
| ESA WorldCover 2020 (10 m)               | Yalnızca orman ve maki alanlarını seçmek              |
| Copernicus DEM (30 m)                    | Yükseklik, eğim ve yamaç yönü                        |

### Üç temel ölçü

**NBR: bitki örtüsü ne durumda?** Sağlıklı bitki yakın kızılötesi ışığı (NIR) güçlü yansıtır, kısa dalga kızılötesini (SWIR2) ise az yansıtır. Yanmış alanda durum tersine döner. NBR bu farkı tek sayıya indirir; yeşil ormanda yüksek, yanık alanda düşüktür:

```
NBR = (NIR − SWIR2) / (NIR + SWIR2)
```

**dNBR: ne kadar şiddetli yandı?** Yangın öncesi NBR'den yangın sonrası NBR çıkarılır. Fark büyüdükçe yangın şiddeti artar. Sınıflar USGS eşikleriyle belirlenir:

| dNBR           | Sınıf                    | Manavgat'taki alan |
| -------------- | -------------------------- | ------------------ |
| −0,10 – 0,10 | Yanmamış (kontrol grubu) | –                 |
| 0,10 – 0,27   | Düşük şiddet           | 9.190 ha           |
| 0,27 – 0,44   | Orta-düşük şiddet      | 9.748 ha           |
| 0,44 – 0,66   | Orta-yüksek şiddet       | 9.051 ha           |
| > 0,66         | Yüksek şiddet            | 12.666 ha          |

**Het: benzerlerine göre nasıl toparlanıyor?** Önce bir model, her alan için "bu koşullardaki bir yerin NBR'si bugün kaç olmalı?" sorusunu cevaplar. Koşullar yangın öncesi bitki örtüsü, yükseklik, eğim, yamaç yönü ve yanık şiddetidir. Sonra gerçek değerin bu beklentiden ne kadar saptığına bakılır:

```
Het = (gözlenen NBR − beklenen NBR) / σ        (σ: sapmaların tipik büyüklüğü)
```

- **Het > 0:** alan, benzerlerinden iyi toparlanıyor.
- **Het ≈ 0:** beklendiği gibi toparlanıyor.
- **Het < 0:** benzerlerinin gerisinde.

*Örnek (sayılar temsilîdir):* Benzer koşullardaki alanlarda beklenen NBR 0,20 ve σ 0,08 olsun. NBR'si 0,10 olan bir alanın Het değeri (0,10 − 0,20) / 0,08 = −1,25 çıkar; yani alan belirgin biçimde geridedir ve sahada incelenmeye değer.

### Adımlar

1. **Yanık şiddeti.** 20 Temmuz 2021 (önce) ve 14 Ağustos 2021 (sonra) görüntülerinden dNBR hesaplanır. Bulut, gölge ve su pikselleri ile tarım ve yerleşim alanları çıkarılır.
2. **Zaman serisi.** 2022–2026 yazlarının görüntüleriyle her şiddet sınıfının NBR'si izlenir. Yanmamış orman **kontrol grubu** olarak kullanılır: yağışlı bir yılda her yer yeşerir, bunu yangın sonrası toparlanma sanmamak için yanmamış ormandaki değişim yanık alanlardan çıkarılır.
3. **Toparlanma süresi ve göstergeler.** Literatürdeki göstergeler hesaplanır (aşağıdaki tablo). Yangın öncesi düzey için iki referans karşılaştırılır: 20.07.2021 görüntüsü ve 2018–2020 yazlarının medyanı.
4. **Toparlanmanın nedenleri.** 2026 NBR'si yangın öncesi bitki örtüsü, şiddet ve araziyle tahmin edilir (doğrusal regresyon ve Random Forest). Böylece hangi etkenin daha önemli olduğu görülür.
5. **Het.** Beklenen NBR, *mekânsal blok çapraz doğrulama* ile tahmin edilir: harita bloklara bölünür, bir blok tahmin edilirken o blok ve komşuları eğitimde kullanılmaz. Böylece model cevabı yandaki pikselden kopyalayamaz. Het'in güvenilirliği ayrıca birçok testle sınanır.
6. **Çıktılar.** Tablolar, grafikler ve QGIS'te açılabilen bir GeoPackage dosyası üretilir.

| Gösterge | Neyi söyler?                                                                       |
| --------- | ----------------------------------------------------------------------------------- |
| RdNBR     | Yanık şiddeti, yangın öncesi bitki örtüsüne göre ölçeklenmiş hâliyle    |
| RRI       | Yangında kaybedilen NBR'nin ne kadarı geri geldi?                                 |
| R80P      | Yangın öncesi düzeyin %80'ine ne kadar yaklaşıldı? (1 ve üstü: ulaşıldı) |
| YrYr      | İlk beş yılda NBR yılda ortalama ne kadar arttı?                               |
| T80       | Yangın öncesi düzeyin %80'ine dönmek kaç yıl sürer?                          |

## Bulgular

### Toparlanma seyri

Her yıl Ağustos görüntülerinde şiddet sınıflarının ortalama NBR'si:

|                            | Yanmamış (kontrol) | Düşük | Orta-düşük | Orta-yüksek | Yüksek |
| -------------------------- | -------------------- | -------- | ------------- | ------------ | ------- |
| Yangın öncesi (07/2021)  | 0,292                | 0,288    | 0,316         | 0,337        | 0,440   |
| Yangın sonrası (08/2021) | 0,313                | 0,099    | −0,035       | −0,207      | −0,424 |
| 2022                       | 0,320                | 0,067    | 0,004         | −0,016      | −0,032 |
| 2023                       | 0,322                | 0,094    | 0,077         | 0,099        | 0,137   |
| 2024                       | 0,317                | 0,090    | 0,082         | 0,108        | 0,154   |
| 2025                       | 0,334                | 0,124    | 0,125         | 0,151        | 0,202   |
| 2026                       | 0,356                | 0,178    | 0,183         | 0,213        | 0,265   |

- 2026'da yanık sınıfları yangın öncesi düzeyin %58–63'ünde.
- Yanmamış orman da bu sürede 0,292'den 0,356'ya çıktı. Bu artış yangınla ilgisiz; yıllar arası iklim ya da görüntü tarihi farkından kaynaklanıyor olabilir. Bu artış çıkarılınca yanık alanlar yangın öncesinin yalnızca %38–46'sında.
- Bitki örtüsü her yıl yaklaşık +0,03–0,05 NBR artıyor. Bu hızla yangın öncesi düzeye dönüş en az 8–9 yıl sürer.
- Seriye iki farklı eğri uydurduk (doygunluk ve S biçimli lojistik eğri). İkisi de güvenilir bir toparlanma süresi vermedi; beş yıllık veri bunun için henüz kısa.

### Toparlanma göstergeleri

2026 itibarıyla sınıf ortalamaları; son sütun ise tek tek piksellerin payı:

| Şiddet       | R80P (≥ 1: %80'e dönüldü) | T80 (tahmini)  | %80'e dönen alan |
| ------------- | ----------------------------- | -------------- | ----------------- |
| Düşük      | 0,72–0,77                    | ~6,7–7,3 yıl | %33–36           |
| Orta-düşük | 0,66–0,72                    | ~6,8–7,4 yıl | %26–29           |
| Orta-yüksek  | 0,71–0,79                    | ~6,4–7,1 yıl | %27–33           |
| Yüksek       | 0,69–0,75                    | ~7,0–7,7 yıl | %18–23           |

Örneğin yüksek şiddetli alanlar ortalamada yangın öncesi düzeyin %80'ine henüz ulaşmadı; bugünkü hız sürerse bu, yangından yaklaşık 7–7,7 yıl sonra olacak. Yine de bu alanların beşte biri kadarı şimdiden o düzeye geldi. Süreler kontrol düzeltmesi yapılmamış seriye dayandığı için alt sınır sayılmalıdır.

Aralıklardaki iki değer iki referanstan geliyor: 2018–2020 yaz medyanı ve 20.07.2021 görüntüsü. 2021 görüntüsündeki NBR üç yıllık medyandan biraz düşük, bu yüzden toparlanmayı daha ileride gösteriyor.

### Toparlanmanın nedenleri

Mekânsal blok doğrulamayla koşullar, bugünkü (2026) NBR düzeyindeki farkların yaklaşık üçte birini açıklıyor (R² = 0,29 doğrusal, 0,30 Random Forest). En önemli değişkenler yangın öncesi bitki örtüsü (0,69) ve yükseklik (0,19). Pikselleri rastgele ayırınca R² 0,34 ve 0,41 çıkıyor, ama bu yanıltıcı: yan yana pikseller birbirine çok benzediği için model kendini olduğundan başarılı gösteriyor.

"Şiddet mi, yangın öncesi durum mu?" sorusunun cevabı neyi ölçtüğümüze bağlı (R², 1 km bloklar, doğrusal model):

| Tahmin edilen                  | Yalnızca şiddet | Yangın öncesi bitki örtüsü + arazi |
| ------------------------------ | ----------------- | --------------------------------------- |
| 2026 NBR düzeyi               | 0,08              | **0,32**                          |
| 2021'den bu yana NBR artışı | **0,79**    | 0,14                                    |

İkinci satırdaki yüksek değerin bir bölümü hesaptan geliyor: hem şiddet hem artış, yangın sonrası NBR'yi içeriyor.

Bugünkü düzeyde geriye kalan yaklaşık üçte ikiyi eldeki değişkenler açıklamıyor. Toprak, mikro iklim ve ağaçlandırma gibi etkenler burada rol oynuyor olabilir. Het tam da bu açıklanamayan kısmı haritalıyor.

### Het

- Ham toparlanma büyük ölçüde yanık şiddetine bağlı (r = 0,89). Het ise koşullardan neredeyse bağımsız (|r| ≤ 0,035). Bu beklenen bir sonuç, çünkü Het koşulların etkisi çıkarılarak hesaplanıyor.
- Aynı yazın farklı günlerinde hesaplanan Het değerleri birbirine çok yakın (r = 0,91–0,93). Yani ölçüm gürültüsünden ibaret değil.
- **Ardışık yıllar:** 2025 ve 2026 haritaları birbirine benziyor (r = 0,88–0,91). 2025'te geride kalan 100 m'lik hücrelerin %73'ü 2026'da da geride; rastgele olsaydı bu oran %10 olurdu.
- **Yanmamış alan:** Beklenen değerden sapma, yanmış alanda yanmamış alana göre %18–24 daha geniş.
- **Model seçimi:** Het'i ağaç modeli yerine doğrusal modelle hesaplayınca harita çok benzer çıkıyor (r = 0,91–0,92). Doğrusal model uzak bölgelere daha iyi taşındığı için sonraki yangınlarda onu kullanmayı planlıyoruz. 5 km'lik bloklarda ise hiçbir model iyi tahmin yapamıyor (R² < 0).
- Alanların %10'u benzerlerine göre belirgin biçimde geride (Het < −1), %11'i belirgin biçimde iyi (Het > +1). Bunlar 100 m'lik hücreler üzerinden hesaplandı.

### Marmaris

Aynı yöntemi 2021 Marmaris yangınına da uyguladık. Orada **8.469 ha** orman ve maki yandı.

| | Manavgat | Marmaris |
| --- | --- | --- |
| Yanan orman ve maki alanı | 40.656 ha | 8.469 ha |
| 2026 NBR'si, yangın öncesine göre | %58–63 | %54–73 |
| Aynı oran, yanmamış ormandaki değişim çıkarılınca | %38–46 | %46–65 |
| Beklenen NBR modelinin R²'si (1 km blok) | 0,31 | 0,47 |
| Het'in koşullarla en büyük korelasyonu | 0,035 | 0,045 |
| Het, aynı yazın farklı günleri (r) | 0,91–0,93 | 0,96–0,99 |
| Het, 2025 ile 2026 (r) | 0,88–0,91 | 0,92–0,96 |
| Sapma, yanmamış alana göre | %18–24 daha geniş | %41–49 daha geniş |

- "Şiddet mi, yangın öncesi durum mu?" sorusunun cevabı burada da aynı: bugünkü düzeyi yangın öncesi durum ve arazi, NBR artışını şiddet daha iyi açıklıyor.
- **2022 yangını:** Marmaris'te yanmamış saydığımız alanın bir bölümü Haziran 2022'de Bördübet yangınında yandı. Bu bölgeyi (5.725 ha, sınırın çevresindeki pay dahil) kontrol grubundan çıkardık; çıkarmasaydık toparlanma olduğundan iyi görünecekti. Yanmış alanın pikselleri ve Het bundan etkilenmiyor.
- Her yangının modeli kendi verisiyle kuruldu. Bir yangında kurulan modelin ötekinde işe yarayıp yaramadığını henüz denemedik.

### Görseller

|                                                                                                                         |                                                                                                          |
| ----------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| ![dNBR](outputs/manavgat/figures/dnbr_preview.png)<br>dNBR haritası: yangının etkisi                                              | ![Şiddet](outputs/manavgat/figures/severity_classified.png)<br>Yanık şiddeti sınıfları                          |
| ![Zaman serisi](outputs/manavgat/figures/recovery_timeseries.png)<br>Sınıfların yıllık NBR seyri                                | ![Toparlanma eğrileri](outputs/manavgat/figures/recovery_curves.png)<br>Yoğun seriye uydurulan toparlanma eğrileri |
| ![Sürücüler](outputs/manavgat/figures/recovery_vs_baseline_vigor.png)<br>Yangın öncesi bitki örtüsü ile toparlanma ilişkisi | ![Het haritası](outputs/manavgat/figures/het_map.png)<br>Het haritası: beklenenden iyi ve geride kalan alanlar      |

> **Önemli düzeltme:** Sentinel-2 görüntülerine 2022'den itibaren +1000 değer kayması (ofset) eklendi. İlk sürümümüz bunu düzeltmediği için 2022 sonrası NBR değerleri %30–45 düşük çıkıyordu. Bütün sonuçlar düzeltilmiş kodla yeniden üretildi; ayrıntısı [docs/AYRINTILAR.md](docs/AYRINTILAR.md) içinde.

## Etkileşimli web haritası

Sonuçlar kurulum gerektirmeden tarayıcıda incelenebilir: **[hakanefetuysuz.github.io/wildfire-recovery-cv/](https://hakanefetuysuz.github.io/wildfire-recovery-cv/)**

- **Katmanlar:** `Yanma Şiddeti (30 m)` (45.324 poligon, sınıf `3–6`) ve `Toparlanma — Het (100 m)` (`< −1` geride, `−1..+1` beklendiği gibi, `> +1` beklenenden iyi) arasında radyo düğmesiyle geçiş yapılır.
- **Araçlar:** Aktif katmana göre değişen lejant, senkron saydamlık kaydırıcısı, yangın alanına dönüş (`⌂`), ölçüm aracı, metrik ölçek çubuğu ve canlı koordinat göstergesi.
- **Analiz paneli (`Chart.js v4`):** `web/data/` altındaki 5 CSV dosyasından (~27,7 KB) tarayıcıda beslenir:
  - *Zaman Serisi:* 2021–2026 ortalama NBR seyri (`recovery_timeseries_dense.csv`, 75 tarih) ve doğrusal toparlanma süresi (`recovery_time.csv`).
  - *Metrikler:* Ham ve kontrol düzeltmeli `RRI`, `R80P`, `YrYr` ve `T80` (`recovery_metrics.csv`).
  - *Het & H1:* Koşul bağımlılığı (`het_comparison.csv`) ve H1 testi `R²` sonuçları (`het_h1_test.csv`).

Ham vektör JS çıktısı (~8,96 MB) tarayıcıda tek seferde ayrıştırıldığı için ağır kalıyordu. Bunun yerine `manavgat_2021.gpkg` (`EPSG:32636`) kaynağından GDAL `3.13.3` (`gdal_rasterize` → `gdaldem color-relief` → `gdalwarp` → `gdal2tiles --xyz -z 9-14 --exclude --tiledriver=WEBP --webp-quality=85`) ile toplam **~6,40 MB** boyutunda **WebP XYZ döşemeleri** üretildi. Altlık olarak anahtarsız **OpenFreeMap (`Positron`)** vektör karoları, UMD uyumluluğu nedeniyle **MapLibre GL JS v5** ve **`@maplibre/maplibre-gl-leaflet@0.1.4`** üzerinden Leaflet'e bağlanmıştır.

Haritayı yerelde açmak için (doğrudan `index.html`'e tıklamak yerine HTTP sunucusu gerekir):

```bash
cd web
python -m http.server 8000   # http://localhost:8000
```

## Kurulum ve kullanım

Python 3.10+ gerekir. Veriler için API anahtarı gerekmez, internet bağlantısı yeterli.

```bash
git clone https://github.com/hakanEfeTuysuz/wildfire-recovery-cv.git
cd wildfire-recovery-cv
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Ana analizi sırayla çalıştırmak için:

```bash
wildfire manavgat                                # bütün adımlar
wildfire marmaris --skip build_dense_timeseries  # en uzun adımı atlayarak
wildfire manavgat --from het_method              # belli bir adımdan başlayarak
wildfire marmaris --only recovery_metrics        # yalnızca bir adım
```

Önce yangının adı yazılır: `manavgat` ya da `marmaris`. Yangınların tarihleri ve sınırları `src/wildfire/events.py` içindedir. `python scripts/run_pipeline.py manavgat ...` biçimi de çalışır.

> **Depoyu daha önce indirdiyseniz:** `wildfire` komutu için `pip install -r requirements.txt` satırını yeniden çalıştırın. Eski ara dosyaları tekrar indirmemek için `data/interim/` içindekileri `data/interim/manavgat/` klasörüne taşıyın.

| Aşama             | Klasör                   | Ne üretir?                                                                |
| ------------------ | ------------------------- | -------------------------------------------------------------------------- |
| 1. Şiddet         | `scripts/1_severity/`   | dNBR haritası, şiddet sınıfları ve yanan alan                         |
| 2. Zaman serisi    | `scripts/2_timeseries/` | Yıllık ve yoğun NBR serileri, 2018–2020 referansı, toparlanma süresi |
| 3. Nedenler        | `scripts/3_drivers/`    | Tahmin modelleri, literatür göstergeleri                                 |
| 4. Het             | `scripts/4_het/`        | Het haritası ve güvenilirlik testleri                                    |
| 5. Dışa aktarım | `scripts/5_export/`     | `outputs/<yangın>/gis/` (GeoPackage)                                      |

İlk çalıştırmada aşamalar sırayla gitmelidir, çünkü sonraki adımlar öncekilerin ürettiği dosyaları kullanır.

Dört ek analiz ana akışın içinde değildir; ana analiz bittikten sonra `--extras` ile çalıştırılır:

```bash
wildfire manavgat --extras                       # dört ek analizin hepsi
wildfire marmaris --only het_h1_test             # yalnızca biri
```

| Ek analiz          | Ne yapar?                                                    |
| ------------------ | ------------------------------------------------------------ |
| `compare_curves` | Doygunluk ve lojistik eğriyi karşılaştırır                   |
| `het_h1_test`    | Şiddet mi, yangın öncesi durum mu daha belirleyici, sınar     |
| `het_model_year` | Doğrusal modeli ve 2025–2026 haritalarını karşılaştırır       |
| `het_unburned`   | Yanmamış alanla karşılaştırır (görüntü indirir)               |

Ana analizin her adımının çıktısı `outputs/<yangın>/logs/` klasörüne, süre ve bellek ölçümleri `outputs/<yangın>/tables/performance.csv` dosyasına yazılır. Yoğun zaman serisi hariç ana analiz yaklaşık 1–1,5 saat sürer; sürenin önemli kısmı görüntü indirmeye gider. Yoğun seri tek başına 2–3 saat ekler, ama kesilirse kaldığı yerden devam eder. 8 GB bellek yeterli olmalıdır.

Testler ağ gerektirmez ve birkaç saniyede biter:

```bash
pip install -r requirements-dev.txt
pytest
```

## Proje yapısı

```
wildfire-recovery-cv/
├── src/wildfire/      # Ortak kod: görüntü okuma, şiddet sınıfları, Het, toparlanma eğrisi, göstergeler
├── scripts/           # Analiz adımları (1 şiddet → 2 zaman serisi → 3 nedenler → 4 Het → 5 dışa aktarım)
├── tests/             # Birim testleri
├── docs/              # Ayrıntılar, web haritası belgesi ve şemalar (mimari, veri akışı, UML)
├── outputs/           # Yangın başına bir klasör (manavgat/, marmaris/): figures/ (grafikler), tables/ (CSV), logs/ (kayıtlar), gis/ (GeoPackage; depoda değil, kodla üretilir)
├── data/interim/      # Büyük ara dosyalar (depoda değil, kodla yeniden üretilir)
├── .github/workflows/ # deploy-webmap.yml (web/ klasörünü GitHub Pages'e yayınlar)
├── ramps/             # Harita renk tabloları (siddet.txt, het.txt)
└── web/               # Canlı harita: index.html, custom_code/, data/ (5 CSV), tiles/ (WebP), css/, js/, webfonts/
```

Her betiğin ne yaptığı ve hangi dosyayı ürettiği [docs/AYRINTILAR.md](docs/AYRINTILAR.md) içinde.

## Sınırlılıklar ve sıradaki işler

**Sınırlılıklar**

- Yalnızca iki yangın inceleniyor ve ikisi de aynı yaza ait; sonuçların başka yıllarda ve bölgelerde geçerli olup olmadığını bilmiyoruz.
- NBR dolaylı bir ölçü: ağaç türünü ya da biyokütleyi doğrudan ölçmüyor. Hızlı yeşeren çalılık, orman geri gelmeden NBR'yi yükseltebilir.
- Ağaçlandırma, toprak ve mikro iklim gibi önemli etkenler modelde yok.
- Sahada ya da bağımsız bir veriyle doğrulama yapılmadı.

**Sıradaki işler**

- [X] Yöntemi Marmaris yangınına uygulamak.
- [ ] Bir yangında kurulan modeli ötekinde denemek.
- [ ] Bodrum ve Köyceğiz yangınlarını eklemek.
- [X] Sonuçları tarayıcıda gösteren etkileşimli harita (tamamlandı).
- [X] Yangını komut satırından seçebilmek (`wildfire marmaris`).
- [ ] Marmaris'i web haritasına eklemek.

## Kaynaklar

- Gebze Teknik Üniversitesi, Harita Mühendisliği Bölümü (12 Ağustos 2021). Akdeniz ve Ege'deki orman yangınlarının etkilediği alanlar (kurum açıklaması, aktaran: [bianet](https://bianet.org/haber/yanan-alanlarin-buyuklugu-istanbul-un-yuzde-15-ine-esit-248654)).
- Key, C. H., & Benson, N. C. (2006). *Landscape Assessment (LA): Sampling and Analysis Methods.* USDA Forest Service, RMRS-GTR-164-CD.
- Miller, J. D., & Thode, A. E. (2007). Quantifying burn severity in a heterogeneous landscape with a relative version of the delta Normalized Burn Ratio (dNBR). *Remote Sensing of Environment*, 109(1), 66–80.
- Kennedy, R. E. et al. (2012). Spatial and temporal patterns of forest disturbance and regrowth within the area of the Northwest Forest Plan. *Remote Sensing of Environment*, 122, 117–133.
- Frazier, R. J. et al. (2018). Analyzing spatial and temporal variability in short-term rates of post-fire vegetation return from Landsat time series. *Remote Sensing of Environment*, 205, 32–45.
- Roberts, D. R. et al. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography*, 40(8).
- ESA (2022). *Sentinel-2 Processing Baseline 04.00 — introduction of BOA_ADD_OFFSET.*

## Veri atfı ve lisans

Copernicus Sentinel verisi içerir (Microsoft Planetary Computer üzerinden işlenmiştir). ESA WorldCover © ESA WorldCover project ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Copernicus DEM © DLR/Airbus.

Web haritası altlığı: OpenFreeMap © OpenMapTiles, Data from OpenStreetMap. Görselleştirme: QGIS / qgis2web, Leaflet, MapLibre GL, Chart.js.

Kod MIT lisansı ile sunulmaktadır.
