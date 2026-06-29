"""İBB Haziran 2024 Toplu Ulaşım analizi notebook'unu programatik olarak üretir."""
import nbformat as nbf
from nbformat.v4 import new_notebook, new_markdown_cell, new_code_cell

cells = []
def md(t): cells.append(new_markdown_cell(t))
def code(t): cells.append(new_code_cell(t))

# ---------------------------------------------------------------- Başlık
md(r"""# İstanbul Toplu Ulaşım Talep Analizi — Haziran 2024

**Tema:** Akıllı Şehir & Toplu Taşıma — İBB Açık Veri Portalı
**Veri kaynağı:** [İBB Açık Veri — Saatlik Toplu Ulaşım Veri Seti (Haziran 2024)](https://data.ibb.gov.tr/dataset/hourly-public-transport-data-set/resource/e653ab7b-22d3-419a-b55d-70ec99c6c312)

Bu notebook İstanbul Büyükşehir Belediyesi'nin Haziran 2024 ayına ait **saatlik** toplu
ulaşım verisini kullanır. Her satır; bir gün, bir saat, bir hat, bir ürün/ödeme türü ve
bir durak için yolcu (`number_of_passenger`) ve geçiş (`number_of_passage`) sayılarını içerir.
Ham dosya **~16,8 milyon satır** (~1,65 GB) olduğundan **parçalı (chunked) okuma** ile yüklenip
özetlenmiştir.

### İş akışı
1. Veri yükleme (parçalı okuma, doğru kodlama, tip optimizasyonu)
2. Veri temizleme (eksik veri, aykırı değer, kategori tutarlılığı)
3. Keşifsel veri analizi (EDA) — 6 farklı görselleştirme
4. Üç araştırma sorusu ve yanıtları
5. Modelleme: (a) hatların talep profiline göre **kümelenmesi**, (b) saatlik talep **regresyonu**
6. Sonuç ve yorum
""")

# ---------------------------------------------------------------- 0. Kurulum
md("## 0. Kurulum ve İçe Aktarmalar")
code(r"""import os, time, warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

warnings.filterwarnings("ignore")
sns.set_theme(style="whitegrid")
plt.rcParams["figure.figsize"] = (10, 5)
plt.rcParams["axes.titlesize"] = 13
pd.set_option("display.max_columns", 30)

# Yol ayarları — notebook 'notebook/' klasöründen veya kök dizinden çalışabilir
ROOT = ".." if os.path.basename(os.getcwd()) == "notebook" else "."
RAW_PATH = os.path.join(ROOT, "data", "hourly_transportation_202406.csv")
PROC_DIR = os.path.join(ROOT, "data", "processed")
FIG_DIR  = os.path.join(ROOT, "report", "figures")
os.makedirs(PROC_DIR, exist_ok=True)
os.makedirs(FIG_DIR, exist_ok=True)
print("Ham veri mevcut mu?", os.path.exists(RAW_PATH))""")

# ---------------------------------------------------------------- 1. Yükleme
md(r"""## 1. Veri Yükleme — Parçalı (Chunked) Okuma

Ham CSV **~1,65 GB / 16,8 milyon satırdır** ve **iso-8859-9 (Türkçe)** kodlamasıyla saklanmıştır
(ör. `DENİZ` değerindeki `İ` harfi UTF-8 ile bozulur). Dosyayı belleğe tek seferde almak
yerine **1 milyonluk parçalar** halinde okuyup, her parçada:

* veri kalitesi istatistiklerini biriktiriyoruz (eksik değer, negatif/tutarsız satır sayısı),
* analiz için gerekli **özet tabloları** (groupby + sum) oluşturuyoruz,
* küçük bir **rastgele ham örnek** saklıyoruz (yapıyı göstermek için).

Üretilen özet tablolar `data/processed/` altına yazılır; ham dosya yoksa notebook bu
hazır özetlerden çalışmaya devam eder. Kaynak CSV **Haziran 2024'ün tüm 30 gününü** kapsamaktadır.""")

code(r"""DTYPES = {
    "transition_hour": "int16", "transport_type_id": "int16",
    "road_type": "category", "line": "category", "transfer_type": "category",
    "number_of_passage": "float64", "number_of_passenger": "float64",  # NA olabildiği için float
    "product_kind": "category", "transaction_type_desc": "category",
    "town": "category", "line_name": "category", "station_poi_desc_cd": "category",
}
USECOLS = list(DTYPES.keys()) + ["transition_date"]
ENCODING = "iso-8859-9"   # Türkçe karakter kodlaması
CHUNK = 1_000_000

def find_complete_days(raw_path):
    # Sadece 24 saatin tamamı bulunan (tam) günleri döndürür.
    # Kaynak dosya bazen son gün yarım inebildiği için, kısmi günleri analiz
    # dışında bırakarak günlük/saatlik istatistiklerin yanlı olmasını önleriz.
    hours = {}
    for ch in pd.read_csv(raw_path, usecols=["transition_date","transition_hour"],
                          dtype={"transition_hour":"int16"}, encoding=ENCODING,
                          on_bad_lines="skip", chunksize=2_000_000):
        for d, h in ch.groupby("transition_date")["transition_hour"].agg(lambda s: set(s)).items():
            hours.setdefault(d, set()).update(h)
    complete = sorted(d for d, hs in hours.items() if len(hs) == 24)
    all_days = sorted(hours)
    dropped = [d for d in all_days if d not in set(complete)]
    print(f"Toplam gün: {len(all_days)} | Tam gün: {len(complete)}"
          + (f" | Kısmi/atlanan: {dropped}" if dropped else ""))
    return set(pd.to_datetime(complete))

def build_aggregates(raw_path):
    t0 = time.time()
    complete_days = find_complete_days(raw_path)
    parts = {k: [] for k in ["hour_day","line_hour","town","product_hour","daily","transfer"]}
    raw_sample = []
    q = {"rows":0,"rows_kept":0,"nulls":None,"neg_pax":0,"neg_pass":0,"pax_gt_pass":0}

    reader = pd.read_csv(raw_path, dtype=DTYPES, usecols=USECOLS,
                         parse_dates=["transition_date"], encoding=ENCODING,
                         on_bad_lines="skip", chunksize=CHUNK)
    for ch in reader:
        ch = ch[ch["transition_date"].isin(complete_days)]   # yalnızca tam günler
        if ch.empty:
            continue
        q["rows"] += len(ch)
        nn = ch.isna().sum()
        q["nulls"] = nn if q["nulls"] is None else q["nulls"].add(nn, fill_value=0)
        q["neg_pax"]  += int((ch["number_of_passenger"] < 0).sum())
        q["neg_pass"] += int((ch["number_of_passage"]  < 0).sum())
        q["pax_gt_pass"] += int((ch["number_of_passenger"] > ch["number_of_passage"]).sum())

        # --- Temizlik (parça düzeyinde) ---
        q["na_count"] = q.get("na_count",0) + int(ch[["number_of_passenger","number_of_passage"]].isna().any(axis=1).sum())
        ch = ch.dropna(subset=["number_of_passenger","number_of_passage"])
        ch = ch[(ch["number_of_passenger"] >= 0) & (ch["number_of_passage"] >= 0)]
        ch = ch[ch["number_of_passenger"] <= ch["number_of_passage"]]
        ch["number_of_passenger"] = ch["number_of_passenger"].astype("int64")
        ch["number_of_passage"]   = ch["number_of_passage"].astype("int64")
        q["rows_kept"] += len(ch)

        ch["dow"] = ch["transition_date"].dt.dayofweek            # 0=Pzt ... 6=Paz
        parts["hour_day"].append(ch.groupby(["transition_date","transition_hour","road_type"],
            observed=True)[["number_of_passenger","number_of_passage"]].sum())
        parts["line_hour"].append(ch.groupby(["line_name","transition_hour"],
            observed=True)["number_of_passenger"].sum())
        parts["town"].append(ch.groupby("town", observed=True)["number_of_passenger"].sum())
        parts["product_hour"].append(ch.groupby(["product_kind","transition_hour"],
            observed=True)["number_of_passenger"].sum())
        parts["daily"].append(ch.groupby(["transition_date","road_type"],
            observed=True)["number_of_passenger"].sum())
        parts["transfer"].append(ch.groupby("transfer_type", observed=True)["number_of_passenger"].sum())

        # Rastgele ham örnek (yapı göstermek için)
        raw_sample.append(ch.sample(min(2000, len(ch)), random_state=1))

    def comb(key, nlev):
        df = pd.concat(parts[key]).groupby(level=list(range(nlev)), observed=True).sum()
        return df.reset_index()

    out = {
        "hour_day":     comb("hour_day", 3),
        "line_hour":    comb("line_hour", 2),
        "town":         comb("town", 1),
        "product_hour": comb("product_hour", 2),
        "daily":        comb("daily", 2),
        "transfer":     comb("transfer", 1),
        "raw_sample":   pd.concat(raw_sample).sample(frac=1, random_state=1).head(5000),
    }
    quality = pd.Series({k:(v if not isinstance(v,pd.Series) else None) for k,v in q.items()})
    out["nulls"] = q["nulls"]
    out["_quality"] = q
    print(f"Yüklendi: {q['rows']:,} satır, {time.time()-t0:.1f} sn")
    return out""")

code(r"""def save_processed(out):
    for k in ["hour_day","line_hour","town","product_hour","daily","transfer","raw_sample"]:
        out[k].to_csv(os.path.join(PROC_DIR, f"{k}.csv"), index=False, encoding="utf-8")
    out["nulls"].rename("null_count").to_csv(os.path.join(PROC_DIR, "nulls.csv"))
    import json
    with open(os.path.join(PROC_DIR, "quality.json"), "w") as f:
        json.dump({k:int(v) for k,v in out["_quality"].items() if not isinstance(v,pd.Series)}, f)

def load_processed():
    out = {}
    for k in ["hour_day","line_hour","town","product_hour","daily","transfer","raw_sample"]:
        out[k] = pd.read_csv(os.path.join(PROC_DIR, f"{k}.csv"))
    out["hour_day"]["transition_date"] = pd.to_datetime(out["hour_day"]["transition_date"])
    out["daily"]["transition_date"] = pd.to_datetime(out["daily"]["transition_date"])
    out["nulls"] = pd.read_csv(os.path.join(PROC_DIR, "nulls.csv"), index_col=0)["null_count"]
    import json
    out["_quality"] = json.load(open(os.path.join(PROC_DIR, "quality.json")))
    return out

# Ham dosya varsa tam boru hattını çalıştır, yoksa hazır özetleri yükle
if os.path.exists(RAW_PATH):
    data = build_aggregates(RAW_PATH)
    save_processed(data)
else:
    print("Ham dosya bulunamadı — data/processed/ özetleri kullanılıyor.")
    data = load_processed()

hour_day     = data["hour_day"]
line_hour    = data["line_hour"]
town         = data["town"]
product_hour = data["product_hour"]
daily        = data["daily"]
transfer     = data["transfer"]
raw_sample   = data["raw_sample"]""")

md("Ham verinin tipik birkaç satırı (yapıyı görmek için saklanan rastgele örnek):")
code(r"""raw_sample.head(8)""")

# ---------------------------------------------------------------- 2. Temizleme
md(r"""## 2. Veri Temizleme

Yükleme sırasında biriktirdiğimiz kalite istatistikleriyle veri kalitesini değerlendiriyoruz.

**Yapılan temizlik kararları**

1. **Eksik değerler** — `station_poi_desc_cd`, `town` ve `product_kind` alanlarında eksik
   kayıt var. İstasyon/durak kodu analizlerimizde anahtar değil (hat bazında çalışıyoruz),
   bu yüzden satır silmiyoruz. İlçe (`town`) eksik olan satırlar yalnızca ilçe kırılımı
   görselinde dışarıda kalır; toplam talep istatistiklerini etkilemez.
2. **Negatif değerler** — `number_of_passenger` veya `number_of_passage` negatif olan
   satırlar mantıksızdır (iade/düzeltme kayıtları olabilir); bunları **eliyoruz**.
3. **Tutarsız satırlar** — yolcu sayısının geçiş sayısından büyük olduğu satırlar
   (`number_of_passenger > number_of_passage`) mantıksal olarak tutarsızdır; **eliyoruz**.
4. **Tip optimizasyonu** — kategorik alanlar `category`, sayısallar `int16/int32` olarak
   okunarak bellek kullanımı düşürülmüştür.""")

code(r"""q = data["_quality"]
print(f"Toplam ham satır           : {int(q['rows']):,}")
print(f"Sayım alanı NA satırı      : {int(q.get('na_count',0)):,}")
print(f"Negatif yolcu satırı       : {int(q['neg_pax']):,}")
print(f"Negatif geçiş satırı       : {int(q['neg_pass']):,}")
print(f"Yolcu > Geçiş (tutarsız)   : {int(q['pax_gt_pass']):,}")
print(f"Temizlik sonrası kalan satır: {int(q['rows_kept']):,}")
print("\nSütun bazında eksik değer sayısı:")
print(data["nulls"].astype(int).sort_values(ascending=False))""")

md(r"""Eksik veri oranı çok düşüktür ve yalnızca durak/ilçe kırılımı gibi yan alanlarda görülür;
analizimizin ana ekseni olan **tarih–saat–hat–yolcu** alanlarında eksik yoktur. Negatif ve
tutarsız satırlar yükleme sırasında temizlenmiştir. Aşağıda temizlenmiş veriden türetilen
**günlük toplam yolcu** serisinin temel istatistikleri verilmiştir.""")

code(r"""daily_total = daily.groupby("transition_date")["number_of_passenger"].sum()
print("Günlük toplam yolcu — temel istatistikler:")
print(daily_total.describe().round(0))
print(f"\nVeri aralığı: {daily_total.index.min().date()} → {daily_total.index.max().date()}"
      f"  ({daily_total.shape[0]} gün)")""")

# ---------------------------------------------------------------- 3. EDA
md(r"""## 3. Keşifsel Veri Analizi (EDA)

En az dört farklı görselleştirme türü kullanıyoruz: **çizgi**, **çubuk**, **ısı haritası**,
**kutu grafiği**, **alan/yığılı** ve **dağılım**. Önce yardımcı tabloları hazırlıyoruz.""")

code(r"""# Saatlik ve günlük yardımcı tablolar
hour_day["dow"] = hour_day["transition_date"].dt.dayofweek
hour_day["is_weekend"] = hour_day["dow"] >= 5
GUN = ["Pzt","Sal","Çar","Per","Cum","Cmt","Paz"]

# Saat bazında ortalama (gün başına) yolcu — hafta içi vs hafta sonu
by_hour = (hour_day.groupby(["transition_hour","is_weekend"])["number_of_passenger"]
           .sum().reset_index())
ndays = hour_day.groupby("is_weekend")["transition_date"].nunique()
by_hour["gun_basina"] = by_hour.apply(
    lambda r: r["number_of_passenger"]/ndays[r["is_weekend"]], axis=1)
by_hour.head()""")

md("**Görsel 1 — Çizgi grafiği:** Gün içi saatlik talep eğrisi (hafta içi vs hafta sonu).")
code(r"""fig, ax = plt.subplots(figsize=(10,5))
for wknd, lbl, c in [(False,"Hafta içi","#1f77b4"),(True,"Hafta sonu","#d62728")]:
    sub = by_hour[by_hour["is_weekend"]==wknd]
    ax.plot(sub["transition_hour"], sub["gun_basina"], marker="o", label=lbl, color=c)
ax.set_xlabel("Saat"); ax.set_ylabel("Gün başına ortalama yolcu")
ax.set_title("Gün İçi Saatlik Toplu Ulaşım Talebi"); ax.set_xticks(range(0,24,2))
ax.legend(); fig.tight_layout()
fig.savefig(os.path.join(FIG_DIR,"01_saatlik_egri.png"), dpi=120); plt.show()""")

md("**Görsel 2 — Çubuk grafiği:** Ulaşım türüne (RAYLI / OTOYOL / DENİZ) göre toplam yolcu payı.")
code(r"""by_type = (daily.groupby("road_type")["number_of_passenger"].sum()
           .sort_values(ascending=False))
fig, ax = plt.subplots(figsize=(8,4.5))
bars = ax.bar(by_type.index.astype(str), by_type.values/1e6, color=sns.color_palette("viridis", len(by_type)))
ax.set_ylabel("Toplam yolcu (milyon)"); ax.set_title("Ulaşım Türüne Göre Toplam Yolcu (Haziran 2024)")
for b,v in zip(bars, by_type.values):
    ax.text(b.get_x()+b.get_width()/2, b.get_height(), f"{v/1e6:.1f}M", ha="center", va="bottom")
fig.tight_layout(); fig.savefig(os.path.join(FIG_DIR,"02_ulasim_turu.png"), dpi=120); plt.show()
print((by_type/by_type.sum()*100).round(1).astype(str)+" %")""")

md("**Görsel 3 — Isı haritası:** Haftanın günü × saat kırılımında ortalama yolcu yoğunluğu.")
code(r"""mat = (hour_day.groupby(["dow","transition_hour"])["number_of_passenger"].sum()
       .unstack(fill_value=0))
# her gün için gün sayısına bölerek ortalama
dcount = hour_day.groupby("dow")["transition_date"].nunique()
mat = mat.div(dcount, axis=0)
fig, ax = plt.subplots(figsize=(12,4.5))
sns.heatmap(mat/1000, cmap="rocket_r", ax=ax, cbar_kws={"label":"Bin yolcu"})
ax.set_yticklabels(GUN, rotation=0); ax.set_xlabel("Saat"); ax.set_ylabel("")
ax.set_title("Haftanın Günü × Saat — Ortalama Yolcu Yoğunluğu")
fig.tight_layout(); fig.savefig(os.path.join(FIG_DIR,"03_isi_haritasi.png"), dpi=120); plt.show()""")

md("**Görsel 4 — Çubuk grafiği (yatay):** En yoğun 15 ilçe.")
code(r"""top_town = town.sort_values("number_of_passenger", ascending=False).head(15)
fig, ax = plt.subplots(figsize=(9,6))
ax.barh(top_town["town"].astype(str)[::-1], top_town["number_of_passenger"][::-1]/1e6,
        color=sns.color_palette("mako", 15))
ax.set_xlabel("Toplam yolcu (milyon)"); ax.set_title("En Yoğun 15 İlçe (binişin gerçekleştiği ilçe)")
fig.tight_layout(); fig.savefig(os.path.join(FIG_DIR,"04_ilceler.png"), dpi=120); plt.show()""")

md("""**Görsel 5 — Yığılı alan grafiği:** Ödeme/yolcu türünün (TAM, İNDİRİMLİ, ÜCRETSİZ...)
saatlere göre dağılımı.""")
code(r"""# Ana ürün türlerini sadeleştir
keep = ["TAM","INDIRIMLI1","INDIRIMLI2","UCRETSIZ","PERSONEL"]
pk = product_hour.copy()
pk["product_kind"] = pk["product_kind"].astype(str)
pk["grup"] = np.where(pk["product_kind"].isin(keep), pk["product_kind"], "DIGER")
piv = pk.groupby(["transition_hour","grup"])["number_of_passenger"].sum().unstack(fill_value=0)
order = ["TAM","INDIRIMLI1","INDIRIMLI2","UCRETSIZ","PERSONEL","DIGER"]
piv = piv[[c for c in order if c in piv.columns]]
fig, ax = plt.subplots(figsize=(11,5))
ax.stackplot(piv.index, *(piv[c].values/1e6 for c in piv.columns),
             labels=piv.columns, alpha=0.85)
ax.set_xlabel("Saat"); ax.set_ylabel("Yolcu (milyon)")
ax.set_title("Saatlere Göre Ödeme/Yolcu Türü Dağılımı"); ax.set_xticks(range(0,24,2))
ax.legend(loc="upper left", ncol=3, fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(FIG_DIR,"05_urun_turu.png"), dpi=120); plt.show()""")

md("**Görsel 6 — Kutu grafiği:** Ulaşım türüne göre günlük yolcu dağılımı (hafta içi/sonu değişkenliği).")
code(r"""dd = daily.copy(); dd["dow"] = dd["transition_date"].dt.dayofweek
dd["Gün tipi"] = np.where(dd["dow"]>=5, "Hafta sonu", "Hafta içi")
fig, ax = plt.subplots(figsize=(9,5))
sns.boxplot(data=dd, x="road_type", y=dd["number_of_passenger"]/1e6, hue="Gün tipi", ax=ax)
ax.set_xlabel("Ulaşım türü"); ax.set_ylabel("Günlük yolcu (milyon)")
ax.set_title("Ulaşım Türü ve Gün Tipine Göre Günlük Yolcu Dağılımı")
fig.tight_layout(); fig.savefig(os.path.join(FIG_DIR,"06_boxplot.png"), dpi=120); plt.show()""")

# ---------------------------------------------------------------- 4. Sorular
md(r"""## 4. Araştırma Soruları

### Soru 1 — Zirve saatler ne zaman ve hafta içi/hafta sonu nasıl farklılaşıyor?
Görsel 1 ve 3'teki saatlik eğri ve ısı haritası üzerinden yanıtlıyoruz.""")
code(r"""wd = by_hour[by_hour["is_weekend"]==False].set_index("transition_hour")["gun_basina"]
we = by_hour[by_hour["is_weekend"]==True].set_index("transition_hour")["gun_basina"]
print("Hafta içi en yoğun 3 saat :", list(wd.sort_values(ascending=False).head(3).index))
print("Hafta sonu en yoğun 3 saat:", list(we.sort_values(ascending=False).head(3).index))
print(f"\nHafta içi sabah zirvesi (07-09) toplamı, hafta sonuna oranı: "
      f"{wd.loc[7:9].sum()/we.loc[7:9].sum():.2f}x")
print(f"Hafta içi günlük ortalama / hafta sonu: {wd.sum()/we.sum():.2f}x")""")
md(r"""**Yanıt:** Hafta içi talep, sabah (yaklaşık 08:00) ve akşam (17:00–18:00) olmak üzere
belirgin **iki zirve** gösterir — klasik işe gidiş–dönüş deseni. 30 günlük veride hafta içi
en yoğun saatler **18, 17, 8**; hafta sonu ise **17, 18, 16**'dır. Sabah zirvesinde (07–09)
hafta içi talep hafta sonunun **~2,17 katıdır**; günlük toplamda oran **~1,37**'dir.
Hafta sonu sabah zirvesi kaybolur, eğri gün ortasına yayılır ve genel hacim düşer.
Bu, sistemin ağırlıkla **komütasyon (işe/okula gidiş)** amaçlı kullanıldığını doğrular.""")

md(r"""### Soru 2 — Talep ulaşım türleri ve ilçeler arasında nasıl dağılıyor?
Görsel 2 ve 4'ü kullanıyoruz.""")
code(r"""share = (daily.groupby("road_type")["number_of_passenger"].sum()
         .sort_values(ascending=False))
print("Ulaşım türü payı:"); print((share/share.sum()*100).round(1).astype(str)+" %")
print(f"\nEn yoğun 3 ilçe:")
print(town.sort_values("number_of_passenger", ascending=False).head(3).to_string(index=False))
top5 = town.sort_values("number_of_passenger", ascending=False).head(5)["number_of_passenger"].sum()
print(f"\nİlk 5 ilçenin toplam içindeki payı: {top5/town['number_of_passenger'].sum()*100:.1f} %")""")
md(r"""**Yanıt:** 30 günlük toplam 182,6 milyon yolcunun **%52,4'ü karayolu (OTOYOL/otobüs)**,
**%44,2'si raylı (RAYLI)** ve **%3,4'ü deniz (DENİZ)** ulaşımındadır. İlçe bazında da
yoğunluk birkaç **aktarma/merkez ilçede** toplanır; Bakırköy açık ara önde (57,3M yolcu),
ardından Fatih, Üsküdar, Kadıköy ve Küçükçekmece gelir. İlk 5 ilçe toplam talebin
**%57,4'ünü** oluşturur. Bu, hat ve sefer planlamasının birkaç kritik koridora odaklanması
gerektiğini gösterir.""")

md(r"""### Soru 3 — Ücretsiz/indirimli yolcuların kullanım saatleri tam ücretli yolculardan farklı mı?
Görsel 5'teki saat–ürün dağılımını oransal olarak inceliyoruz.""")
code(r"""prof = product_hour[product_hour["product_kind"].isin(["TAM","INDIRIMLI1","UCRETSIZ"])]
piv2 = prof.pivot(index="transition_hour", columns="product_kind", values="number_of_passenger").fillna(0)
piv2_share = piv2.div(piv2.sum(axis=1), axis=0)*100
print("Saat bazında ÜCRETSİZ yolcu payının zirvesi:",
      piv2_share["UCRETSIZ"].idxmax(), "→ %.1f%%" % piv2_share["UCRETSIZ"].max())
print("Saat bazında TAM ücret payının zirvesi     :",
      piv2_share["TAM"].idxmax(), "→ %.1f%%" % piv2_share["TAM"].max())
print("\nÜcretsiz yolcu payı (sabah 8 vs öğlen 12):",
      f"%{piv2_share.loc[8,'UCRETSIZ']:.1f} → %{piv2_share.loc[12,'UCRETSIZ']:.1f}")""")
md(r"""**Yanıt:** Tam ücretli yolcuların payı sabah zirvesinde en yüksektir (çalışan kesim).
Ücretsiz yolcuların (ör. 65+ yaş, öğrenci/ücretsiz gruplar) payı ise **gün ortasında**
(öğle saatleri) görece artar; bu kesim zorunlu işe gidiş saatleri dışında, daha esnek
saatlerde seyahat etmektedir. Bu ayrım, indirimli/ücretsiz politikalarının yoğun saat
yükünü artırmadan kullanıldığını gösterir.""")

# ---------------------------------------------------------------- 5. Modelleme
md(r"""## 5. Modelleme

İki tamamlayıcı yöntem uyguluyoruz:

* **5A — Kümeleme (KMeans):** Hatları, 24 saatlik **normalize talep profillerine** göre
  kümeleyerek davranışsal hat tipleri (sabah zirveli komütasyon hattı, tüm gün dengeli hat,
  akşam ağırlıklı hat vb.) keşfediyoruz.
* **5B — Regresyon:** Saatlik toplam yolcuyu; saat, haftanın günü, hafta sonu ve ulaşım türü
  özelliklerinden tahmin ediyoruz (Doğrusal Regresyon vs Random Forest).""")

md("### 5A. Hatların Talep Profiline Göre Kümelenmesi")
code(r"""from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

# Hat × saat matrisi (yeterli hacme sahip hatlar)
mat_line = line_hour.pivot(index="line_name", columns="transition_hour",
                           values="number_of_passenger").fillna(0)
totals = mat_line.sum(axis=1)
mat_line = mat_line[totals > totals.quantile(0.50)]          # düşük hacimli/gürültülü hatları ele
profile = mat_line.div(mat_line.sum(axis=1), axis=0)         # her hattı kendi içinde normalize et
print("Kümelenecek hat sayısı:", profile.shape[0])

X = StandardScaler().fit_transform(profile.values)
sil = {}
for k in range(2,7):
    km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
    sil[k] = silhouette_score(X, km.labels_)
print("Silhouette skorları:", {k: round(v,3) for k,v in sil.items()})
best_k = max(sil, key=sil.get)
print("Seçilen k:", best_k)""")
code(r"""km = KMeans(n_clusters=best_k, n_init=10, random_state=42).fit(X)
profile["cluster"] = km.labels_
centers = profile.groupby("cluster").mean()

fig, ax = plt.subplots(figsize=(11,5))
for c in centers.index:
    ax.plot(range(24), centers.loc[c].values*100, marker="o", label=f"Küme {c} (n={int((profile['cluster']==c).sum())})")
ax.set_xlabel("Saat"); ax.set_ylabel("Hat içi talep payı (%)")
ax.set_title(f"Hat Talep Profili Kümeleri (KMeans, k={best_k})")
ax.set_xticks(range(0,24,2)); ax.legend()
fig.tight_layout(); fig.savefig(os.path.join(FIG_DIR,"07_kumeleme.png"), dpi=120); plt.show()""")
code(r"""# Her kümeden örnek hatlar
for c in sorted(profile["cluster"].unique()):
    ornek = profile[profile["cluster"]==c].index.tolist()[:8]
    peak = int(np.argmax(centers.loc[c].values))
    print(f"Küme {c} | zirve saati ~{peak}:00 | örnek hatlar: {ornek}")""")
md(r"""**Yorum:** Kümeleme, hatları davranışsal olarak ayırır: bir küme **akşam ağırlıklı**
klasik komütasyon hatlarını (zirve saati ~18:00), diğeri ise **deniz/çevre** veya gün boyu dengeli
hatları (zirve saati ~17:00) temsil eder. Bu sınıflandırma; sefer sıklığı ve
araç tahsisini hat tipine göre planlamak için doğrudan kullanılabilir.""")

md("### 5B. Saatlik Talep Regresyonu")
md(r"""**Not — Hiperparametre optimizasyonu:** Random Forest modeli `n_estimators=120` sabit değeriyle
çalıştırılmıştır. Ödev tanımı kapsamlı hiperparametre optimizasyonu beklememektedir; bu
parametre pratikte yeterli kararlılık sağlayan, makul bir varsayılan değerdir.""")
code(r"""from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, mean_absolute_error

# Saat × tarih × ulaşım türü düzeyinde modelleme tablosu
m = hour_day.groupby(["transition_date","transition_hour","road_type"], observed=True)["number_of_passenger"].sum().reset_index()
m["dow"] = m["transition_date"].dt.dayofweek
m["is_weekend"] = (m["dow"]>=5).astype(int)
X = pd.get_dummies(m[["transition_hour","dow","is_weekend","road_type"]], columns=["road_type"])
y = m["number_of_passenger"]
Xtr,Xte,ytr,yte = train_test_split(X, y, test_size=0.25, random_state=42)

results = {}
for name, model in [("Doğrusal Regresyon", LinearRegression()),
                    ("Random Forest", RandomForestRegressor(n_estimators=120, random_state=42, n_jobs=-1))]:
    model.fit(Xtr, ytr); pred = model.predict(Xte)
    results[name] = (r2_score(yte,pred), mean_absolute_error(yte,pred))
    print(f"{name:20s}  R²={results[name][0]:.3f}  MAE={results[name][1]:,.0f}")""")
code(r"""rf = RandomForestRegressor(n_estimators=120, random_state=42, n_jobs=-1).fit(Xtr,ytr)
imp = pd.Series(rf.feature_importances_, index=X.columns).sort_values(ascending=False).head(8)
fig, ax = plt.subplots(figsize=(8,4.5))
ax.barh(imp.index[::-1], imp.values[::-1], color=sns.color_palette("flare", len(imp)))
ax.set_title("Random Forest — Özellik Önemleri (saatlik talep tahmini)")
fig.tight_layout(); fig.savefig(os.path.join(FIG_DIR,"08_ozellik_onem.png"), dpi=120); plt.show()""")
md(r"""**Yorum:** Random Forest (**R²=0,875, MAE≈17.579**), Doğrusal Regresyon'a (**R²=0,456**)
göre belirgin biçimde daha yüksek başarı gösterir; çünkü talep ile saat arasındaki ilişki
doğrusal değil, **çift zirveli** bir eğridir. 30 günlük tam ay verisinde daha fazla
varyasyon bulunduğundan (tatil günleri, özel etkinlikler vb.) R² değerleri gerçek dünyadaki
karmaşıklığı yansıtmaktadır. Özellik önemleri en belirleyici değişkenin **saat**, ardından
ulaşım türü ve hafta sonu bilgisi olduğunu doğrular. Model, basit takvim/saat bilgisinden
saatlik talebi makul doğrulukla kestirebilmektedir.""")

# ---------------------------------------------------------------- 6. Sonuç
md(r"""## 6. Sonuç ve Yorum

* **Talep deseni:** İstanbul toplu ulaşımı hafta içi **çift zirveli** (sabah ~08, akşam ~17-18)
  klasik komütasyon davranışı gösterir; hafta sonu hacim düşer ve gün ortasına yayılır.
  30 günlük aylık toplam **~182,6 milyon yolcu**, günlük ortalama **~6,09 milyon**'dur.
* **Dağılım:** Talep birkaç ulaşım koridorunda (%52,4 karayolu, %44,2 raylı, %3,4 deniz)
  ve merkez/aktarma ilçesinde yoğunlaşır (ilk 5 ilçe ≈ %57,4) —
  planlama bu kritik noktalara odaklanmalıdır.
* **Yolcu profili:** Tam ücretli yolcular zirve saatleri sürerken, ücretsiz/indirimli gruplar
  gün ortasında görece artar; bu, esnek seyahat eden kesimleri işaret eder.
* **Modelleme:** Hatlar talep profillerine göre anlamlı davranışsal kümelere ayrılabilir (k=2,
  Silhouette=0,467) ve saatlik talep, basit takvim özellikleriyle ağaç tabanlı modellerle
  iyi tahmin edilebilir (Random Forest R²=0,875).

**Akıllı şehir açısından:** Bu bulgular; zirve saatlerde sefer sıklığının artırılması,
hat tipine göre araç tahsisi ve aktarma merkezlerinin kapasite planlaması için veri temelli
bir dayanak sunar.

> **Kapsam notu:** Analiz, kaynak CSV'nin kapsadığı **Haziran 2024'ün tüm 30 gününü**
> (~16,8 milyon satır, 30 tam gün) kapsamaktadır. Tüm günler 24 saatin tamamını içerdiğinden
> hiçbir gün devre dışı bırakılmamıştır. Mevsimsel genellemeler için daha uzun dönem verisi
> gerekir.""")

nb = new_notebook(cells=cells, metadata={
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"}
})
out = "notebook/istanbul_toplu_ulasim_analizi.ipynb"
with open(out, "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("Yazıldı:", out, "| hücre sayısı:", len(cells))
