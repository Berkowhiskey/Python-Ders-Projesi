# PyDB Browser — Özellik Listesi

Sunumda kanıt olarak kullanılır. Biten her özellik `[x]` ile işaretlenir; yanında nasıl deneneceği (menü yolu / kısayol) yazılır.

**Doğrulama:** İşaretli her madde otomatik testlerle desteklenir: 262 test (core + offscreen GUI). `tests/test_features_audit.py` bu dosyadaki ayrıntıları tek tek dener: sürükle-bırak, kısayollar, Hücre Düzenle modları, CSV/dump seçenekleri, komut satırı… Ayrıca `python main.py --smoke-test` her özelliği kısaca çalıştırır. Son denetim: 28.12.2026.

Demo veritabanı: `python sample_data/create_sample_db.py` → `python main.py sample_data/demo.db`

## Faz 1 — Çekirdek (P0)

- [x] **F01** Yeni / Aç / Kapat, son açılan dosyalar
  - *Dosya > Yeni Veritabanı* (`Ctrl+N`, ardından Tablo Oluştur açılır), *Dosya > Veritabanı Aç* (`Ctrl+O`), *Dosya > Veritabanını Kapat* (`Ctrl+W` / `Ctrl+F4`), *Çıkış* (`Ctrl+Q`)
  - *Dosya > Son Açılanlar*: son 10 dosya (QSettings), "Listeyi temizle"
  - Komut satırı: `python main.py dosya.db`
  - Pencereye sürükle-bırak: `.db` açar, `.sql` SQL sekmesinde açar, `.csv` içe aktarma sihirbazını, `.json` JSON içe aktarmayı başlatır
- [x] **F02** Write Changes / Revert Changes
  - *Dosya > Değişiklikleri Yaz* (`Ctrl+S`) ve *Değişiklikleri Geri Al* (araç çubuğunda da var)
  - Tüm değişiklikler tek transaction içinde; kaydedilmemiş değişiklik varsa başlıkta `*`, kapatırken / başka dosya açarken Kaydet–Vazgeç–İptal sorusu
  - SQL sekmesinde elle yazılan `BEGIN`/`COMMIT` da durumu doğru günceller
- [x] **F03** Database Structure sekmesi
  - *Veritabanı Yapısı* sekmesi: Tablolar / Görünümler / İndeksler / Tetikleyiciler ağacı; sütun adı, tipi ve CREATE ifadesi
  - Sağ tık: Veriyi gözat, Tabloyu değiştir, İndeks oluştur, Sil, CREATE ifadesini kopyala; çift tık → Browse Data
- [x] **F04** Create Table diyaloğu
  - *Düzen > Tablo Oluştur* veya Yapı sekmesindeki **Tablo Oluştur** butonu
  - Sütun ızgarası: Ad, Tür (açılır liste), NN, PK, AI, U, Varsayılan, CHECK, Yabancı anahtar (`tablo(sütun)`), WITHOUT ROWID
  - **Canlı SQL önizleme**, alan ekle/kaldır, yukarı/aşağı taşı, hatalı tanımda OK kapalı ve hata mesajı
- [x] **F05** Modify Table
  - Yapı sekmesinde tablo seç → **Tabloyu Değiştir** (veya sağ tık)
  - Yeniden adlandırma, sütun ekle/yeniden adlandır/sil `ALTER TABLE` ile; tip değişikliği, sıralama, kısıt değişikliği gibi diğer durumlarda SQLite'ın "yeni tablo → kopyala → eskisini sil → yeniden adlandır" yöntemi (indeks ve tetikleyiciler geri yüklenir, savepoint içinde, Geri Al ile geri alınabilir)
- [x] **F06** Silme (tablo/view/index/trigger)
  - Yapı sekmesi → **Sil** butonu, sağ tık "Sil" veya *Düzen > Nesneyi Sil*; onay diyaloğu ile
- [x] **F07** Create Index diyaloğu
  - *Düzen > İndeks Oluştur* / Yapı sekmesi **İndeks Oluştur**: tablo, sütunlar (işaretle), ASC/DESC, UNIQUE, kısmi indeks koşulu (WHERE), SQL önizleme
- [x] **F08** Browse Data sekmesi
  - *Veriyi Gözat* sekmesi: tablo seçici; 1000'lik parçalarla **lazy loading** (`siparis_detaylari` tablosunda kaydırarak görülebilir)
  - Hücreye çift tıklayıp düzenleme; NULL gri-italik; BLOB `Görüntü (n bayt)` + küçük resim
  - **Yeni kayıt** / **Kaydı sil** butonları; başlığa tıklayarak sıralama (SQL `ORDER BY`)
  - **Sütun başına filtre satırı** (Türkçe harflerde büyük/küçük duyarsız, `%` joker): `abc` (içerir), `=abc`, `>10`, `<=5`, `<>3`, `10~20` (arasında), `NULL`, `NOT NULL` (SQL `WHERE`)
  - Satır sayısı panelde ve durum çubuğunda; görünümler (view) salt okunur; `Ctrl+C` seçili hücreleri kopyalar; `F5` yeniler
- [x] **F09** Execute SQL sekmesi
  - *SQL Çalıştır* sekmesi: sözdizimi renklendirme + satır numarası + geçerli satır vurgusu
  - `F5` / `Ctrl+Return` / `Ctrl+R` tümünü (veya seçimi), `Shift+F5` seçili/geçerli satırı çalıştırır
  - Sonuç ızgarası + mesaj paneli (dönen/etkilenen satır, süre ms, hata ve hatanın olduğu satır kırmızı vurgulanır)
  - **Çoklu SQL sekmesi** (`+` butonu veya `Ctrl+T`), **SQL aç / Kaydet / Farklı kaydet** (.sql), **Sonucu dışa aktar ▾** (CSV / JSON / Markdown / HTML)
- [x] **F10** Edit Pragmas sekmesi
  - *Pragma Düzenle* sekmesi: foreign_keys, journal_mode, synchronous, user_version, cache_size, auto_vacuum, encoding (salt okunur), page_size (salt okunur); **Kaydet** / **Geri al** (seçenekler büyük/küçük harf duyarsız eşleşir)
  - Transaction içinde çalışmayan pragmalar için önce "değişiklikler yazılsın mı?" sorulur
- [x] **F11** DB Schema ve SQL Log panelleri
  - *Görünüm* menüsünden açılıp kapanır. **DB Şeması**: salt okunur ağaç (sütunlar ve tipleri, PK işareti)
  - **SQL Günlüğü**: "Kullanıcı" / "Uygulama" / "Tümü" filtresi, milisaniyeli zaman damgası, hatalar işaretli; Temizle
- [x] **F12** Edit Cell paneli
  - **Hücre Düzenle** paneli: Browse Data'da seçili hücre; Metin / Hex / Görüntü modları (BLOB görüntü önizleme, `urunler.gorsel`)
  - **Uygula** (`Ctrl+Return`), **NULL yap**, **Dosyadan içe aktar**, **Dosyaya dışa aktar**
- [x] **F13** CSV içe/dışa aktarma
  - *Dosya > İçe Aktar > CSV dosyasından tablo*: başlık satırı, ayraç (otomatik tahmin), tırnak, kodlama (UTF-8, UTF-8-BOM, cp1254, latin-1), boşları NULL say, canlı önizleme, yeni tablo (tip tahmini) veya mevcut tabloya ekleme
  - *Dosya > Dışa Aktar > Tabloyu CSV olarak*: tablo/görünüm, ayraç, tırnak, kodlama, satır sonu; sorgu sonucu için SQL sekmesindeki **Sonucu dışa aktar ▾ > CSV olarak**
- [x] **F14** SQL dump içe/dışa aktarma
  - *Dosya > Dışa Aktar > Veritabanını SQL dosyası olarak*: tüm tablolar veya seçili tablolar; şema+veri / yalnızca şema / yalnızca veri; indeks/tetikleyici/görünümleri dahil etme
  - *Dosya > İçe Aktar > SQL dosyasından veritabanı*: ifade ifade çalıştırılır (executescript yok), hata olursa satır numarası bildirilir ve tüm içe aktarma geri alınır; açık DB yoksa yeni DB oluşturur
- [x] **F15** Araçlar menüsü
  - *Araçlar > Veritabanını Sıkıştır (VACUUM)* (önce/sonra dosya boyutu), *Bütünlük Kontrolü*, *Yabancı Anahtar Kontrolü* — sonuçlar diyalogda

## Faz 2 — Farklılaştırıcılar (P1)

- [x] **F16** Plot paneli
  - **Grafik** paneli (*Görünüm > Grafik*): kaynak **Veriyi Gözat** ızgarası veya **SQL sonucu** (aktif sekmeye göre otomatik geçer)
  - X ekseni: herhangi bir sütun veya satır numarası (sayı, **tarih** ve kategori otomatik algılanır); Y: bir veya birden çok sayısal sütun
  - **Çizgi / Nokta / Çubuk** (çoklu seride gruplu çubuk), yakınlaştır/kaydır araç çubuğu, **PNG kaydet**; tema renklerine uyar
  - "Tüm satırları yükle" ile Browse'da lazy-loading sınırının ötesi (en fazla 50.000 satır)
- [x] **F17** Ek export formatları (JSON, Markdown, HTML, INSERT olarak kopyala)
  - *Dosya > Dışa Aktar > Tabloyu JSON / Markdown / HTML olarak*: tablo veya görünüm, satırlar parça parça akıtılır; HTML stilli tek sayfa, BLOB'lar JSON'da base64
  - *Dosya > İçe Aktar > JSON dosyasından tablo*: nesne dizisi (veya `{"ad": [...]}`) → yeni tablo (tip tahmini) ya da mevcut tabloya eşleşen sütunlarla ekleme; `.json` sürükle-bırak
  - SQL sekmesi **Sonucu dışa aktar ▾**: CSV / JSON / Markdown / HTML
  - Izgaralarda sağ tık (Veriyi Gözat ve SQL sonucu): **Kopyala**, **INSERT ifadesi olarak kopyala**, **Markdown tablosu olarak kopyala** (seçili satır × sütunlar)
- [x] **F18** Koyu / Açık tema
  - *Görünüm > Tema > Açık / Koyu*: anında geçiş, tercih QSettings'te saklanır (açılışta uygulanır)
  - Sabit Fusion paletleri (Windows koyu modundan bağımsız) + `app/resources/themes/light.qss` / `dark.qss`; SQL editör renk şeması, ER diyagramı, grafik ve hata/ipucu etiketleri de temaya uyar
- [x] **F19** Sorgu geçmişi ve favoriler
  - **Sorgu Geçmişi** paneli (*Görünüm > Sorgu Geçmişi*): SQL sekmesinde çalıştırılan her sorgu zaman ve veritabanı adıyla kalıcı kaydedilir (`~/.pydbbrowser/history.json`)
  - Arama kutusu (Türkçe İ/ı duyarsız), Tümü / ★ Favoriler filtresi; **çift tık** veya *Editöre getir* → SQL sekmesine
  - ★ *Favori*: adlandırılmış favori yapma/kaldırma; SQL sekmesindeki **★ Favorilere ekle** butonu editördeki (veya seçili) SQL'i snippet olarak kaydeder
  - Sağ tık: Editöre getir / Kopyala / Favori / Sil; *Geçmişi temizle* (favoriler korunur)
- [x] **F20** SQL otomatik tamamlama
  - *SQL Çalıştır* editöründe 2 harf yazınca açılır (`Ctrl+Space` ile her an); `Enter` / `Tab` kabul, `Esc` kapatır
  - Anahtar kelimeler, fonksiyonlar (`count(`), açık veritabanındaki tablo/görünüm ve sütun adları; renkli tür rozetleri (T/V/C/K/F)
  - **Bağlama duyarlı**: `tablo.` veya takma ad (`FROM siparisler s` → `s.`) sonrası yalnızca o tablonun sütunları; sorguda geçen tabloların sütunları önce
  - Boşluklu/özel adlar otomatik tırnaklanır; yeni tablolar (DDL) anında listeye girer; yazım biçimine uyar (`sel` → `select`, `SEL` → `SELECT`)
- [x] **F21** Editör geliştirmeleri (Bul/Değiştir, yorum satırı, biçimlendirme)
  - **Bul** `Ctrl+F` / **Bul ve değiştir** `Ctrl+H`: editör üstünde çubuk, tüm eşleşmeler vurgulanır, `n / toplam` sayacı, `F3` / `Shift+F3` / `Enter` ile gezinme, büyük/küçük harf ve tam kelime seçenekleri, *Değiştir* / *Tümünü değiştir* (tek adımda geri alınabilir), `Esc` kapatır
  - **Yorum satırı** `Ctrl+/` (Türkçe klavyede `Ctrl+Shift+7`): seçili satırları `-- ` ile yorumlar / geri alır
  - **SQL biçimlendirme** `Ctrl+Shift+F`: anahtar kelimeler büyük harf, her cümle (SELECT/FROM/JOIN/WHERE/GROUP BY…) ayrı satır, AND/OR girintili, CREATE TABLE sütunları alt alta; metin ve yorumlar korunur
  - Hepsi SQL sekmesindeki **Editör ▾** menüsünde ve editörün sağ tık menüsünde
- [x] **F22** ER Diyagramı
  - *ER Diyagramı* sekmesi (veya *Araçlar > ER Diyagramı* / araç çubuğu): tablolar kutu, yabancı anahtarlar FK sütunundan hedef sütuna **ok** olarak (QGraphicsScene)
  - Otomatik katmanlı yerleşim (referans verilen tablolar solda), kendine referans döngü olarak çizilir; PK/FK rozetleri, sütun tipleri
  - Kutular **sürüklenebilir**, konumlar veritabanı başına hatırlanır; seçili tablonun ilişkileri vurgulanır; ok üzerinde ON DELETE/UPDATE ipucu
  - `Ctrl+tekerlek` yakınlaştırma, Sığdır / %100 / Otomatik yerleştir; görünümleri gösterme seçeneği; çift tık → Veriyi Gözat
  - **Görüntü olarak kaydet**: PNG (2x çözünürlük) veya SVG
- [x] **F23** EXPLAIN QUERY PLAN görünümü
  - *SQL Çalıştır* → **Sorgu planı** butonu veya `Ctrl+E`: imleçteki (ya da seçili) ifadenin planı alt bölümdeki **Sorgu Planı** sekmesinde **ağaç** olarak
  - Her adıma not: ⚠ *Tam tablo taraması*, ✓ *İndeks kullanılıyor*, *Geçici B-ağacı* (sıralama/gruplama); sorgu çalıştırılmaz, veritabanı değişmez
- [x] **F24** Arka planda sorgu + İptal
  - *SQL Çalıştır*'da `F5` / `Ctrl+Return` / `Shift+F5` sorguları **QThread** içinde çalıştırır; arayüz donmaz, geçen süre ve tamamlanan ifade sayısı canlı gösterilir
  - **■ Durdur** butonu veya `Esc` → `connection.interrupt()`; iptal mesajı gösterilir, önceki bekleyen değişiklikler korunur
  - Çalışırken veritabanına dokunan her şey (diğer sekmeler, Yaz/Geri Al, Aç/Kapat, Hücre Düzenle) kilitlenir; DDL sonrası şema yenilemesi sorgu bitince yapılır
  - Deneme: `WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT COUNT(*) FROM c;` → F5 → Esc
- [x] **F25** Veritabanı istatistikleri
  - *Araçlar > Veritabanı İstatistikleri*: dosya boyutu, sayfa sayısı × sayfa boyutu, boş sayfalar, kullanılan alan, nesne sayıları (tablo/görünüm/indeks/tetikleyici), toplam satır, encoding, journal_mode, SQLite sürümü
  - Tablo başına satır, **pay çubuğu** (%), sütun ve indeks sayısı; sütun başlığına tıklayarak sıralama; *Markdown olarak kopyala* (SQLite `dbstat` destekliyorsa tablo boyutu da gösterilir)
- [x] **F26** TR / EN dil seçimi
  - *Görünüm > Dil / Language > Türkçe / English*: tercih QSettings'te saklanır; "Şimdi yeniden başlatılsın mı?" → uygulama açık veritabanıyla yeniden açılır (kaydedilmemiş değişiklik soruları atlanmaz)
  - Tüm görünür metinler `app/ui/i18n.py` + `i18n_features.py` üzerinden; Qt'nin standart butonları da (`qtbase` çevirisi) dile uyar; sayı biçimleri (1.177 / 1,177) dile göre
  - Otomatik test: İngilizce arayüzde Türkçe karakterli metin kalmadığı doğrulanır
- [x] **F27** Klavye kısayolları & Yardım
  - *Yardım > Klavye Kısayolları* (`F1`): bölümlere ayrılmış, aranabilir kısayol listesi (Genel, Veriyi Gözat, SQL, ER)
  - `Ctrl+1` … `Ctrl+5`: ana sekmeler arasında geçiş; SQL editöründe `Ctrl+E`, `Ctrl+Space`, `Ctrl+F/H`, `F3`, `Ctrl+/`, `Ctrl+Shift+F`, `Esc` (iptal)
  - *Yardım > Hakkında*: sürüm, **ekip üyeleri** (`app/__init__.py` → `TEAM_MEMBERS`), SQLite / Python / Qt / PySide6 / matplotlib sürümleri

## Faz 3 — Cila ve Sunum Hazırlığı (P2)

- [x] **F28** Koşullu biçimlendirme
  - *Veriyi Gözat* → **Koşullu biçim…**: sütun + koşul + arka plan / yazı rengi + kalın; filtre satırıyla aynı söz dizimi (`>1000`, `<=5`, `=İzmir`, `10~20`, `NULL`, `kitap`)
  - Her hücreye ilk eşleşen kural uygulanır; kurallar veritabanı + tablo başına hatırlanır (yalnızca görünüm, veri değişmez)
- [x] **F29** Tercihler diyaloğu
  - *Düzen > Tercihler…* (`Ctrl+,`): SQL editörü yazı boyutu, **arayüz yazı boyutu** (projeksiyon için), varsayılan CSV kodlaması, lazy-loading parça boyutu, NULL gösterim metni; *Restore Defaults*
  - Değişiklikler anında tüm açık editörlere/ızgaralara uygulanır ve QSettings'te saklanır
- [x] **F30** Test verisi üretici
  - *Araçlar > Test Verisi Üret…* (veya Veriyi Gözat ızgarasında sağ tık): tablo + satır sayısı (1–100.000), canlı **önizleme**
  - Sütun adı/tipinden gerçekçi Türkçe veri: ad, soyad, şehir, e-posta (aynı satırdaki ada göre), telefon, adres, tarih, fiyat, adet, durum…
  - INTEGER PRIMARY KEY otomatik; **yabancı anahtarlar** üst tablodaki mevcut değerlerden; UNIQUE/CHECK'i bozan satırlar atlanıp yeniden üretilir; Geri Al ile geri alınabilir
- [x] **F31** Çoklu Browse sekmesi
  - *Veriyi Gözat* → **+ Yeni panel** (veya *Görünüm > Yeni Gözat paneli*, `Ctrl+Shift+B`): en fazla 4 tabloyu **yan yana** gezme; *Yatay / dikey* ile alt alta dizme; ✕ ile kapatma
  - Her panelin kendi tablosu, filtresi ve sıralaması var (koşullu biçim kuralları tablo başına saklanır); tıklanan panel **etkin panel** olur (mavi çerçeve) ve Hücre Düzenle / Grafik onu kullanır; şema ve veri değişiklikleri tüm panellere yansır
- [x] **F32** README, FEATURES.md, DEMO.md
  - [README.md](README.md): tanıtım, **ekran görüntüleri** (`docs/screenshots/`), kurulum (Windows / macOS / Linux), kullanım (başlatma, temel iş akışı, ayarlar), testler, mimari, ekip
  - [DEMO.md](DEMO.md): sunum öncesi hazırlık + 5 dakikalık adım adım senaryo (süreleriyle), soru-cevap ve yedek plan
  - Bu dosya: tüm maddeler denetlendi; denetimde bulunan 3 hata düzeltildi (Windows'ta `Ctrl+Q` / `Ctrl+,` kısayolları, pragma seçeneklerinde büyük/küçük harf, koyu modlu Windows'ta açık tema)

## Faz 4 — Sonradan eklenenler

- [x] **F33** Birden çok sütuna göre sıralama
  - *Veriyi Gözat*: başlığa tık tek sütuna göre sıralar; **Shift+tık** sütunu sıralamaya ekler, tekrar Shift+tık ters çevirir, üçüncüsü çıkarır
  - Birden çok sütunda başlıklar sırayı gösterir (`sehir ▲1`, `ad ▼2`); metin sütunları Türk alfabesine göre sıralanır (c < ç < d)
- [x] **F34** Görünüm ve tetikleyici oluşturma
  - *Düzen > Görünüm Oluştur* / *Tetikleyici Oluştur*, Yapı sekmesindeki butonlar veya tabloya sağ tık
  - Görünüm: ad + SELECT; tetikleyici: AFTER / BEFORE (görünümlerde INSTEAD OF), INSERT / UPDATE / DELETE, isteğe bağlı sütunlar ve WHEN koşulu
  - Otomatik tamamlama ve canlı SQL önizleme; olmayan tablo veya sütun oluşturma anında yakalanır, hata olursa yazılanlar kaybolmaz
- [x] **F35** Tek tuşla yedek
  - *Dosya > Yedek Al* (`Ctrl+B`) veya araç çubuğu: veritabanının tarihli kopyası aynı klasöre yazılır (`demo_yedek_20261228_120000.db`), var olan dosyanın üzerine yazılmaz
  - SQLite'ın yedekleme arayüzü kullanılır; yazılmamış değişiklikler yedeğe girmez ve durum çubuğunda bu belirtilir
- [x] **F36** İçe / dışa aktarmada ilerleme çubuğu ve iptal
  - 0,4 saniyeden uzun süren CSV, JSON, SQL, Markdown ve HTML aktarmalarında yüzde çubuğu ve **İptal** düğmesi çıkar, pencere donmaz
  - İptal edilen içe aktarma tamamen geri alınır (önceden bekleyen değişiklikler korunur); iptal edilen dışa aktarma yarım dosya bırakmaz ve üzerine yazılacak eski dosyaya dokunmaz
- [x] **F37** Veriyi Gözat'ta bul ve değiştir
  - `Ctrl+F` / `Ctrl+H` veya **Bul / değiştir** butonu: tablonun **tüm** satırlarında arar (yalnızca yüklenenlerde değil); tek sütun veya tüm sütunlar, `F3` / `Shift+F3` ile gezinme, Türkçe harflerde büyük/küçük duyarsız
  - *Değiştir* seçili hücreyi, *Tümünü değiştir* filtrelenmiş satırlardaki bütün eşleşmeleri değiştirir: önce kaç hücrenin değişeceğini sorar, hepsi birlikte yapılır, Geri Al ile geri alınabilir
  - Sayı hücreleri sayı kalır; NULL, BLOB ve hesaplanan sütunlar atlanır
