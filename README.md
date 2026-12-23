# PyDB Browser

Python + PySide6 ile yazılmış, [DB Browser for SQLite](https://sqlitebrowser.org) benzeri masaüstü SQLite yönetim aracı.

## Kurulum

```powershell
# Windows
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python sample_data\create_sample_db.py   # sample_data\demo.db oluşturur
python main.py sample_data\demo.db
```

```bash
# macOS / Linux
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python sample_data/create_sample_db.py && python main.py sample_data/demo.db
```

## Testler ve doğrulama

```bash
python -m pytest -q                         # core + offscreen GUI testleri
python -c "import app.ui.main_window"       # import kontrolü
QT_QPA_PLATFORM=offscreen python main.py --smoke-test   # pencereyi kurar, sekmeleri dener, exit 0
```
(Windows PowerShell: `$env:QT_QPA_PLATFORM="offscreen"; python main.py --smoke-test`)

## Öne çıkanlar

- **DB4S'in temel işlevleri (Faz 1):** veritabanı aç/oluştur, Yaz / Geri Al, yapı ağacı, tablo oluştur/değiştir, indeks, lazy-loading ile veri gezme ve sütun filtreleri, çoklu SQL sekmesi, pragmalar, hücre düzenleyici (metin/hex/görüntü), CSV ve SQL dump içe/dışa aktarma, VACUUM / bütünlük kontrolü.
- **Farklılaştırıcılar (Faz 2):**
  - **ER diyagramı** sekmesi: sürüklenebilir tablolar, FK okları, PNG/SVG
  - **koyu/açık tema**
  - **sorgu geçmişi ve favoriler**
  - bağlama duyarlı **SQL otomatik tamamlama**
  - **arka planda sorgu + İptal**
  - **Grafik** paneli
  - JSON / Markdown / HTML dışa aktarma, INSERT olarak kopyalama
  - **Bul/Değiştir**, yorum satırı ve **SQL biçimlendirme**
  - **sorgu planı** ağacı
  - **veritabanı istatistikleri**
  - **TR/EN** dil seçimi
  - **kısayol listesi** (`F1`)

Ayrıntılar ve her özelliğin nasıl deneneceği: [FEATURES.md](FEATURES.md).

## Mimari

- `app/core/` — saf Python (Qt yok): `DatabaseManager` (elle transaction yönetimi, tek kilit, merkezi SQL log), şema okuma, SQL bölme/çalıştırma, DDL üretimi, CSV/SQL dump/JSON/Markdown/HTML, pragmalar, ER modeli ve yerleşimi, otomatik tamamlama, SQL biçimlendirici, istatistikler. pytest ile GUI açmadan test edilir.
- `app/ui/` — PySide6 arayüzü: ana pencere (mixin'lere bölünmüş), 5 sekme, 5 panel (Hücre Düzenle, DB Şeması, SQL Günlüğü, Sorgu Geçmişi, Grafik), diyaloglar. Tüm metinler `app/ui/i18n.py` (+ `i18n_features.py`) üzerinden; temalar `app/resources/themes/`.
- Değişiklikler daima bir transaction içinde tutulur; **Değişiklikleri Yaz** (`Ctrl+S`) kalıcı yapar, **Geri Al** iptal eder. Uzun sorgular ayrı bir thread'de çalışır (`Esc` ile iptal).
- Kullanıcı verileri (log, sorgu geçmişi): `~/.pydbbrowser/` (`PYDB_DATA_DIR` ile değiştirilebilir).
