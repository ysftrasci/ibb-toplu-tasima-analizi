# İstanbul Toplu Ulaşım Talep Analizi — Haziran 2024

Veri bilimi dönem projesi — **Akıllı Şehir & Toplu Taşıma** teması.
İBB Açık Veri Portalı'nın Haziran 2024 **saatlik toplu ulaşım** veri seti üzerinde uçtan uca
bir veri bilimi iş akışı (yükleme → temizleme → keşifsel analiz → modelleme) uygulanmıştır.

## Proje Ekibi

| Öğrenci No | Adı Soyadı |
|------------|------------|
| 1306230122 | Yusuf TRAŞÇI |

## Veri Seti

- **Kaynak:** [İBB Açık Veri — Saatlik Toplu Ulaşım Veri Seti (Haziran 2024)](https://data.ibb.gov.tr/dataset/hourly-public-transport-data-set/resource/e653ab7b-22d3-419a-b55d-70ec99c6c312)
- **Boyut:** ~1,65 GB, iso-8859-9 (Türkçe) kodlama, 13 sütun, ~16,8 milyon satır.
- **Granülarite:** gün × saat × hat × ürün/ödeme türü × durak için yolcu ve geçiş sayısı.
- **Lisans:** İBB Açık Veri Portalı Kullanım Koşulları (kaynak gösterilmek şartıyla ticari ve ticari olmayan amaçlarla ücretsiz kullanım, değişiklik yapma ve dağıtım hakkı sunan açık veri lisansı).

> **Not (veri kapsamı):** Kaynak CSV **Haziran 2024'ün tüm 30 gününü** kapsamaktadır.
> `find_complete_days` fonksiyonu, 24 saatin tamamı bulunan günleri tespit eder; bu çalışmada
> tüm 30 gün bu koşulu sağladığından **hiçbir gün devre dışı bırakılmamıştır**.
> Analiz **1–30 Haziran 2024** tarih aralığındaki **~16,8 milyon satır** veri üzerinde
> gerçekleştirilmiştir.

Ham CSV boyutu nedeniyle repoya **dahil edilmemiştir** (`.gitignore`). Çalıştırmak için indirin:

```bash
mkdir -p data
curl -L -o data/hourly_transportation_202406.csv \
  "https://data.ibb.gov.tr/dataset/a6855ce7-4092-40a5-82b5-34cf3c7e36e3/resource/e653ab7b-22d3-419a-b55d-70ec99c6c312/download/hourly_transportation_202406.csv"
```

Ham dosya yoksa notebook, `data/processed/` altındaki önceden hesaplanmış özet tablolardan
çalışmaya devam eder (repoda mevcuttur).

## Kullanılan Kütüphaneler

Bu projede kullanılan temel Python kütüphaneleri ve kullanım amaçları şunlardır:
- **Pandas:** Büyük boyutlu ham verinin parçalı (chunked) okunması, eksik/tutarsız verilerin elenmesi ve özet veri tablolarının oluşturulması.
- **NumPy:** Diziler üzerinde matematiksel ve mantıksal işlemler.
- **Matplotlib & Seaborn:** Keşifsel veri analizi (EDA) aşamasında çizgi, bar, kutu grafiği, yığılı alan ve ısı haritalarının çizilmesi.
- **Scikit-Learn:** KMeans ile hatların davranışsal kümelenmesi ve regresyon modellerinin (Linear & Random Forest) eğitimi ve değerlendirilmesi.
- **ReportLab:** Markdown formatındaki kısa proje raporunun görsel ve Türkçe yazı tipi desteğiyle PDF formatına dönüştürülmesi.
- **Jupyter & Nbformat:** Proje kodlarının ve analiz çıktılarının interaktif bir notebook (.ipynb) olarak çalıştırılması ve derlenmesi.

## Kurulum ve Çalıştırma

```bash
pip install -r requirements.txt
jupyter notebook notebook/istanbul_toplu_ulasim_analizi.ipynb
# veya uçtan uca çalıştırma:
jupyter nbconvert --to notebook --execute --inplace notebook/istanbul_toplu_ulasim_analizi.ipynb

# Raporu PDF formatına dönüştürmek için:
python report/make_pdf.py
```

### Notebook Yapısını Yeniden Üretmek (build_notebook.py)
`notebook/build_notebook.py` dosyası, Jupyter Notebook dosyasını (`istanbul_toplu_ulasim_analizi.ipynb`) programatik olarak sıfırdan oluşturan yardımcı bir scripttir. Markdown metinleri ve Python kod bloklarını bir şablon halinde düzenli tutmak ve temiz bir çıktı yapısı kurmak için kullanılmıştır. Notebook üzerinde yapısal veya metinsel bir değişiklik yapılmak istendiğinde, bu script güncellenip aşağıdaki komutla çalıştırılarak notebook yeniden derlenebilir:

```bash
python notebook/build_notebook.py
```


## Proje Yapısı

```
.
├── README.md
├── PROMPT_GUNLUGU.md                  # Geliştirme sürecindeki önemli promptlar
├── requirements.txt
├── data/
│   ├── hourly_transportation_202406.csv   # (indirilecek — repoya yok)
│   └── processed/                     # Parçalı okumadan üretilen özet tablolar
├── notebook/
│   ├── istanbul_toplu_ulasim_analizi.ipynb   # Çalışır notebook (ana teslim)
│   └── build_notebook.py              # Notebook'u üreten yardımcı script
└── report/
    ├── RAPOR.md                       # Kısa rapor (kaynak)
    ├── RAPOR.pdf                      # Kısa rapor (PDF, teslim)
    ├── make_pdf.py                    # Raporu PDF'e dönüştüren yardımcı script
    └── figures/                       # Üretilen görseller
```

## Yöntem Özeti

1. **Yükleme:** 16,8M+ satır, 1 milyonluk **parçalı (chunked)** okuma ile belleğe sığdırılmadan
   işlenir; doğru kodlama (iso-8859-9) ve tip optimizasyonu uygulanır. Yükleme sırasında veri
   kalitesi istatistikleri biriktirilir ve analiz için özet tablolar (groupby+sum) üretilir.
2. **Temizleme:** Eksik değerler değerlendirilir; negatif ve tutarsız (yolcu > geçiş) satırlar
   elenir; yalnızca tam günler analize alınır.
3. **EDA:** Temel istatistikler + 6 görselleştirme (çizgi, çubuk, ısı haritası, yatay çubuk,
   yığılı alan, kutu grafiği).
4. **Araştırma soruları:** (1) zirve saatleri ve hafta içi/sonu farkı, (2) talebin ulaşım türü
   ve ilçelere dağılımı, (3) ücretsiz/indirimli yolcuların saat profili.
5. **Modelleme:** (a) hatların 24 saatlik talep profiline göre **KMeans kümelenmesi**,
   (b) saatlik talebin **regresyonla** (Doğrusal vs Random Forest) tahmini.

## Temel Bulgular

- Hafta içi talep **çift zirveli** (sabah ~08, akşam ~18); hafta sonu sabah zirvesi kaybolur.
- Ulaşım türü payı: **Karayolu (otobüs) %52,4**, **Raylı %44,2**, **Deniz %3,4**.
- Aylık toplam ~**182,6 milyon yolcu**; günlük ortalama ~**6,09 milyon**.
- Talep birkaç merkez/aktarma ilçesinde yoğunlaşır (ilk 5 ilçe ≈ toplamın %57,4'ü).
- Hatlar talep profiline göre **akşam ağırlıklı** ve **deniz/çevre** olmak üzere ayrışır (k=2, Silhouette=0,467).
- Saatlik talep, takvim+saat özellikleriyle **Random Forest R² ≈ 0,875** doğrulukla tahmin edilir.

Ayrıntılar için `report/RAPOR.pdf` ve notebook'a bakınız.
