# İstanbul Toplu Ulaşım Talep Analizi — Haziran 2024
### Veri Bilimi Dönem Projesi · Akıllı Şehir & Toplu Taşıma

**Ekip:** Yusuf TRAŞÇI (1306230122)
**Veri kaynağı:** İBB Açık Veri Portalı — Saatlik Toplu Ulaşım Veri Seti (Haziran 2024) (Lisans: Açık Veri Kullanım Koşulları)

---

## 1. Problem Tanımı

İstanbul'da günde milyonlarca yolcu taşıyan toplu ulaşım sistemi, akıllı şehir planlamasının
merkezinde yer alır. Bu çalışmada, İBB Açık Veri Portalı'nın **saatlik** toplu ulaşım verisi
kullanılarak şu temel soruya yanıt aranmıştır: *İstanbul toplu ulaşım talebi zaman, mekân ve
yolcu türü boyutlarında nasıl bir yapı gösterir ve bu yapı sefer planlaması için nasıl
kullanılabilir?* Hedef; betimleyici analizle talebin desenini ortaya koymak ve basit
modellerle (kümeleme + regresyon) bu deseni özetleyip tahmin edilebilir kılmaktır.

## 2. Veri ve Yöntem

**Veri.** Her satır; bir gün, saat, hat, ürün/ödeme türü ve durak için yolcu
(`number_of_passenger`) ve geçiş (`number_of_passage`) sayısını içerir (13 sütun). Kaynak CSV ~1,65 GB, **iso-8859-9 (Türkçe)** kodlamalı olup **Haziran 2024'ün tüm 30 gününü** kapsar.

**Ölçeklenebilir yükleme.** ~16,8 milyon satır belleğe tek seferde alınmadan, **1 milyonluk
parçalar (chunked)** halinde okunmuş; her parçada veri kalitesi istatistikleri biriktirilmiş ve
analiz için özet tablolar (tarih–saat–tür, hat–saat, ilçe, ürün–saat) üretilmiştir. Kategorik
alanlar `category`, sayısallar uygun tiplerle okunarak bellek kullanımı düşürülmüştür.

**Temizleme.** Negatif veya tutarsız (yolcu > geçiş) satır bulunmamış; sayım alanlarında eksik
değer çıkmamıştır. Eksiklik yalnızca yan alanlarda görülür: `station_poi_desc_cd` (~10M+),
`town` ve `product_kind`. Bu alanlar ana analiz eksenleri olmadığından satır silinmemiş; ilgili
kırılım görselinde yalnızca o eksik kayıtlar dışarıda bırakılmıştır. `find_complete_days`
fonksiyonu ile yalnızca **24 saatin tamamı bulunan tam günler** analize alınmış; kaynak CSV'deki
tüm 30 gün bu koşulu sağladığından hiçbir gün devre dışı bırakılmamıştır.

## 3. Keşifsel Veri Analizi (EDA)

30 günlük aylık toplam yolcu **~182,6 milyon**'dur. Günlük ortalama **~6,09 milyon**
(min: 3,69M – 23 Haziran Pazar; maks: 7,96M – 6 Haziran Perşembe). Düşük değerler hafta
sonu ve resmi tatil günlerine denk gelir.

**Zamansal desen (Görsel 1, 3).** Gün içi saatlik talep eğrisi hafta içi belirgin **çift zirve**
gösterir: sabah (~08:00) ve akşam (17:00–18:00). Hafta içi en yoğun 3 saat: **18, 17, 8**;
hafta sonu ise: **17, 18, 16**. Hafta sonu sabah zirvesi kaybolur, talep gün ortasına yayılır
ve genel hacim düşer.

![Görsel 1. Gün içi saatlik talep eğrisi (hafta içi vs hafta sonu).](figures/01_saatlik_egri.png)

![Görsel 3. Haftanın günü × saat ortalama yolcu yoğunluğu.](figures/03_isi_haritasi.png)

**Ulaşım türü (Görsel 2).** Toplam yolcunun **%52,4'ü karayolu (otobüs/OTOYOL)**, **%44,2'si
raylı (RAYLI)** ve **%3,4'ü deniz (DENİZ)** ulaşımındadır.

![Görsel 2. Ulaşım türüne göre toplam yolcu.](figures/02_ulasim_turu.png)

**Mekânsal dağılım (Görsel 4).** Talep birkaç merkez/aktarma ilçesinde toplanır; ilk 5 ilçe
toplam talebin **%57,4'ünü** oluşturur (Bakırköy açık ara önde 57,3M yolcu, ardından Fatih,
Üsküdar, Kadıköy, Küçükçekmece).

![Görsel 4. En yoğun 15 ilçe.](figures/04_ilceler.png)

**Yolcu türü (Görsel 5).** Tam ücretli yolcular hacmin çoğunluğunu oluşturur; ücretsiz/indirimli
grupların payı gün ortasında görece artar.

![Görsel 5. Saatlere göre ödeme/yolcu türü dağılımı.](figures/05_urun_turu.png)

**Değişkenlik (Görsel 6).** Günlük yolcu dağılımı kutu grafiğinde ulaşım türü ve gün tipine
(hafta içi/sonu) göre net biçimde ayrışır.

![Görsel 6. Ulaşım türü ve gün tipine göre günlük yolcu dağılımı.](figures/06_boxplot.png)

## 4. Araştırma Soruları ve Yanıtları

**S1 — Zirve saatler ne zaman, hafta içi/sonu nasıl farklılaşır?**
Hafta içi en yoğun saatler **18, 17, 8**; hafta sonu **17, 18, 16**'dır. Sabah zirvesinde
(07–09) hafta içi talep, hafta sonunun **2,17 katıdır**; günlük toplamda hafta içi/hafta sonu
oranı **1,37**'dir. Bu, sistemin ağırlıkla **işe/okula gidiş–dönüş (komütasyon)** amaçlı
kullanıldığını gösterir.

**S2 — Talep ulaşım türleri ve ilçeler arasında nasıl dağılır?**
Karayolu ve raylı sistemler hacmin ~%97'sini taşır; deniz küçük bir paydadır. Mekânsal olarak
talep birkaç koridorda yoğunlaşır (ilk 5 ilçe ≈ %57,4). Planlama bu kritik koridorlara
odaklanmalıdır.

**S3 — Ücretsiz/indirimli yolcuların saat profili tam ücretliden farklı mı?**
Tam ücretli yolcu payı zorunlu seyahat (sabah/akşam) saatlerinde yüksektir. Ücretsiz yolcu payı
ise gün ortasına doğru artar. Yani ücretsiz/indirimli kesim yoğun saat yükünü artırmadan,
daha esnek saatlerde seyahat etmektedir.

## 5. Modelleme

**5A — Hatların kümelenmesi (KMeans).** Yeterli hacimli **452 hat**, kendi içinde normalize
edilmiş 24 saatlik talep profillerine göre kümelenmiştir. Silhouette skoru **k=2**'yi açıkça
işaret etmiştir (0,467). Ortaya çıkan iki davranışsal tip (Görsel 7): bir küme **akşam ağırlıklı**
hatları (zirve ~18:00; ağırlıkla şehir içi otobüs hatları), diğeri **deniz/çevre hatlarını**
(zirve ~17:00) temsil eder. Bu sınıflandırma, sefer sıklığı ve araç tahsisini hat tipine göre
planlamak için doğrudan kullanılabilir.

![Görsel 7. Hat talep profili kümeleri (KMeans, k=2).](figures/07_kumeleme.png)

**5B — Saatlik talep regresyonu.** Saat, haftanın günü, hafta sonu ve ulaşım türü
özelliklerinden saatlik toplam yolcu tahmin edilmiştir. Doğrusal Regresyon **R²=0,456** ile
sınırlı kalırken, Random Forest **R²=0,875 (MAE≈17.579)** ile belirgin üstünlük sağlamıştır.
Aradaki fark, talep–saat ilişkisinin doğrusal olmayan **çift zirveli** yapısından kaynaklanır.
30 günlük gerçek ay verisinde daha geniş varyasyon (tatil günleri, olağandışı günler) bulunduğundan R² değerleri bu gerçekçi karmaşıklığı yansıtmaktadır; bu beklenen ve gerçekçi bir sonuçtur.
Özellik önemleri (Görsel 8) en belirleyici değişkenin **saat**, ardından ulaşım türü ve hafta
sonu bilgisi olduğunu doğrular.

> **Not:** Random Forest modeli `n_estimators=120` sabit varsayılan değeriyle çalıştırılmıştır. Proje kapsamı kapsamlı hiperparametre optimizasyonu gerektirmemekte olup bu değer pratikte yeterli kararlılık sağlayan, savunulabilir bir seçimdir.

![Görsel 8. Random Forest özellik önemleri.](figures/08_ozellik_onem.png)

## 6. Sonuç ve Yorum

İstanbul toplu ulaşımı hafta içi klasik **çift zirveli komütasyon** davranışı sergiler; aylık
toplam **~182,6 milyon yolcu**, günlük ortalama **~6,09 milyon**. Talep birkaç ulaşım koridoru
(%52,4 karayolu, %44,2 raylı, %3,4 deniz) ve merkez ilçede yoğunlaşır; ücretsiz/indirimli
yolcular daha esnek saatlerde seyahat eder. Hatlar talep profillerine göre anlamlı davranışsal
kümelere ayrılabilir ve saatlik talep basit takvim özellikleriyle makul doğrulukla tahmin
edilebilir.

**Akıllı şehir açısından** bu bulgular; zirve saatlerde sefer sıklığının artırılması, hat tipine
göre araç tahsisi ve aktarma merkezlerinin kapasite planlaması için veri temelli bir dayanak
sunar. **Kısıtlar:** Analiz Haziran 2024 tek ayına aittir; mevsimsel ve yıllık genellemeler için
daha uzun dönem verisi gereklidir.

## 7. Öğrenilenler

Bu çalışma boyunca elde edilen temel akademik ve teknik kazanımlar şunlardır:
- **Büyük Veri Yönetimi ve Optimizasyon:** Devasa veri setlerini (~1,65 GB, 16,8M satır) işlerken belleğe sığdırmadan parçalı (chunked) okumanın önemini ve veri tiplerini küçülterek (downcasting/category) bellek kullanımını optimize etmeyi öğrendik.
- **Doğrusal Olmayan Davranışların Modellenmesi:** Gün içi talep gibi çift zirveli doğrusal olmayan yapılarda basit regresyon modellerinin kısıtlarını görerek, ağaç tabanlı modellerin (Random Forest) gücünü ve özellik önem derecelerinin yorumlanmasını uygulamalı olarak deneyimledik.
- **Yapay Zekâ Destekli Geliştirme (Vibe Coding):** AI asistanlarını bir ortak geliştirici olarak kullanırken, üretilen her çıktıyı anlamanın, veri kalitesini doğrulamak için mantıksal kontroller (negatif/tutarsız değer kontrolleri) yapmanın ve kod kalitesini denetlemenin önemini kavradık.
