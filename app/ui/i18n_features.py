"""Phase 2 user-interface texts, merged into :data:`app.ui.i18n.STRINGS`.

Each entry is ``key: (tr, en)``.
"""

from __future__ import annotations

FEATURE_STRINGS: dict[str, tuple[str, str]] = {
    "status.saved": ("Kaydedildi: {path}", "Saved: {path}"),
    "filter.image": ("PNG görüntüsü (*.png);;SVG çizimi (*.svg)",
                     "PNG image (*.png);;SVG drawing (*.svg)"),
    "filter.png": ("PNG görüntüsü (*.png)", "PNG image (*.png)"),
    # F18 themes
    "menu.theme": ("Tema", "Theme"),
    "theme.light": ("Açık", "Light"),
    "theme.dark": ("Koyu", "Dark"),
    "status.theme": ("Tema: {name}", "Theme: {name}"),
    # F19 history and favourites
    "dock.history": ("Sorgu Geçmişi", "Query History"),
    "history.search": ("Geçmişte ara…", "Search history…"),
    "history.all": ("Tümü", "All"),
    "history.favorites": ("Favoriler", "Favourites"),
    "history.time": ("Zaman", "Time"),
    "history.use": ("Editöre getir", "Open in editor"),
    "history.copy": ("Kopyala", "Copy"),
    "history.favorite": ("Favori", "Favourite"),
    "history.favorite_title": ("Favori adı:", "Favourite name:"),
    "history.delete": ("Sil", "Delete"),
    "history.clear": ("Geçmişi temizle", "Clear history"),
    "history.confirm_clear": ("Sorgu geçmişi silinsin mi? (Favoriler korunur.)",
                              "Delete the query history? (Favourites are kept.)"),
    "sql.save_favorite": ("Favorilere ekle", "Add to favourites"),
    "sql.save_favorite_tip": ("Editördeki (veya seçili) SQL'i adlandırılmış bir favori "
                              "olarak kaydeder", "Save the editor's (or selected) SQL as a "
                              "named favourite"),
    "status.favorite_saved": ("Favori kaydedildi.", "Favourite saved."),
    # F24 background queries
    "sql.stop": ("Durdur", "Stop"),
    "sql.stop_tip": ("Çalışan sorguyu iptal et (Esc)", "Cancel the running query (Esc)"),
    "sql.running": ("Sorgu arka planda çalışıyor… (Durdur veya Esc ile iptal edebilirsiniz)",
                    "Query running in the background… (Stop or Esc cancels it)"),
    "sql.cancelling": ("İptal ediliyor…", "Cancelling…"),
    "sql.msg_cancelled": ("Sorgu kullanıcı tarafından iptal edildi.",
                          "The query was cancelled by the user."),
    "sql.elapsed": ("{s} sn · {done}/{total} ifade", "{s} s · {done}/{total} statements"),
    "sql.finished_in": ("Süre: {s} sn", "Time: {s} s"),
    "sql.busy_close": ("Bu sekmede sorgu çalışıyor; önce durdurun.",
                       "A query is running in this tab; stop it first."),
    "msg.query_running_close": ("Bir sorgu hâlâ çalışıyor. İptal edilip çıkılsın mı?",
                                "A query is still running. Cancel it and quit?"),
    "status.query_running": ("Sorgu çalışıyor…", "Query running…"),
    # F21 editor tools
    "edit.menu": ("Editör", "Editor"),
    "edit.find": ("Bul…", "Find…"),
    "edit.replace": ("Bul ve değiştir…", "Find and replace…"),
    "edit.comment": ("Yorum satırı yap / kaldır", "Toggle comment"),
    "edit.format": ("SQL'i biçimlendir", "Format SQL"),
    "find.find": ("Bul", "Find"),
    "find.replace_with": ("Yerine…", "Replace with…"),
    "find.prev": ("Önceki", "Previous"),
    "find.next": ("Sonraki", "Next"),
    "find.case": ("Aa", "Aa"),
    "find.case_tip": ("Büyük/küçük harfe duyarlı", "Match case"),
    "find.word": ("Tam kelime", "Whole word"),
    "find.close": ("Kapat", "Close"),
    "find.replace": ("Değiştir", "Replace"),
    "find.replace_all": ("Tümünü değiştir", "Replace all"),
    "find.none": ("Bulunamadı", "No matches"),
    "find.count": ("{i} / {n}", "{i} of {n}"),
    "find.replaced": ("{n} yer değiştirildi", "{n} replaced"),
    # F23 query plan
    "sql.result": ("Sonuç", "Result"),
    "plan.title": ("Sorgu Planı", "Query Plan"),
    "plan.button": ("Sorgu planı", "Query plan"),
    "plan.tip": ("İmleçteki (veya seçili) ifadenin EXPLAIN QUERY PLAN çıktısını gösterir",
                 "Show EXPLAIN QUERY PLAN for the statement at the cursor (or the selection)"),
    "plan.detail": ("Adım", "Step"),
    "plan.note": ("Not", "Note"),
    "plan.scan": ("⚠ Tam tablo taraması", "⚠ Full table scan"),
    "plan.index": ("✓ İndeks kullanılıyor", "✓ Uses an index"),
    "plan.temp": ("Geçici B-ağacı (sıralama/gruplama)", "Temporary B-tree (sort/group)"),
    "plan.done": ("Sorgu planı: {sql}", "Query plan: {sql}"),
    # F17 extra formats
    "act.export_json": ("Tabloyu JSON olarak...", "Table as JSON file..."),
    "act.export_markdown": ("Tabloyu Markdown olarak...", "Table as Markdown file..."),
    "act.export_html": ("Tabloyu HTML olarak...", "Table as HTML file..."),
    "act.import_json": ("JSON dosyasından tablo...", "Table from JSON file..."),
    "filter.json": ("JSON dosyaları (*.json);;Tüm dosyalar (*)",
                    "JSON files (*.json);;All files (*)"),
    "filter.markdown": ("Markdown (*.md);;Tüm dosyalar (*)", "Markdown (*.md);;All files (*)"),
    "filter.html": ("HTML (*.html *.htm);;Tüm dosyalar (*)", "HTML (*.html *.htm);;All files (*)"),
    "format.csv": ("CSV olarak…", "As CSV…"),
    "format.json": ("JSON olarak…", "As JSON…"),
    "format.markdown": ("Markdown olarak…", "As Markdown…"),
    "format.html": ("HTML olarak…", "As HTML…"),
    "sql.export_result_menu": ("Sonucu dışa aktar", "Export result"),
    "grid.copy": ("Kopyala", "Copy"),
    "grid.copy_insert": ("INSERT ifadesi olarak kopyala", "Copy as INSERT statements"),
    "grid.copy_markdown": ("Markdown tablosu olarak kopyala", "Copy as Markdown table"),
    "json.table_name": ("Hedef tablo adı (yoksa oluşturulur):",
                        "Target table name (created if missing):"),
    "json.append": ("'{table}' tablosu zaten var. JSON kayıtları eşleşen sütunlara eklensin mi?",
                    "Table '{table}' already exists. Append the JSON records to matching "
                    "columns?"),
    "json.invalid": ("JSON dosyası içe aktarılamadı (nesne dizisi bekleniyor).",
                     "Could not import the JSON file (an array of objects is expected)."),
    "json.done": ("{n} kayıt '{table}' tablosuna aktarıldı.",
                  "{n} records imported into '{table}'."),
    # F16 plot
    "dock.plot": ("Grafik", "Plot"),
    "plot.source": ("Kaynak:", "Source:"),
    "plot.source_browse": ("Veriyi Gözat ızgarası", "Browse Data grid"),
    "plot.source_sql": ("SQL sonucu", "SQL result"),
    "plot.x": ("X ekseni:", "X axis:"),
    "plot.y": ("Y ekseni (bir veya daha fazla sütun):", "Y axis (one or more columns):"),
    "plot.type": ("Grafik türü:", "Chart type:"),
    "plot.line": ("Çizgi", "Line"),
    "plot.scatter": ("Nokta", "Scatter"),
    "plot.bar": ("Çubuk", "Bar"),
    "plot.row_number": ("(satır numarası)", "(row number)"),
    "plot.all_rows": ("Tüm satırları yükle (en fazla 50.000)", "Load all rows (max 50,000)"),
    "plot.refresh": ("Yenile", "Refresh"),
    "plot.save": ("PNG kaydet…", "Save PNG…"),
    "plot.no_data": ("Gösterilecek veri yok: bir tablo seçin veya sorgu çalıştırın.",
                     "No data: select a table or run a query."),
    "plot.choose_y": ("Y ekseni için sayısal bir sütun işaretleyin.",
                      "Check a numeric column for the Y axis."),
    "plot.info": ("{title}: {n} nokta", "{title}: {n} points"),
    # F25 statistics
    "act.stats": ("Veritabanı İstatistikleri", "Database Statistics"),
    "stats.title": ("Veritabanı İstatistikleri", "Database Statistics"),
    "stats.summary": ("Özet", "Summary"),
    "stats.file": ("Dosya:", "File:"),
    "stats.file_size": ("Dosya boyutu:", "File size:"),
    "stats.pages": ("Sayfalar:", "Pages:"),
    "stats.pages_value": ("{count} × {size}", "{count} × {size}"),
    "stats.free_pages": ("Boş sayfalar:", "Free pages:"),
    "stats.used": ("Kullanılan alan:", "Used space:"),
    "stats.objects": ("Nesneler:", "Objects:"),
    "stats.objects_value": ("{tables} tablo, {views} görünüm, {indexes} indeks, {triggers} "
                            "tetikleyici", "{tables} tables, {views} views, {indexes} indexes, "
                            "{triggers} triggers"),
    "stats.total_rows": ("Toplam satır:", "Total rows:"),
    "stats.table": ("Tablo", "Table"),
    "stats.rows": ("Satır", "Rows"),
    "stats.share": ("Pay", "Share"),
    "stats.columns": ("Sütun", "Columns"),
    "stats.indexes": ("İndeks", "Indexes"),
    "stats.size": ("Boyut", "Size"),
    "stats.copy": ("Markdown olarak kopyala", "Copy as Markdown"),
    # F26 language
    "menu.language": ("Dil / Language", "Dil / Language"),
    "language.tr": ("Türkçe", "Türkçe"),
    "language.en": ("English", "English"),
    "msg.restart_language": (
        "Dil değişikliği uygulama yeniden başlatılınca geçerli olur. Şimdi yeniden "
        "başlatılsın mı?\n\nThe language change takes effect after a restart. Restart now?",
        "Dil değişikliği uygulama yeniden başlatılınca geçerli olur. Şimdi yeniden "
        "başlatılsın mı?\n\nThe language change takes effect after a restart. Restart now?",
    ),
    "status.language_next_start": ("Dil bir sonraki açılışta değişecek.",
                                   "The language will change at the next start."),
    # F27 shortcuts and help
    "act.shortcuts": ("Klavye Kısayolları", "Keyboard Shortcuts"),
    "keys.search": ("Kısayol veya işlem ara…", "Search shortcut or action…"),
    "keys.shortcut": ("Kısayol", "Shortcut"),
    "keys.action": ("İşlem", "Action"),
    "keys.general": ("Genel", "General"),
    "keys.browse": ("Veriyi Gözat / Hücre Düzenle", "Browse Data / Edit Cell"),
    "keys.sql": ("SQL Çalıştır", "Execute SQL"),
    "keys.er": ("ER Diyagramı", "ER Diagram"),
    "keys.switch_tab": ("Ana sekmeler arasında geçiş", "Switch between the main tabs"),
    "keys.refresh": ("Tabloyu yenile", "Refresh the table"),
    "keys.apply_cell": ("Hücre Düzenle panelindeki değeri uygula", "Apply the Edit Cell value"),
    "keys.complete": ("Otomatik tamamlama listesini aç", "Open the auto-completion list"),
    "keys.find_next": ("Sonraki / önceki eşleşme", "Next / previous match"),
    "keys.indent": ("4 boşluk girinti", "Indent with 4 spaces"),
    "keys.ctrl_wheel": ("Ctrl + fare tekerleği", "Ctrl + mouse wheel"),
    "keys.double_click": ("Kutuya çift tık", "Double-click a box"),
    "keys.zoom": ("Yakınlaştır / uzaklaştır", "Zoom in / out"),
    "keys.er_browse": ("Tabloyu Veriyi Gözat'ta aç", "Open the table in Browse Data"),
    "about.rich": (
        "<h2>{name} {version}</h2>"
        "<p>DB Browser for SQLite'tan esinlenen, Python ve PySide6 ile yazılmış masaüstü "
        "SQLite veritabanı yönetim aracı.</p>"
        "<p><b>Ekip</b></p><ul>{team}</ul>"
        "<p>Bilgisayar Mühendisliği 4. sınıf — Python dersi dönem projesi.</p>"
        "<p style='color:gray'>SQLite {sqlite} · Python {python} · Qt {qt} · PySide6 {pyside} "
        "· matplotlib {mpl}</p>"
        "<p>Referans: <a href='https://sqlitebrowser.org'>sqlitebrowser.org</a></p>",
        "<h2>{name} {version}</h2>"
        "<p>A desktop SQLite database manager inspired by DB Browser for SQLite, written in "
        "Python with PySide6.</p>"
        "<p><b>Team</b></p><ul>{team}</ul>"
        "<p>Computer Engineering, 4th year — Python course term project.</p>"
        "<p style='color:gray'>SQLite {sqlite} · Python {python} · Qt {qt} · PySide6 {pyside} "
        "· matplotlib {mpl}</p>"
        "<p>Reference: <a href='https://sqlitebrowser.org'>sqlitebrowser.org</a></p>",
    ),
    # F28 conditional formatting
    "cf.button": ("Koşullu biçim…", "Conditional format…"),
    "cf.tip": ("Değere göre hücre rengi (ör. fiyat > 1000 kırmızı)",
               "Colour cells by value (e.g. price > 1000 in red)"),
    "cf.title": ("Koşullu biçimlendirme — {table}", "Conditional formatting — {table}"),
    "cf.help": ("Koşul, filtre satırıyla aynı söz dizimini kullanır: >100, <=5, =İzmir, <>0, "
                "10~20 (arasında), NULL, NOT NULL, '' (boş) veya düz metin (içerir). Her hücre "
                "için ilk eşleşen kural uygulanır.",
                "Conditions use the filter-row syntax: >100, <=5, =Izmir, <>0, 10~20 "
                "(between), NULL, NOT NULL, '' (empty) or plain text (contains). The first "
                "matching rule wins."),
    "cf.column": ("Sütun", "Column"),
    "cf.condition": ("Koşul", "Condition"),
    "cf.background": ("Arka plan", "Background"),
    "cf.foreground": ("Yazı rengi", "Text colour"),
    "cf.bold": ("Kalın", "Bold"),
    "cf.default": ("(varsayılan)", "(default)"),
    "cf.pick_color": ("Renk seç", "Pick a colour"),
    "cf.add": ("Kural ekle", "Add rule"),
    "cf.remove": ("Kuralı sil", "Remove rule"),
    "cf.applied": ("{n} biçim kuralı uygulandı.", "{n} formatting rules applied."),
    # F29 preferences
    "act.preferences": ("Tercihler…", "Preferences…"),
    "prefs.title": ("Tercihler", "Preferences"),
    "prefs.editor_font": ("SQL editörü yazı boyutu:", "SQL editor font size:"),
    "prefs.ui_font": ("Arayüz yazı boyutu:", "Interface font size:"),
    "prefs.system_default": ("Sistem varsayılanı", "System default"),
    "prefs.csv_encoding": ("Varsayılan CSV kodlaması:", "Default CSV encoding:"),
    "prefs.chunk": ("Gözat: parça başına satır (lazy loading):",
                    "Browse: rows per chunk (lazy loading):"),
    "prefs.null_text": ("NULL gösterim metni:", "Text shown for NULL:"),
    "prefs.note": ("Değişiklikler hemen uygulanır ve sonraki açılışlarda da kullanılır. "
                   "Büyük arayüz yazısı sunum/projeksiyon için kullanışlıdır.",
                   "Changes apply immediately and are kept for the next start. A large "
                   "interface font is handy on a projector."),
    "status.preferences_saved": ("Tercihler kaydedildi.", "Preferences saved."),
    # F30 test data
    "act.fake_data": ("Test Verisi Üret…", "Generate Test Data…"),
    "fake.title": ("Test verisi üret", "Generate test data"),
    "fake.count": ("Satır sayısı:", "Number of rows:"),
    "fake.regenerate": ("Önizlemeyi yenile", "New preview"),
    "fake.generate": ("Üret", "Generate"),
    "fake.fk": ("yabancı anahtar", "foreign key"),
    "fake.plan": ("{n} sütun doldurulacak. Değerler sütun adı ve tipinden tahmin edilir "
                  "(ad, soyad, şehir, e-posta, telefon, tarih, fiyat…); yabancı anahtarlar "
                  "üst tablodaki mevcut değerlerden seçilir, INTEGER PRIMARY KEY otomatiktir.",
                  "{n} columns will be filled. Values are guessed from the column name and "
                  "type (name, surname, city, e-mail, phone, date, price…); foreign keys take "
                  "existing parent values, INTEGER PRIMARY KEY is automatic."),
    "fake.note": ("UNIQUE/CHECK kısıtlarını bozan satırlar atlanır. Eklenen satırlar "
                  "Değişiklikleri Geri Al ile geri alınabilir.",
                  "Rows breaking UNIQUE/CHECK constraints are skipped. Inserted rows can be "
                  "undone with Revert Changes."),
    "fake.kind.first_name": ("ad", "first name"),
    "fake.kind.last_name": ("soyad", "last name"),
    "fake.kind.full_name": ("ad soyad", "full name"),
    "fake.kind.email": ("e-posta", "e-mail"),
    "fake.kind.phone": ("telefon", "phone"),
    "fake.kind.city": ("şehir", "city"),
    "fake.kind.address": ("adres", "address"),
    "fake.kind.date": ("tarih", "date"),
    "fake.kind.datetime": ("tarih-saat", "date-time"),
    "fake.kind.money": ("tutar", "amount"),
    "fake.kind.quantity": ("adet", "quantity"),
    "fake.kind.age": ("yaş", "age"),
    "fake.kind.bool": ("0/1", "0/1"),
    "fake.kind.status": ("durum", "status"),
    "fake.kind.url": ("web adresi", "URL"),
    "fake.kind.text": ("metin", "text"),
    "fake.kind.sentence": ("cümle", "sentence"),
    "fake.kind.int": ("tam sayı", "integer"),
    "fake.kind.real": ("ondalık sayı", "decimal"),
    "fake.kind.blob": ("rastgele bayt", "random bytes"),
    "fake.kind.country": ("ülke", "country"),
    "fake.missing_parent": ("Önce üst tabloya veri ekleyin (zorunlu yabancı anahtar): {tables}",
                            "Add data to the parent table first (required foreign key): "
                            "{tables}"),
    "fake.done": ("{n} test satırı '{table}' tablosuna eklendi (Yaz ile kalıcı olur).",
                  "{n} test rows added to '{table}' (Write Changes makes them permanent)."),
    # F33 sorting by several columns
    "browse.sort_tip": ("Tık: bu sütuna göre sırala · Shift+tık: sıralamaya ekle",
                        "Click: sort by this column · Shift+click: add it to the sort"),
    "keys.shift_click": ("Shift + başlığa tık", "Shift + click a title"),
    "keys.sort_more": ("Sütunu sıralamaya ekle / ters çevir / çıkar",
                       "Add the column to the sort / reverse / remove"),
    # F34 views and triggers
    "act.create_view": ("Görünüm Oluştur", "Create View"),
    "act.create_trigger": ("Tetikleyici Oluştur", "Create Trigger"),
    "dlg.object_name": ("Ad:", "Name:"),
    "dlg.preview": ("Çalıştırılacak SQL:", "SQL to be executed:"),
    "dlg.view_select": ("Görünümün SELECT sorgusu:", "SELECT statement of the view:"),
    "dlg.trigger_body": ("Çalışacak ifadeler (yeni satır: NEW.sütun, eski satır: OLD.sütun):",
                         "Statements to run (new row: NEW.column, old row: OLD.column):"),
    "dlg.trigger_timing": ("Zaman:", "Timing:"),
    "dlg.trigger_event": ("Olay:", "Event:"),
    "dlg.trigger_columns": ("Yalnızca bu sütunlar\n(boş: hepsi):", "Only these columns\n"
                            "(none: all):"),
    "dlg.trigger_when": ("Koşul (WHEN):", "Condition (WHEN):"),
    "err.empty_name": ("Bir ad yazın.", "Enter a name."),
    "err.empty_select": ("Bir SELECT sorgusu yazın.", "Enter a SELECT statement."),
    "err.one_select": ("Görünüm tek bir SELECT sorgusundan oluşmalı.",
                       "A view consists of exactly one SELECT statement."),
    "err.empty_body": ("En az bir ifade yazın.", "Enter at least one statement."),
    "err.body_statements": ("Tetikleyicide yalnızca INSERT, UPDATE, DELETE ve SELECT "
                            "kullanılabilir.",
                            "A trigger may contain only INSERT, UPDATE, DELETE and SELECT."),
    "msg.view_failed": ("Görünüm oluşturulamadı.", "Could not create the view."),
    "msg.trigger_failed": ("Tetikleyici oluşturulamadı.", "Could not create the trigger."),
    "status.view_created": ("'{name}' görünümü oluşturuldu", "View '{name}' created"),
    "status.trigger_created": ("'{name}' tetikleyicisi oluşturuldu", "Trigger '{name}' created"),
    # F35 backup
    "act.backup": ("Ye&dek Al", "&Back Up"),
    "tip.backup": ("Veritabanının tarihli bir kopyasını aynı klasöre kaydeder",
                   "Saves a dated copy of the database in the same folder"),
    "msg.backup_failed": ("Yedek alınamadı.", "Could not back up the database."),
    "status.backup_done": ("Yedek alındı: {name} ({size})", "Backup created: {name} ({size})"),
    "status.backup_pending": (
        "Yedek alındı: {name} ({size}). Yazılmamış değişiklikler yedeğe dahil değil.",
        "Backup created: {name} ({size}). Unwritten changes are not included."),
    # F36 progress of imports and exports
    "progress.cancel": ("İptal", "Cancel"),
    "progress.import": ("İçe aktarılıyor: {name}", "Importing: {name}"),
    "progress.export": ("Dışa aktarılıyor: {name}", "Exporting: {name}"),
    "status.import_cancelled": ("İçe aktarma iptal edildi, veritabanı değişmedi.",
                                "Import cancelled, the database was not changed."),
    "status.export_cancelled": ("Dışa aktarma iptal edildi, dosya yazılmadı.",
                                "Export cancelled, no file was written."),
    # F37 find and replace in Browse Data
    "bfind.button": ("Bul / değiştir", "Find / replace"),
    "bfind.tip": ("Tablonun tüm satırlarında ara (Ctrl+F) ve değiştir (Ctrl+H)",
                  "Search (Ctrl+F) and replace (Ctrl+H) in all rows of the table"),
    "bfind.all_columns": ("Tüm sütunlar", "All columns"),
    "bfind.column_tip": ("Aranacak sütun", "Column to search in"),
    "bfind.confirm": (
        "'{table}' tablosunda {rows} satırdaki {n} hücre değiştirilsin mi?\n"
        "(Değişiklikleri Geri Al ile geri alınabilir.)",
        "Replace in {n} cells of {rows} rows in '{table}'?\n"
        "(Revert Changes can undo this.)"),
    "bfind.confirm_filtered": (
        "'{table}' tablosunun filtrelenmiş satırlarında, {rows} satırdaki {n} hücre "
        "değiştirilsin mi?\n(Değişiklikleri Geri Al ile geri alınabilir.)",
        "Replace in {n} cells of {rows} rows, among the filtered rows of '{table}'?\n"
        "(Revert Changes can undo this.)"),
    "bfind.done": ("{n} hücre değiştirildi (Yaz ile kalıcı olur)",
                   "{n} cells changed (Write Changes makes them permanent)"),
    "progress.search": ("Tabloda aranıyor…", "Searching the table…"),
    # F31 browse panes
    "browse.new_pane": ("Yeni panel", "New pane"),
    "browse.new_pane_tip": ("Başka bir tabloyu yan yana göster (Ctrl+Shift+B, en fazla 4)",
                            "Show another table side by side (Ctrl+Shift+B, up to 4)"),
    "browse.orientation": ("Yatay / dikey", "Horizontal / vertical"),
    "browse.orientation_tip": ("Panelleri yan yana veya alt alta diz",
                               "Arrange the panes side by side or one above the other"),
    "browse.close_pane": ("Bu paneli kapat", "Close this pane"),
    "browse.active_pane": ("Etkin panel: {n} / {total} (Hücre Düzenle ve Grafik bu paneli "
                           "kullanır)", "Active pane: {n} of {total} (Edit Cell and Plot use "
                           "this pane)"),
    "browse.max_panes": ("En fazla 4 Gözat paneli açılabilir.", "At most 4 Browse panes."),
    "act.new_pane": ("Yeni Gözat paneli", "New Browse pane"),
    # F22 ER diagram
    "tab.er": ("ER Diyagramı", "ER Diagram"),
    "act.er_diagram": ("ER Diyagramı", "ER Diagram"),
    "er.refresh": ("Yenile", "Refresh"),
    "er.arrange": ("Otomatik yerleştir", "Auto layout"),
    "er.fit": ("Sığdır", "Fit"),
    "er.zoom_in": ("Yakınlaştır (Ctrl+tekerlek)", "Zoom in (Ctrl+wheel)"),
    "er.zoom_out": ("Uzaklaştır (Ctrl+tekerlek)", "Zoom out (Ctrl+wheel)"),
    "er.show_types": ("Sütun tipleri", "Column types"),
    "er.show_views": ("Görünümler", "Views"),
    "er.export": ("Görüntü olarak kaydet…", "Save as image…"),
    "er.info": ("{tables} tablo, {relations} ilişki · yakınlaştırma %{zoom} · kutuları "
                "sürükleyebilirsiniz, çift tık: veriyi gözat, Ctrl+tekerlek: yakınlaştır",
                "{tables} tables, {relations} relations · zoom {zoom}% · drag the boxes, "
                "double-click: browse data, Ctrl+wheel: zoom"),
}
