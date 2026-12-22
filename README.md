# 🔥🌲 Uydu Görüntüleriyle Orman Yangını Sonrası Toparlanma Takibi
### Satellite-Based Post-Wildfire Vegetation Recovery Tracking — Manavgat 2021

2021 Manavgat yangınında yanan ormanların sonraki beş yılda nasıl toparlandığını Sentinel-2 uydu görüntüleriyle inceleyen bir Python projesi. Projenin yeni önerisi **Het (Koşullu Toparlanma Sapması)** göstergesi: Het, her alanı kendisine benzeyen alanlarla karşılaştırır ve "bu alan benzerlerine göre beklenenden iyi mi, kötü mü toparlanıyor?" sorusuna cevap verir.

> Teknik ayrıntılar (yöntem adımları, bütün komutlar, testler, performans ölçümleri, bulguların tam hâli, düzeltilen hatalar) **[docs/AYRINTILAR.md](docs/AYRINTILAR.md)** dosyasındadır.

## İçindekiler

- [Kısaca sonuçlar](#kısaca-sonuçlar)
- [Ne soruyoruz?](#ne-soruyoruz)
- [Nasıl çalışıyor?](#nasıl-çalışıyor)
- [Bulgular](#bulgular)
- [Kurulum ve kullanım](#kurulum-ve-kullanım)
- [Proje yapısı](#proje-yapısı)
- [Sınırlılıklar ve sıradaki işler](#sınırlılıklar-ve-sıradaki-işler)
- [Kaynaklar](#kaynaklar)

---

## Kısaca sonuçlar

- Yanan orman ve maki alanı yaklaşık **40.656 ha**. Bu, resmî rakamın (56.663 ha) %72'si; tarım ve yerleşim alanlarını saymadığımız için daha düşük.
- Beş yıl sonra (2026) hiçbir yanık sınıfı yangın öncesi düzeye dönmedi. Bölge genelindeki iklim etkisi çıkarıldığında bitki örtüsü yangın öncesinin yalnızca **%38–46**'sında.
- Yangın öncesi düzeyin %80'ine dönüş (T80) bugünkü hızla yaklaşık **6,4–7,7 yıl** sürüyor.
- Toparlanmayı en çok belirleyen şey, yangından önce orada ne kadar yoğun bitki örtüsü olduğu.
- **Het** yangın şiddeti ve araziden bağımsız (|r| ≤ 0,035) ve tekrarlanabilir (aynı yazın farklı günlerinde r = 0,91–0,93). Yani gerçekten "beklenenden farklı" toparlanan alanları gösteriyor.

## Ne soruyoruz?

Büyük bir yangından sonra "orman geri geliyor mu?" sorusuna sahada cevap vermek zordur: alan çok geniştir ve değişim yıllar sürer. Uydu aynı yeri birkaç günde bir görüntülediği için bu süreci baştan sona izlemeye imkân verir.

Ama yalnızca "ne kadar yeşerdi?" diye bakmak yanıltıcı olabilir. Ağır yanan bir alan çok şey kaybettiği için çok şey kazanmış görünür; yangından önce sık orman olan bir yer de seyrek makilikten farklı toparlanır. Bu yüzden alanları **kendi benzerleriyle** karşılaştırıyoruz. Cevap aradığımız sorular:

1. Yangın ne kadar alanı, hangi şiddette etkiledi?
2. Toparlanmayı belirleyen yangının şiddeti mi, yoksa yangın öncesi bitki örtüsü ve arazi mi?
3. Bu koşullar hesaba katıldıktan sonra beklenenden iyi ya da kötü toparlanan alanlar var mı (Het)?
4. Alanların yangın öncesi duruma dönmesi ne kadar sürer?

## Nasıl çalışıyor?

Hazır bir veri seti kullanılmıyor. Bütün veriler **Microsoft Planetary Computer** üzerinden kodla çekiliyor:

| Veri | Ne için |
|---|---|
| Sentinel-2 L2A görüntüleri (10–20 m) | Bitki örtüsü ölçümü (NBR), bulut ve gölge maskesi |
| ESA WorldCover 2020 (10 m) | Yalnızca orman ve maki alanlarını seçmek |
| Copernicus DEM (30 m) | Yükseklik, eğim ve yamaç yönü |

### Üç temel ölçü

**NBR: bitki örtüsü ne durumda?** Sağlıklı bitki yakın kızılötesi ışığı (NIR) güçlü yansıtır, kısa dalga kızılötesini (SWIR2) ise az yansıtır. Yanmış alanda durum tersine döner. NBR bu farkı tek sayıya indirir; yeşil ormanda yüksek, yanık alanda düşüktür:

```
NBR = (NIR − SWIR2) / (NIR + SWIR2)
```

**dNBR: ne kadar şiddetli yandı?** Yangın öncesi NBR'den yangın sonrası NBR çıkarılır. Fark büyüdükçe yangın şiddeti artar. Sınıflar USGS eşikleriyle belirlenir:

| dNBR | Sınıf | Manavgat'taki alan |
|---|---|---|
| −0,10 – 0,10 | Yanmamış (kontrol grubu) | – |
| 0,10 – 0,27 | Düşük şiddet | 9.190 ha |
| 0,27 – 0,44 | Orta-düşük şiddet | 9.748 ha |
| 0,44 – 0,66 | Orta-yüksek şiddet | 9.051 ha |
| > 0,66 | Yüksek şiddet | 12.666 ha |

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

| Gösterge | Neyi söyler? |
|---|---|
| RdNBR | Yanık şiddeti, yangın öncesi bitki örtüsüne göre ölçeklenmiş hâliyle |
| RRI | Yangında kaybedilen NBR'nin ne kadarı geri geldi? |
| R80P | Yangın öncesi düzeyin %80'ine ne kadar yaklaşıldı? (1 ve üstü: ulaşıldı) |
| YrYr | İlk beş yılda NBR yılda ortalama ne kadar arttı? |
| T80 | Yangın öncesi düzeyin %80'ine dönmek kaç yıl sürer? |

## Bulgular

### Toparlanma seyri

Her yıl Ağustos görüntülerinde şiddet sınıflarının ortalama NBR'si:

| | Yanmamış (kontrol) | Düşük | Orta-düşük | Orta-yüksek | Yüksek |
|---|---|---|---|---|---|
| Yangın öncesi (07/2021) | 0,292 | 0,288 | 0,316 | 0,337 | 0,440 |
| Yangın sonrası (08/2021) | 0,313 | 0,099 | −0,035 | −0,207 | −0,424 |
| 2022 | 0,320 | 0,067 | 0,004 | −0,016 | −0,032 |
| 2023 | 0,322 | 0,094 | 0,077 | 0,099 | 0,137 |
| 2024 | 0,317 | 0,090 | 0,082 | 0,108 | 0,154 |
| 2025 | 0,334 | 0,124 | 0,125 | 0,151 | 0,202 |
| 2026 | 0,356 | 0,178 | 0,183 | 0,213 | 0,265 |

- 2026'da yanık sınıfları yangın öncesi düzeyin %58–63'ünde.
- Yanmamış orman da bu sürede 0,292'den 0,356'ya çıktı. Bu artış yangınla ilgisiz; yıllar arası iklim ve görüntü tarihi farkından geliyor. Bu etki çıkarılınca yanık alanlar yangın öncesinin yalnızca %38–46'sında.
- Bitki örtüsü her yıl yaklaşık +0,03–0,05 NBR artıyor. Bu hızla yangın öncesi düzeye dönüş en az 8–9 yıl sürer. Daha önce bulduğumuz "toparlanma yangın öncesinin altında duruyor" sonucu veriyle desteklenmiyor.

### Toparlanma göstergeleri

2026 itibarıyla sınıf ortalamaları; son sütun ise tek tek piksellerin payı:

| Şiddet | R80P (≥ 1: %80'e dönüldü) | T80 (tahmini) | %80'e dönen alan |
|---|---|---|---|
| Düşük | 0,72–0,77 | ~6,7–7,3 yıl | %33–36 |
| Orta-düşük | 0,66–0,72 | ~6,8–7,4 yıl | %26–29 |
| Orta-yüksek | 0,71–0,79 | ~6,4–7,1 yıl | %27–33 |
| Yüksek | 0,69–0,75 | ~7,0–7,7 yıl | %18–23 |

Örneğin yüksek şiddetli alanlar ortalamada yangın öncesi düzeyin %80'ine henüz ulaşmadı; bugünkü hız sürerse bu, yangından yaklaşık 7–7,7 yıl sonra olacak. Yine de bu alanların beşte biri kadarı şimdiden o düzeye geldi. Süreler kontrol düzeltmesi yapılmamış seriye dayandığı için alt sınır sayılmalıdır.

Aralıklardaki iki değer iki referanstan geliyor: 2018–2020 yaz medyanı ve 20.07.2021 görüntüsü. 2021 görüntüsü kurak bir yazdan, bu yüzden yangın öncesi düzeyi biraz düşük gösteriyor ve toparlanmayı olduğundan iyi gösteriyor.

### Toparlanmanın nedenleri

Mekânsal blok doğrulamayla koşullar toparlanmadaki farkların yaklaşık üçte birini açıklıyor (R² = 0,29 doğrusal, 0,30 Random Forest). En önemli değişkenler yangın öncesi bitki örtüsü (0,69) ve yükseklik (0,19). Pikselleri rastgele ayırınca R² 0,34 ve 0,41 çıkıyor, ama bu yanıltıcı: yan yana pikseller birbirine çok benzediği için model kendini olduğundan başarılı gösteriyor.

Geriye kalan yaklaşık üçte ikiyi eldeki değişkenler açıklamıyor. Toprak, mikro iklim ve ağaçlandırma gibi etkenler burada rol oynuyor olabilir. Het tam da bu açıklanamayan kısmı haritalıyor.

### Het

- Ham toparlanma büyük ölçüde yanık şiddetine bağlı (r = 0,89). Het ise bütün koşullardan bağımsız (|r| ≤ 0,035).
- Aynı yazın farklı günlerinde hesaplanan Het değerleri birbirine çok yakın (r = 0,91–0,93). Yani Het gürültü değil, gerçek bir farkı ölçüyor.
- Alanların %10'u benzerlerine göre belirgin biçimde geride (Het < −1), %11'i belirgin biçimde iyi (Het > +1). Bunlar 100 m'lik hücreler üzerinden hesaplandı.

### Görseller

| | |
|---|---|
| ![dNBR](outputs/figures/dnbr_preview.png)<br>dNBR haritası: yangının etkisi | ![Şiddet](outputs/figures/severity_classified.png)<br>Yanık şiddeti sınıfları |
| ![Zaman serisi](outputs/figures/recovery_timeseries.png)<br>Sınıfların yıllık NBR seyri | ![Toparlanma eğrileri](outputs/figures/recovery_curves.png)<br>Yoğun seriye uydurulan toparlanma eğrileri |
| ![Sürücüler](outputs/figures/recovery_vs_baseline_vigor.png)<br>Yangın öncesi bitki örtüsü ile toparlanma ilişkisi | ![Het haritası](outputs/figures/het_map.png)<br>Het haritası: beklenenden iyi ve geride kalan alanlar |

> **Önemli düzeltme:** Sentinel-2 görüntülerine 2022'den itibaren +1000 değer kayması (ofset) eklendi. İlk sürümümüz bunu düzeltmediği için 2022 sonrası NBR değerleri %30–45 düşük çıkıyordu. Bütün sonuçlar düzeltilmiş kodla yeniden üretildi; ayrıntısı [docs/AYRINTILAR.md](docs/AYRINTILAR.md) içinde.

## Kurulum ve kullanım

Python 3.10+ gerekir. Veriler için API anahtarı gerekmez, internet bağlantısı yeterli.

```bash
git clone https://github.com/hakanEfeTuysuz/wildfire-recovery-cv.git
cd wildfire-recovery-cv
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Bütün analizi sırayla çalıştırmak için:

```bash
python scripts/run_pipeline.py                              # bütün adımlar
python scripts/run_pipeline.py --skip build_dense_timeseries  # en uzun adımı atlayarak
python scripts/run_pipeline.py --from het_method            # belli bir adımdan başlayarak
python scripts/run_pipeline.py --only recovery_metrics      # yalnızca bir adım
```

| Aşama | Klasör | Ne üretir? |
|---|---|---|
| 1. Şiddet | `scripts/1_severity/` | dNBR haritası, şiddet sınıfları ve yanan alan |
| 2. Zaman serisi | `scripts/2_timeseries/` | Yıllık ve yoğun NBR serileri, 2018–2020 referansı, toparlanma süresi |
| 3. Nedenler | `scripts/3_drivers/` | Tahmin modelleri, literatür göstergeleri |
| 4. Het | `scripts/4_het/` | Het haritası ve güvenilirlik testleri |
| 5. Dışa aktarım | `scripts/5_export/` | `outputs/gis/manavgat_2021.gpkg` |

İlk çalıştırmada aşamalar sırayla gitmelidir, çünkü sonraki adımlar öncekilerin ürettiği dosyaları kullanır.

Her adımın çıktısı `outputs/logs/` klasörüne, süre ve bellek ölçümleri `outputs/tables/performance.csv` dosyasına yazılır. Yoğun zaman serisi hariç bütün analiz yaklaşık 1–1,5 saat sürer; sürenin önemli kısmı görüntü indirmeye gider. Yoğun seri tek başına 2–3 saat ekler, ama kesilirse kaldığı yerden devam eder. 8 GB bellek yeterli olmalıdır.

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
├── docs/              # Ayrıntılar ve şemalar (mimari, veri akışı, UML)
├── outputs/           # Sonuçlar: figures/ (grafikler), tables/ (CSV), logs/ (kayıtlar), gis/ (GeoPackage)
└── data/interim/      # Büyük ara dosyalar (depoda değil, kodla yeniden üretilir)
```

Her betiğin ne yaptığı ve hangi dosyayı ürettiği [docs/AYRINTILAR.md](docs/AYRINTILAR.md) içinde.

## Sınırlılıklar ve sıradaki işler

**Sınırlılıklar**
- Şimdilik tek bir yangın inceleniyor; sonuçların başka yangınlarda geçerli olup olmadığını bilmiyoruz.
- NBR dolaylı bir ölçü: ağaç türünü ya da biyokütleyi doğrudan ölçmüyor. Hızlı yeşeren çalılık, orman geri gelmeden NBR'yi yükseltebilir.
- Ağaçlandırma, toprak ve mikro iklim gibi önemli etkenler modelde yok.
- Sahada ya da bağımsız bir veriyle doğrulama yapılmadı.

**Sıradaki işler**
- Yöntemi 2021'in diğer büyük yangınlarına (Marmaris, Bodrum, Köyceğiz) uygulamak.
- Lojistik toparlanma eğrisi ve etkileşimli harita paneli.
- Tarih ve bölgeyi komut satırından seçebilmek.

## Kaynaklar

- Key, C. H., & Benson, N. C. (2006). *Landscape Assessment (LA): Sampling and Analysis Methods.* USDA Forest Service, RMRS-GTR-164-CD.
- Miller, J. D., & Thode, A. E. (2007). Quantifying burn severity in a heterogeneous landscape with a relative version of the delta Normalized Burn Ratio (dNBR). *Remote Sensing of Environment*, 109(1), 66–80.
- Kennedy, R. E. et al. (2012). Spatial and temporal patterns of forest disturbance and regrowth within the area of the Northwest Forest Plan. *Remote Sensing of Environment*, 122, 117–133.
- Frazier, R. J. et al. (2018). Analyzing spatial and temporal variability in short-term rates of post-fire vegetation return from Landsat time series. *Remote Sensing of Environment*, 205, 32–45.
- Roberts, D. R. et al. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography*, 40(8).
- ESA (2022). *Sentinel-2 Processing Baseline 04.00 — introduction of BOA_ADD_OFFSET.*

## Veri atfı ve lisans

Copernicus Sentinel verisi içerir (Microsoft Planetary Computer üzerinden işlenmiştir). ESA WorldCover © ESA WorldCover project ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Copernicus DEM © DLR/Airbus.

Kod MIT lisansı ile sunulmaktadır.
