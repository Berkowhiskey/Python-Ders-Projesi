# AGENTS.md — PyDB Browser (DB Browser for SQLite klonu)

> Bu dosya, bu repoda çalışan **tüm yapay zekâ kodlama ajanları** (Claude Code, Codex, Cursor, Copilot, Gemini CLI vb.) ve ekip üyeleri için tek doğru kaynaktır. Koda dokunmadan önce baştan sona oku. Kurallarla çelişen bir istek gelirse, kullanıcıya sor.

---

## 1. Proje Özeti

- **Ne:** Python ile yazılmış, [DB Browser for SQLite](https://sqlitebrowser.org) (DB4S) benzeri bir **masaüstü** SQLite veritabanı yönetim aracı.
- **Bağlam:** Bilgisayar Mühendisliği 4. sınıf seçmeli Python dersi dönem projesi. 5 kişilik ekip. Ürün birebir kopya değil; **benzer ve çalışan** bir ürün.
- **Puanlama mantığı (ÖNEMLİ):** Hoca, aynı ürünü klonlayan başka bir grupla bizi **özellik (feature) bazında** kıyaslayacak. Bu yüzden:
  1. Uygulama **her zaman çalışır durumda** olmalı (çöken bir özellik, hiç olmayan özellikten daha kötüdür).
  2. Özellik sayısı ve **görünür** kalite önemli. Az ama sağlam > çok ama kırık.
  3. Her özellik `FEATURES.md` dosyasında işaretlenmeli (sunumda kanıt olarak gösterilecek).
- **Süre:** Sunum çok yakın. Faz faz ilerle; her faz sonunda çalışan bir sürüm commit'lenmeli.
- **Kapsam dışı:** Deploy, paketleme zorunlu değil, kullanıcı hesabı, ağ/uzak sunucu (DB4S'teki DBHub.io "Remote" özelliği), SQLCipher şifreleme.

## 2. Referans: Orijinal DB4S'te Neler Var?

Klonladığımız ürünün yapısı (araştırma özeti):

- **Araç çubuğu:** New Database, Open Database, Write Changes, Revert Changes (+ Open Project / Save Project).
- **4 ana sekme:** `Database Structure`, `Browse Data`, `Edit Pragmas`, `Execute SQL`.
- **Sağ paneller (dock):** `Edit Database Cell`, `DB Schema`, `SQL Log`, `Plot`, `Remote`.
- **Temel yetenekler:** veritabanı oluşturma ve küçültme (VACUUM); tablo oluşturma/değiştirme/silme; index oluşturma/silme; kayıt görüntüleme/ekleme/düzenleme/silme; sıralama ve arama/filtre; CSV ve SQL dump içe/dışa aktarma; SQL sorgu çalıştırma; uygulamanın çalıştırdığı tüm SQL'in log'u; tablo/sorgu verisinden basit grafik.
- **Yeni sürümlerdeki (3.12–3.13) dikkat çeken özellikler:** çoklu sütuna göre sıralama, koşullu biçimlendirme (conditional formatting), uzun sorguları ayrı thread'de çalıştırıp iptal edebilme, SQL editörde yorum satırı/bul-değiştir, JSON export, koyu/açık tema, birden fazla Browse sekmesi, çoklu SQL sekmesi, genişletilmiş klavye kısayolları.
- Güncel sürüm: 3.13.1 (Ekim 2024). Orijinal ürün Qt (C++) ile yazılmış — biz de Qt'nin Python bağlayıcısını kullanıyoruz, bu yüzden arayüz mantığı doğal olarak benzer olacak.

## 3. Teknoloji Yığını (DEĞİŞTİRME)

| Katman | Seçim | Not |
|---|---|---|
| Dil | **Python 3.10+** | Ekip Windows kullanıyor; kod platform bağımsız olmalı. |
| GUI | **PySide6** (Qt 6) | `PyQt` değil, **PySide6** kullan. |
| Veritabanı | Standart kütüphane **`sqlite3`** | `QtSql` modülünü **kullanma**; tüm DB erişimi `app/core` üzerinden. |
| Grafik | **matplotlib** (`FigureCanvasQTAgg`) | Sadece Plot paneli için. |
| Test | **pytest** | Core katmanı için zorunlu. (`pytest-qt` opsiyonel.) |
| Lint/format | **ruff** (opsiyonel ama önerilir) | `ruff check .` ve `ruff format .` |

Yeni bir bağımlılık eklemeden önce kullanıcıya sor. `requirements.txt` her zaman güncel olmalı.

## 4. Klasör Yapısı

```
.
├── AGENTS.md                # bu dosya (kurallar)
├── CLAUDE.md                # Claude Code için -> AGENTS.md'yi içe aktarır
├── README.md                # kurulum, çalıştırma, ekran görüntüleri
├── FEATURES.md              # özellik kontrol listesi (sunum için kanıt)
├── requirements.txt
├── .gitignore
├── main.py                  # giriş noktası: `python main.py [dosya.db]`
├── app/
│   ├── __init__.py          # __version__, APP_NAME, TEAM_MEMBERS (Hakkında diyaloğu)
│   ├── core/                # ❗ Qt İMPORT EDİLMEZ — saf Python, test edilebilir
│   │   ├── database.py      # DatabaseManager: aç/oluştur/kapat, transaction, write/revert
│   │   ├── schema.py        # introspection: tablolar, view, index, trigger, sütunlar, FK
│   │   ├── query.py         # çoklu ifade çalıştırma, sonuç nesneleri, süre ölçümü
│   │   ├── table_ops.py     # CREATE/ALTER/DROP TABLE, CREATE/DROP INDEX, SQL üretimi
│   │   ├── browse.py        # Browse Data: filtre ifadesi → SQL, sayfalı SELECT, rowid/PK ile satır düzenleme
│   │   ├── table_defs.py    # ColumnDef/TableDef/IndexDef + CREATE TABLE ayrıştırıcı (table_ops yeniden dışa aktarır)
│   │   ├── er_model.py      # ER diyagramı modeli (tablolar + FK ilişkileri) ve otomatik yerleşim
│   │   ├── import_export.py # CSV ve SQL dump içe/dışa aktarma
│   │   ├── formats.py       # JSON (içe+dışa), Markdown, HTML dışa aktarma; INSERT üretimi
│   │   ├── completion.py    # SQL anahtar kelimeleri + otomatik tamamlama mantığı (takma adlar)
│   │   ├── text_tools.py    # bul/değiştir, yorum satırı aç/kapat, basit SQL biçimlendirici
│   │   ├── plot_data.py     # Plot paneli için veri hazırlama (sayı/tarih/kategori ekseni)
│   │   ├── stats.py         # veritabanı istatistikleri
│   │   ├── cond_format.py   # koşullu biçimlendirme kuralları (filtre söz dizimi)
│   │   ├── fake_data.py     # test verisi üretici (sütun adı/tipine göre Türkçe veri)
│   │   ├── pragmas.py       # pragma okuma/yazma
│   │   ├── view_ops.py      # görünüm ve tetikleyici oluşturma + deneme derlemesi
│   │   ├── find_replace.py  # Browse Data içinde bul/değiştir
│   │   ├── backup.py        # tek tuşla yedek (SQLite backup API)
│   │   ├── progress.py      # ilerleme bildirimi, iptal, güvenli dosya yazma
│   │   ├── history.py       # sorgu geçmişi (JSON dosyada kalıcı)
│   │   └── utils.py         # quote_identifier, split_sql_statements, app_data_dir, vb.
│   ├── ui/
│   │   ├── main_window.py   # QMainWindow, dock'lar, sekmeler, dosya işlemleri
│   │   ├── main_menus.py    # menü/aksiyon/toolbar kurulumu (mixin); main_actions.py: DB işlemleri (mixin)
│   │   ├── main_features.py # Faz 2 pencere işlemleri: tema, geçmiş, tamamlama, grafik, dil, yardım (mixin)
│   │   ├── format_actions.py # JSON/Markdown/HTML dışa aktarma, JSON içe aktarma (mixin)
│   │   ├── query_worker.py  # QThread ile arka planda SQL çalıştırma + iptal (F24)
│   │   ├── progress.py      # uzun içe/dışa aktarmalar için ilerleme penceresi + İptal
│   │   ├── theme.py         # açık/koyu tema: Fusion paleti + QSS + editör renkleri
│   │   ├── preferences.py   # Tercihler (yazı boyutları, CSV kodlaması, parça boyutu, NULL metni)
│   │   ├── app_settings.py  # settings() -> QSettings("PyDBBrowser", "PyDBBrowser")
│   │   ├── tabs/            # structure_tab.py, browse_tab.py, sql_tab.py (+ sql_page.py), pragmas_tab.py, er_tab.py,
│   │   │                    # browse_area.py (yan yana Gözat panelleri)
│   │   ├── dialogs/         # create_table, create_index, create_view (görünüm + tetikleyici), import_csv, export, results, stats_dialog,
│   │   │                    # help_dialogs (kısayollar + hakkında), preferences_dialog,
│   │   │                    # cond_format_dialog, fake_data_dialog
│   │   ├── widgets/         # sql_editor.py (highlighter + satır no), edit_cell_dock.py,
│   │   │                    # schema_dock.py, sql_log_dock.py, plot_dock.py, er_diagram.py,
│   │   │                    # history_dock.py, sql_completer.py, find_bar.py, grid_copy.py, filter_header.py,
│   │   │                    # browse_find_bar.py
│   │   ├── models/          # sqlite_table_model.py (QAbstractTableModel, lazy loading)
│   │   └── i18n.py          # arayüz metinleri (TR/EN); Faz 2 metinleri i18n_features.py'de
│   └── resources/
│       ├── themes/          # light.qss, dark.qss
│       └── icons/           # (opsiyonel) svg ikonlar
├── docs/screenshots/        # README ekran görüntüleri
├── DEMO.md                  # 5 dakikalık sunum senaryosu
├── sample_data/
│   └── create_sample_db.py  # demo veritabanı üretir (Chinook benzeri, Türkçe içerik)
└── tests/
    ├── conftest.py          # geçici (tmp_path) veritabanı + GUI (qapp, window) fixture'ları
    ├── test_features_audit.py # FEATURES.md iddialarının denetimi
    └── test_*.py
```

**Katman kuralı (en önemli mimari kural):** `app/core/` içindeki hiçbir dosya `PySide6` import etmez. UI, core'u çağırır; core UI'ı bilmez. Core, sinyal yerine düz Python dönüş değerleri / exception / callback kullanır. Böylece tüm veritabanı mantığı pytest ile GUI açmadan test edilir.

## 5. Özellik Listesi ve Fazlar

Önceliklendirme: **P0** = olmazsa olmaz (DB4S eşdeğeri), **P1** = rakibi geçmemizi sağlayacak farklılaştırıcılar, **P2** = cila / zaman kalırsa. Her özellik bitince `FEATURES.md`'de `[x]` yapılır.

### Faz 1 — Çekirdek (P0) · Hedef: DB4S'in temel işlevleri çalışıyor

| ID | Özellik | Kabul kriteri |
|---|---|---|
| F01 | Yeni / Aç / Kapat, son açılan dosyalar | QSettings ile son 10 dosya; komut satırından `python main.py x.db`; pencereye sürükle-bırak ile açma |
| F02 | Write Changes / Revert Changes | Tüm değişiklikler transaction içinde; Ctrl+S yazar, Revert geri alır; kaydedilmemiş değişiklik varsa başlıkta `*` ve kapatırken soru sorulur |
| F03 | Database Structure sekmesi | Tablolar/View'lar/Index'ler/Trigger'lar ağaç görünümünde; sütun adı, tip ve CREATE ifadesi görünür; sağ tık: Browse, Modify, Delete, Copy CREATE |
| F04 | Create Table diyaloğu | Sütun ızgarası: ad, tip, NN, PK, AI, Unique, Default, Check; **canlı SQL önizleme**; yukarı/aşağı taşıma |
| F05 | Modify Table | Tablo yeniden adlandırma, sütun ekle/yeniden adlandır/sil (`ALTER TABLE`). Desteklenmeyen değişiklikler için SQLite'ın "yeni tablo oluştur → kopyala → eskisini sil → yeniden adlandır" yöntemi |
| F06 | Silme | Tablo/view/index/trigger silme, onay diyaloğu ile |
| F07 | Create Index diyaloğu | Tablo, sütun(lar), UNIQUE, ASC/DESC seçimi, SQL önizleme |
| F08 | Browse Data sekmesi | Tablo seçici; **lazy loading** ile büyük tablolar; hücrede düzenleme; NULL gri-italik gösterilir; satır ekle/sil; başlığa tıklayarak sıralama; **sütun başına filtre satırı** (`>10`, `=x`, `abc` → LIKE); durum çubuğunda satır sayısı |
| F09 | Execute SQL sekmesi | Sözdizimi renklendirmeli editör + satır numarası; **F5/Ctrl+Enter** hepsini, **Shift+F5** seçili/mevcut satırı çalıştırır; sonuç ızgarası; mesaj paneli (etkilenen satır, süre ms, hata ve hatanın olduğu ifade); **çoklu SQL sekmesi**; .sql aç/kaydet |
| F10 | Edit Pragmas sekmesi | foreign_keys, journal_mode, synchronous, user_version, cache_size, auto_vacuum, encoding (salt okunur), page_size (salt okunur); Save butonu |
| F11 | DB Schema ve SQL Log panelleri | Schema dock: ağaç (salt görüntüleme). SQL Log: "Kullanıcı" ve "Uygulama" sorguları ayrı filtrelenir, zaman damgalı |
| F12 | Edit Cell paneli | Seçili hücreyi büyük editörde düzenle; Text / Hex / Image (BLOB önizleme) modları; NULL yap; dosyadan içe aktar / dosyaya dışa aktar |
| F13 | CSV içe/dışa aktarma | İçe aktarma sihirbazı: başlık satırı, ayraç, tırnak, kodlama (UTF-8, UTF-8-BOM, cp1254), önizleme, yeni tabloya veya mevcut tabloya ekleme. Dışa aktarma: tablo veya sorgu sonucu |
| F14 | SQL dump içe/dışa aktarma | Tüm DB veya seçili tablolar; sadece şema / şema+veri seçeneği |
| F15 | Araçlar menüsü | Compact (VACUUM), Integrity Check, Foreign Key Check — sonuçlar diyalogda |

### Faz 2 — Farklılaştırıcılar (P1) · Hedef: rakip gruptan belirgin şekilde fazlası

| ID | Özellik | Kabul kriteri |
|---|---|---|
| F16 | Plot paneli | Tablo veya sorgu sonucundan X ve Y sütun(lar)ı seç; çizgi / nokta / bar; PNG olarak kaydet |
| F17 | Ek export formatları | JSON (dışa + içe), Markdown tablo, HTML tablo; ızgaradan seçimi "INSERT ifadesi olarak kopyala" |
| F18 | Koyu / Açık tema | Menüden anında geçiş, tercih QSettings'te saklanır; editör renkleri de temaya uyar |
| F19 | Sorgu geçmişi ve favoriler | Çalıştırılan her sorgu kalıcı kaydedilir; aranabilir liste; çift tıkla editöre getir; favori/snippet kaydetme |
| F20 | SQL otomatik tamamlama | Anahtar kelimeler + o anki DB'deki tablo ve sütun adları (QCompleter) |
| F21 | Editör geliştirmeleri | Bul/Değiştir (Ctrl+F / Ctrl+H), yorum satırı aç/kapat (Ctrl+/), SQL biçimlendirme (basit) |
| F22 | **ER Diyagramı** | Tablolar kutu olarak, foreign key'ler ok olarak (QGraphicsScene); kutular sürüklenebilir; PNG export. *Sunumda "wow" etkisi yüksek.* |
| F23 | EXPLAIN QUERY PLAN görünümü | Sorgu planını ağaç olarak göster |
| F24 | Arka planda sorgu + İptal | Uzun sorgular QThread'de; İptal butonu `connection.interrupt()` çağırır; arayüz donmaz |
| F25 | Veritabanı istatistikleri | Dosya boyutu, sayfa sayısı/boyutu, tablo başına satır sayısı, index sayısı — bir diyalog/panelde |
| F26 | TR / EN dil seçimi | Tüm görünür metinler `app/ui/i18n.py` üzerinden; menüden dil değişimi (yeniden başlatma kabul edilebilir) |
| F27 | Klavye kısayolları & Yardım | Kısayol listesi diyaloğu, Hakkında diyaloğu (ekip üyeleri adlarıyla) |

### Faz 3 — Cila ve Sunum Hazırlığı (P2)

| ID | Özellik |
|---|---|
| F28 | Koşullu biçimlendirme (Browse Data'da değere göre hücre rengi) |
| F29 | Tercihler diyaloğu (yazı tipi boyutu, varsayılan CSV kodlaması, lazy-load parça boyutu, NULL gösterim metni) |
| F30 | Test verisi üretici (seçili tabloya sütun tiplerine göre N adet sahte satır) |
| F31 | Çoklu Browse sekmesi (iki tabloyu yan yana gezme) |
| F32 | README (ekran görüntüleriyle), `FEATURES.md` tamamlanmış, `DEMO.md` (sunumda izlenecek 5 dakikalık demo senaryosu) |

> Fazların bittiği yerde zaman kalırsa listede olmayan bir fikri eklemeden önce kullanıcıya öner, onay al.

## 6. Kodlama Kuralları

- **Dil:** Kod, değişken, fonksiyon, sınıf, commit mesajı ve kod yorumları **İngilizce**. Arayüz metinleri `i18n.py` üzerinden (varsayılan **Türkçe**). Doküman dosyaları (README, FEATURES, DEMO) Türkçe.
- **Stil:** PEP 8, type hint zorunlu (public fonksiyonlarda), kısa docstring. Dosya başına tek ana sorumluluk; ~400 satırı geçen dosyaları böl.
- **İsimlendirme:** modüller `snake_case.py`, sınıflar `PascalCase`, Qt slot'ları `_on_<olay>` (ör. `_on_execute_clicked`).
- **Yollar:** `pathlib.Path` kullan, string birleştirme ile yol oluşturma. Dosyaları her zaman `encoding="utf-8"` ile aç (CSV'de BOM için `utf-8-sig` seçeneği sun). Türkçe karakterler (ğüşıöç İ) her yerde çalışmalı.
- **Ayarlar:** `QSettings("PyDBBrowser", "PyDBBrowser")` — sadece UI katmanında.
- **Hata yönetimi:** Uygulama **asla çökmemeli**. `sqlite3.Error` yakalanır, kullanıcıya anlaşılır `QMessageBox` ile gösterilir ve SQL Log'a yazılır. `main.py` içinde global `sys.excepthook` ile beklenmeyen hatalar diyalogda gösterilir + `logging` ile kaydedilir.
- **UI donmamalı:** Büyük veri asla tek seferde belleğe alınmaz (bkz. Bölüm 7).

## 7. SQLite Kuralları ve Bilinen Tuzaklar (MUTLAKA OKU)

1. **SQL injection / tırnaklama:**
   - **Değerler** daima parametre ile: `cur.execute("... WHERE id = ?", (value,))`. Değerleri f-string ile SQL'e gömmek **yasak**.
   - **Tanımlayıcılar** (tablo/sütun adı) parametre olamaz → her zaman `utils.quote_identifier(name)` kullan: `'"' + name.replace('"', '""') + '"'`. Boşluklu, Türkçe karakterli, `"` içeren tablo adlarıyla test et.
2. **Transaction modeli (Write/Revert):** Bağlantıyı `sqlite3.connect(path, isolation_level=None)` ile aç (otomatik transaction kapalı) ve transaction'ı `DatabaseManager` elle yönetsin: ilk değiştirici işlemden önce `BEGIN`, Write'ta `COMMIT`, Revert'te `ROLLBACK`. "Kaydedilmemiş değişiklik var mı?" bilgisinin tek doğru kaynağı `conn.in_transaction`'dır (kullanıcı SQL sekmesinde kendisi `BEGIN/COMMIT` yazsa bile durum doğru kalır).
3. **`executescript()` KULLANMA** (SQL dump içe aktarma hariç ve sadece kullanıcı onayıyla): Önce otomatik `COMMIT` yapar, Revert'i bozar. Çoklu ifadeleri `utils.split_sql_statements()` ile böl (`sqlite3.complete_statement` kullanarak; string ve yorum içindeki `;` karakterlerine dikkat) ve tek tek `execute()` et. Hata olursa hangi ifadede olduğunu bildir.
4. **Transaction içinde çalışmayan komutlar:** `VACUUM`, `PRAGMA foreign_keys=...`, `PRAGMA journal_mode=...` transaction içinde çalışmaz/etkisizdir. Bunları çalıştırmadan önce bekleyen değişiklik varsa kullanıcıya "Önce değişiklikler yazılsın mı?" diye sor.
5. **Browse Data düzenleme:** Satırları `rowid` ile hedefle (`SELECT rowid, * ...`, `UPDATE ... WHERE rowid = ?`). `WITHOUT ROWID` tablolarda primary key sütunlarını kullan. **View'lar salt okunur** gösterilir (düzenleme kapalı).
6. **Lazy loading:** `QAbstractTableModel` içinde `canFetchMore/fetchMore` ile 1000'lik parçalar (`LIMIT ? OFFSET ?`). Toplam satır sayısı ayrı bir `SELECT COUNT(*)` ile. Filtre/sıralama SQL tarafında (`WHERE` / `ORDER BY`) yapılır, Python'da değil.
7. **BLOB:** `bytes` olarak gelir; ızgarada `BLOB (n bytes)` veya görüntüyse küçük ikon göster; asla `str()` ile dökme.
8. **Thread güvenliği:** sqlite3 bağlantısı varsayılan olarak oluşturulduğu thread'e bağlıdır. F24 (arka plan sorgu) için bağlantıyı `check_same_thread=False` ile aç ve **tüm erişimi tek bir `threading.Lock`** üzerinden yap; aynı anda iki thread DB'ye dokunmasın. Worker'dan UI'a sadece Qt sinyalleriyle veri gönder.
9. **Foreign keys:** SQLite'ta varsayılan kapalıdır. Açılışta `PRAGMA foreign_keys` değerini oku ve Pragmas sekmesinde göster; kullanıcı açabilsin.
10. **Şema yenileme:** Her DDL (CREATE/ALTER/DROP) sonrası — SQL sekmesinden çalıştırılanlar dahil — tüm şema görünümleri (Structure, Schema dock, Browse tablo listesi, otomatik tamamlama) tek bir `schema_changed` sinyaliyle yenilenir.
11. **SQL Log:** Uygulamanın arka planda çalıştırdığı her SQL (`DatabaseManager` üzerinden) "Application" olarak, kullanıcının SQL sekmesinde yazdıkları "User" olarak loglanır. Log'lama tek bir noktada (`DatabaseManager.execute`) yapılır.

## 8. Test ve Doğrulama

Her görev sonunda, işin bittiğini söylemeden önce **şunları çalıştır**:

```bash
python -m pytest -q                                  # tüm testler geçmeli
python -c "import app.ui.main_window"                # import hatası yok
QT_QPA_PLATFORM=offscreen python main.py --smoke-test  # pencereyi kur, 1 sn sonra kapan, exit code 0
```
(Windows PowerShell'de: `$env:QT_QPA_PLATFORM="offscreen"; python main.py --smoke-test`)

- `main.py` bir `--smoke-test` bayrağını desteklemeli: ana pencereyi (ve mümkünse örnek DB'yi açarak tüm sekmeleri) oluşturup `QTimer.singleShot` ile kapanır.
- `app/core` içindeki her public fonksiyonun en az bir testi olmalı. Testler `tmp_path` altında geçici DB kullanır; repodaki dosyalara yazmaz.
- Test edilmesi zorunlu senaryolar: Write/Revert, çoklu ifade bölme (string içinde `;`, `--` ve `/* */` yorumları), tuhaf tablo adları (`"my table"`, `"çalışan_bilgileri"`, `a"b`), CSV round-trip (Türkçe karakter), SQL dump round-trip, CREATE TABLE SQL üretimi, filtre ifadesinin SQL'e dönüşümü.
- GUI'yi elle test edemiyorsan bunu açıkça söyle; "çalışıyor" diye varsayma.
- Uygulamanın kalıcı dosyaları (log, sorgu geçmişi) `utils.app_data_dir()` altındadır (varsayılan `~/.pydbbrowser`). Testler ve `--smoke-test` bu klasörü `PYDB_DATA_DIR` ortam değişkeniyle geçici bir dizine yönlendirir; QSettings de geçici INI'ye yönlendirilir. Gerçek kullanıcı dosyalarına test sırasında asla yazılmaz.
- Kodda kullanılan her `t("anahtar")` hem TR hem EN olarak `i18n.py`/`i18n_features.py`'de bulunmalı (`tests/test_i18n.py` kontrol eder).

## 9. Git ve İş Akışı

- Ana dal: `main`. Ekip üyeleri kendi özelliklerini `feature/<kısa-ad>` dallarında geliştirir, PR ile birleştirir.
- **Conventional Commits:** `feat: add CSV import wizard`, `fix: handle quotes in table names`, `docs:`, `test:`, `refactor:`, `chore:`.
- Küçük ve anlamlı commit'ler: her özellik (F-ID) en az bir commit. Mesajda ID belirt: `feat(F08): lazy loading in browse tab`.
- **Ajanlar `git push` yapmaz**, force-push ve history yeniden yazma yapmaz; push'u ekip üyesi yapar. Commit atmak serbest (her fazın sonunda mutlaka).
- `.gitignore` şunları içermeli: `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/`, `*.db`, `*.sqlite`, `*.sqlite3`, `*.db-journal`, `*.db-wal`, `*.db-shm`, `.idea/`, `.vscode/`, `dist/`, `build/`. (Örnek DB repoya konmaz; `sample_data/create_sample_db.py` ile üretilir.)

## 10. Kurulum (README'ye de yazılacak)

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

## 11. Ajanlar İçin Çalışma Prensipleri

1. **Önce plan, sonra kod:** Büyük bir faza başlamadan kısa bir plan çıkar (hangi dosyalar, hangi sıra). Bir fazı alt adımlara böl ve her alt adım sonunda uygulamanın açıldığını doğrula.
2. **Çalışan uygulamayı asla kırma.** Bir özellik bitmeyecekse menüde gizle veya "yakında" diye devre dışı bırak; yarım kod `main`'e girmesin.
3. **`FEATURES.md`'yi güncel tut:** Biten her F-ID için `[x]`, kısa açıklama ve nasıl deneneceği (menü yolu / kısayol).
4. Bu dosyadaki kurallarla çelişen bir şey yapman gerekirse, yapmadan önce kullanıcıya sor. Mimari kararları (Bölüm 3-4) kendi başına değiştirme.
5. Yeni bir kalıcı karar alınırsa (ör. yeni bir konvansiyon) bu dosyaya ekle ve kullanıcıya bildir.
6. Görev sonunda kısa rapor ver: ne yapıldı, hangi F-ID'ler bitti, testlerin sonucu, bilinen eksikler.
