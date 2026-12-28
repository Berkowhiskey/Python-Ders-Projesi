# PyDB Browser

Python ve PySide6 ile yazılmış, [DB Browser for SQLite](https://sqlitebrowser.org) (DB4S) benzeri masaüstü SQLite veritabanı yönetim aracı.

Bilgisayar Mühendisliği 4. sınıf Python dersi dönem projesi.

**Ekip:** Berk İÇLİ, Meriç KİRİŞOĞLU, Sergen MAKSUTLAR, Furkan ÇETİN, İbrahim AS

![Veriyi Gözat: koşullu biçimlendirme ve hücre düzenleyici](docs/screenshots/01_veriyi_gozat.png)

| ER diyagramı | SQL + grafik |
|---|---|
| ![ER diyagramı](docs/screenshots/02_er_diyagrami.png) | ![SQL ve grafik](docs/screenshots/03_sql_ve_grafik.png) |
| **Koyu tema + sorgu planı** | **Yan yana Gözat panelleri** |
| ![Koyu tema](docs/screenshots/04_koyu_tema_sorgu_plani.png) | ![Yan yana paneller](docs/screenshots/05_yan_yana_paneller.png) |

## Öne çıkanlar

- **DB4S'in temel işlevleri:**
  - veritabanı oluşturma ve açma, **Değişiklikleri Yaz / Geri Al**
  - yapı ağacı
  - tablo oluşturma ve değiştirme, indeks oluşturma
  - lazy-loading ile veri gezme ve sütun filtreleri
  - çoklu SQL sekmesi, pragmalar
  - hücre düzenleyici (metin / hex / görüntü)
  - CSV ve SQL dump içe/dışa aktarma
  - VACUUM ve bütünlük kontrolü
- **Farklılaştırıcılar:**
  - **ER diyagramı** sekmesi
  - bağlama duyarlı **SQL otomatik tamamlama**
  - **arka planda sorgu + İptal**
  - **Grafik** paneli
  - **sorgu planı** ağacı
  - **sorgu geçmişi ve favoriler**
  - **koyu/açık tema**
  - JSON / Markdown / HTML dışa aktarma
  - Bul/Değiştir ve SQL biçimlendirme
  - veritabanı istatistikleri
  - **TR/EN** arayüz
- **Sonradan eklenenler:**
  - Shift+tık ile **birden çok sütuna göre sıralama** (Türk alfabesine göre)
  - **görünüm ve tetikleyici** oluşturma pencereleri
  - **tek tuşla yedek** (`Ctrl+B`)
  - içe/dışa aktarmada **ilerleme çubuğu ve iptal**
  - Veriyi Gözat'ta **bul ve değiştir** (`Ctrl+F` / `Ctrl+H`)
- **Cila:**
  - **koşullu biçimlendirme**
  - **Tercihler** diyaloğu
  - gerçekçi Türkçe **test verisi üretici**
  - **yan yana Gözat panelleri**
  - kısayol listesi (`F1`)

Her özelliğin listesi ve nasıl deneneceği: **[FEATURES.md](FEATURES.md)**. Sunum için 5 dakikalık senaryo: **[DEMO.md](DEMO.md)**.

## Kurulum

**Gereksinimler:** Python **3.10 veya üstü** (3.11 ile geliştirildi), internet bağlantısı (ilk `pip install` için). Bağımlılıklar `requirements.txt` içinde: `PySide6`, `matplotlib`, `pytest`.

### Windows (PowerShell)

```powershell
git clone <depo-adresi> pydb-browser
cd pydb-browser
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python sample_data\create_sample_db.py      # sample_data\demo.db oluşturur
python main.py sample_data\demo.db
```

> PowerShell betik çalıştırmayı engelliyorsa (`activate` hata verirse) bir kez şunu çalıştırın:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### macOS / Linux

```bash
git clone <depo-adresi> pydb-browser && cd pydb-browser
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python sample_data/create_sample_db.py
python main.py sample_data/demo.db
```

> Linux'ta Qt için bazı sistem kütüphaneleri gerekebilir (ör. Ubuntu: `sudo apt install libxcb-cursor0`).

### Demo veritabanı

`sample_data/create_sample_db.py` Türkçe içerikli bir örnek mağaza veritabanı üretir. İçeriği:

- 7 tablo (kategoriler, ürünler, müşteriler, çalışanlar, siparişler, sipariş detayları, stok hareketleri), toplam yaklaşık 3.000 satır
- yabancı anahtarlar
- 1 görünüm, 1 indeks, 1 tetikleyici
- görsel BLOB'lar

Dosya her çalıştırmada yeniden oluşturulur. `.db` dosyaları depoya konmaz.

## Kullanım

### Başlatma

| Komut | Ne yapar |
|---|---|
| `python main.py` | Boş pencere; *Dosya > Veritabanı Aç* (`Ctrl+O`) veya *Yeni Veritabanı* (`Ctrl+N`) |
| `python main.py dosya.db` | Veritabanını doğrudan açar |
| `python main.py --smoke-test` | Pencereyi kurar, tüm özellikleri kısaca dener ve kapanır (çıkış kodu 0 = sağlam) |

Bir `.db` dosyasını pencereye sürüklemek onu açar. `.sql` dosyası SQL sekmesinde açılır, `.csv` / `.json` dosyası içe aktarmayı başlatır.

### Temel iş akışı

1. **Veritabanı Yapısı:**
   - Tablolar, görünümler, indeksler ve tetikleyiciler ağaçta gösterilir.
   - Sağ tık menüsü: *Veriyi gözat*, *Tabloyu değiştir*, *İndeks oluştur*, *Sil*, *CREATE ifadesini kopyala*.
   - *Tablo Oluştur* diyaloğu SQL'i canlı önizler.
2. **Veriyi Gözat:**
   - Tablo seçin; sütun başlıklarının altındaki filtre kutularına `>1000`, `=İzmir`, `10~20`, `NULL`, `kitap` gibi ifadeler yazın.
   - Başlığa tıklamak sıralar, çift tık hücreyi düzenler.
   - *Koşullu biçim…* değere göre renk verir; *+ Yeni panel* ikinci bir tabloyu yan yana açar.
3. **Değişiklikleri yazma:**
   - Tüm değişiklikler tek bir transaction içinde bekler ve başlıkta `*` görünür.
   - **Değişiklikleri Yaz** (`Ctrl+S`) kalıcı yapar, **Değişiklikleri Geri Al** hepsini iptal eder.
4. **SQL Çalıştır:**
   - Sorguyu yazın, `F5` / `Ctrl+Return` ile çalıştırın; `Shift+F5` yalnızca geçerli satırı çalıştırır.
   - Uzun sorguları **■ Durdur** veya `Esc` ile iptal edin.
   - `Ctrl+Space` otomatik tamamlama, `Ctrl+E` sorgu planı, `Ctrl+F` / `Ctrl+H` bul/değiştir, `Ctrl+Shift+F` biçimlendirme.
5. **Yan paneller (*Görünüm* menüsü):**
   - **Hücre Düzenle:** metin / hex / görüntü.
   - **DB Şeması**
   - **SQL Günlüğü:** kullanıcı ve uygulama sorguları ayrı.
   - **Sorgu Geçmişi:** favoriler.
   - **Grafik:** X/Y sütunu seçip çizgi, nokta veya çubuk; PNG olarak kaydetme.
6. **Araçlar:** VACUUM, bütünlük ve yabancı anahtar kontrolü, **Veritabanı İstatistikleri**, **Test Verisi Üret…**, **ER Diyagramı**.
7. **İçe / dışa aktarma (*Dosya* menüsü):**
   - CSV (ayraç, kodlama, önizleme)
   - SQL dump (şema ve/veya veri)
   - JSON / Markdown / HTML
   - Izgaralarda sağ tık: *INSERT ifadesi olarak kopyala*.

### Görünüm ve ayarlar

- *Görünüm > Tema*: Açık / Koyu.
- *Görünüm > Dil / Language*: Türkçe / English. Uygulama yeniden başlar.
- *Düzen > Tercihler…* (`Ctrl+,`): editör ve **arayüz yazı boyutu** (projeksiyon için), varsayılan CSV kodlaması, lazy-loading parça boyutu, NULL gösterim metni.
- *Yardım > Klavye Kısayolları* (`F1`): tüm kısayollar, aranabilir.
- Ayarlar QSettings'te saklanır. Günlük dosyası ve sorgu geçmişi `~/.pydbbrowser/` klasöründedir (`PYDB_DATA_DIR` ortam değişkeniyle değiştirilebilir).

## Testler ve doğrulama

```bash
python -m pytest -q                         # core + offscreen GUI testleri (262 test)
python -c "import app.ui.main_window"       # import kontrolü
QT_QPA_PLATFORM=offscreen python main.py --smoke-test   # pencereyi kurar, özellikleri dener, exit 0
```
Windows PowerShell'de smoke test: `$env:QT_QPA_PLATFORM="offscreen"; python main.py --smoke-test`

GUI testleri ekran açmadan (`offscreen`) çalışır. Gerçek kullanıcı ayarlarına ve ev klasörüne dokunmazlar. `tests/test_features_audit.py`, FEATURES.md'deki iddiaları tek tek doğrular.

## Mimari

```
app/core/   saf Python (Qt yok): DatabaseManager (elle transaction, tek kilit, merkezi SQL log),
            şema okuma, SQL bölme/çalıştırma, DDL üretimi ve tablo yeniden oluşturma,
            CSV/SQL/JSON/Markdown/HTML, pragmalar, ER modeli, otomatik tamamlama, SQL biçimlendirici,
            istatistik, koşullu biçim kuralları, test verisi üretici
app/ui/     PySide6 arayüzü: ana pencere (mixin'lere bölünmüş), 5 sekme, 5 yan panel, diyaloglar,
            temalar (app/resources/themes), tüm metinler i18n.py (+ i18n_features.py) üzerinden
tests/      pytest: core testleri + offscreen GUI testleri
```

- **Katman kuralı:** `app/core` hiçbir zaman PySide6 import etmez; tüm veritabanı mantığı GUI açmadan test edilir.
- **SQLite kuralları:** Değerler her zaman parametreyle gönderilir, tanımlayıcılar `quote_identifier` ile tırnaklanır. `executescript` kullanılmaz. Uzun sorgular ayrı bir thread'de, tek kilit altında çalışır.
- Ayrıntılı kurallar ve klasör yapısı: [AGENTS.md](AGENTS.md).
