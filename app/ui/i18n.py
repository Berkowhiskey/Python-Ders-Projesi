"""User-interface texts (Turkish default, English alternative).

Every visible string goes through :func:`t`. Each entry is ``key: (tr, en)``.
"""

from __future__ import annotations

from app.ui.i18n_features import FEATURE_STRINGS

LANGUAGES = ("tr", "en")
_language = "tr"

STRINGS: dict[str, tuple[str, str]] = {
    # application
    "app.name": ("PyDB Browser", "PyDB Browser"),
    "app.error": ("Hata", "Error"),
    "about.text": (
        "<h3>{name} {version}</h3><p>DB Browser for SQLite benzeri, Python ve PySide6 ile "
        "yazılmış SQLite veritabanı yönetim aracı.</p><p>SQLite sürümü: {sqlite}</p>"
        "<p>Bilgisayar Mühendisliği — Python dersi dönem projesi.</p>",
        "<h3>{name} {version}</h3><p>An SQLite database browser similar to DB Browser for "
        "SQLite, written in Python with PySide6.</p><p>SQLite version: {sqlite}</p>"
        "<p>Computer Engineering — Python course term project.</p>",
    ),
    # tabs and docks
    "tab.structure": ("Veritabanı Yapısı", "Database Structure"),
    "tab.browse": ("Veriyi Gözat", "Browse Data"),
    "tab.pragmas": ("Pragma Düzenle", "Edit Pragmas"),
    "tab.sql": ("SQL Çalıştır", "Execute SQL"),
    "dock.edit_cell": ("Hücre Düzenle", "Edit Database Cell"),
    "dock.schema": ("DB Şeması", "DB Schema"),
    "dock.sql_log": ("SQL Günlüğü", "SQL Log"),
    "toolbar.main": ("Ana araç çubuğu", "Main toolbar"),
    # menus
    "menu.file": ("&Dosya", "&File"),
    "menu.edit": ("Dü&zen", "&Edit"),
    "menu.view": ("&Görünüm", "&View"),
    "menu.tools": ("&Araçlar", "&Tools"),
    "menu.help": ("&Yardım", "&Help"),
    "menu.recent": ("Son Açılanlar", "Recent Files"),
    "menu.clear_recent": ("Listeyi temizle", "Clear list"),
    "menu.import": ("İçe Aktar", "Import"),
    "menu.export": ("Dışa Aktar", "Export"),
    # actions
    "act.new": ("&Yeni Veritabanı", "&New Database"),
    "act.open": ("&Veritabanı Aç", "&Open Database"),
    "act.close": ("Veritabanını &Kapat", "&Close Database"),
    "act.write": ("Değişiklikleri &Yaz", "&Write Changes"),
    "act.revert": ("Değişiklikleri &Geri Al", "&Revert Changes"),
    "act.quit": ("Çı&kış", "&Quit"),
    "act.import_csv": ("CSV dosyasından tablo...", "Table from CSV file..."),
    "act.import_sql": ("SQL dosyasından veritabanı...", "Database from SQL file..."),
    "act.export_csv": ("Tabloyu CSV olarak...", "Table as CSV file..."),
    "act.export_sql": ("Veritabanını SQL dosyası olarak...", "Database to SQL file..."),
    "act.create_table": ("Tablo Oluştur", "Create Table"),
    "act.modify_table": ("Tabloyu Değiştir", "Modify Table"),
    "act.delete_object": ("Nesneyi Sil", "Delete Object"),
    "act.create_index": ("İndeks Oluştur", "Create Index"),
    "act.vacuum": ("Veritabanını Sıkıştır (VACUUM)", "Compact Database (VACUUM)"),
    "act.integrity": ("Bütünlük Kontrolü", "Integrity Check"),
    "act.fk_check": ("Yabancı Anahtar Kontrolü", "Foreign-Key Check"),
    "act.about": ("Hakkında", "About"),
    "tip.new": ("Yeni bir veritabanı dosyası oluştur", "Create a new database file"),
    "tip.open": ("Mevcut bir veritabanı dosyasını aç", "Open an existing database file"),
    "tip.write": ("Bekleyen tüm değişiklikleri diske yaz (COMMIT)",
                  "Write all pending changes to disk (COMMIT)"),
    "tip.revert": ("Son yazmadan bu yana yapılan değişiklikleri geri al (ROLLBACK)",
                   "Undo all changes since the last write (ROLLBACK)"),
    # status bar
    "status.no_db": ("Veritabanı açık değil", "No database open"),
    "status.opened": ("Açıldı: {path}", "Opened: {path}"),
    "status.written": ("Değişiklikler yazıldı.", "Changes written."),
    "status.reverted": ("Değişiklikler geri alındı.", "Changes reverted."),
    "status.table_created": ("Tablo oluşturuldu: {name}", "Table created: {name}"),
    "status.table_modified": ("Tablo değiştirildi: {name}", "Table modified: {name}"),
    "status.index_created": ("İndeks oluşturuldu: {name}", "Index created: {name}"),
    "status.deleted": ("Silindi: {name}", "Deleted: {name}"),
    "status.exported": ("{n} satır dışa aktarıldı: {path}", "{n} rows exported: {path}"),
    "status.dump_exported": ("SQL dökümü yazıldı ({n} INSERT): {path}",
                             "SQL dump written ({n} INSERTs): {path}"),
    # common columns and object types
    "col.name": ("Ad", "Name"),
    "col.type": ("Tür", "Type"),
    "col.schema": ("Şema", "Schema"),
    "col.table": ("Tablo", "Table"),
    "col.parent": ("Üst tablo", "Parent"),
    "type.table": ("tablo", "table"),
    "type.view": ("görünüm", "view"),
    "type.index": ("indeks", "index"),
    "type.trigger": ("tetikleyici", "trigger"),
    # structure tab
    "struct.tables": ("Tablolar", "Tables"),
    "struct.views": ("Görünümler", "Views"),
    "struct.indexes": ("İndeksler", "Indexes"),
    "struct.triggers": ("Tetikleyiciler", "Triggers"),
    "struct.create_table": ("Tablo Oluştur", "Create Table"),
    "struct.create_index": ("İndeks Oluştur", "Create Index"),
    "struct.modify_table": ("Tabloyu Değiştir", "Modify Table"),
    "struct.delete": ("Sil", "Delete"),
    "struct.delete_object": ("Bu {type} nesnesini sil", "Delete this {type}"),
    "struct.browse": ("Veriyi gözat", "Browse table"),
    "struct.copy_create": ("CREATE ifadesini kopyala", "Copy CREATE statement"),
    # browse tab
    "browse.table": ("Tablo:", "Table:"),
    "browse.refresh": ("Yenile", "Refresh"),
    "browse.clear_filters": ("Filtreleri temizle", "Clear filters"),
    "browse.insert": ("Yeni kayıt", "New record"),
    "browse.delete": ("Kaydı sil", "Delete record"),
    "browse.rows": ("{n} satır", "{n} rows"),
    "browse.deleted": ("{n} kayıt silindi", "{n} records deleted"),
    "browse.confirm_delete": ("Seçili {n} kayıt silinsin mi?",
                              "Delete the {n} selected record(s)?"),
    "browse.filter_placeholder": ("Filtre", "Filter"),
    "browse.filter_tooltip": (
        "Örnekler: abc (içerir), =abc, >10, <=5, <>3, 10~20 (arasında), NULL, NOT NULL",
        "Examples: abc (contains), =abc, >10, <=5, <>3, 10~20 (between), NULL, NOT NULL",
    ),
    "cell.blob": ("BLOB ({n} bayt)", "BLOB ({n} bytes)"),
    "cell.blob_image": ("Görüntü ({n} bayt)", "Image ({n} bytes)"),
    # edit cell
    "editcell.mode": ("Mod:", "Mode:"),
    "editcell.text": ("Metin", "Text"),
    "editcell.hex": ("Hex", "Hex"),
    "editcell.image": ("Görüntü", "Image"),
    "editcell.apply": ("Uygula", "Apply"),
    "editcell.set_null": ("NULL yap", "Set as NULL"),
    "editcell.import": ("Dosyadan içe aktar...", "Import from file..."),
    "editcell.export": ("Dosyaya dışa aktar...", "Export to file..."),
    "editcell.no_cell": ("Hücre seçili değil", "No cell selected"),
    "editcell.info_text": ("Tür: {type}, {n} karakter", "Type: {type}, {n} chars"),
    "editcell.info_blob": ("BLOB, {n} bayt", "BLOB, {n} bytes"),
    "editcell.not_image": ("Görüntü değil", "Not an image"),
    "editcell.bad_hex": ("Geçersiz hex verisi.", "Invalid hex data."),
    # sql log
    "log.show": ("Göster:", "Show:"),
    "log.user": ("Kullanıcı", "User"),
    "log.app": ("Uygulama", "Application"),
    "log.all": ("Tümü", "All"),
    "log.clear": ("Temizle", "Clear"),
    "log.error": ("HATA", "ERROR"),
    # sql tab
    "sql.run_all": ("▶ Tümünü çalıştır", "▶ Execute all"),
    "sql.run_current": ("▶ Satırı çalıştır", "▶ Execute line"),
    "sql.open": ("SQL aç...", "Open SQL..."),
    "sql.save": ("Kaydet", "Save"),
    "sql.save_as": ("Farklı kaydet...", "Save as..."),
    "sql.new_tab": ("Yeni SQL sekmesi", "New SQL tab"),
    "sql.export_result": ("Sonucu CSV'ye aktar...", "Export result to CSV..."),
    "sql.close_tab": ("Sekmeyi kapat", "Close tab"),
    "sql.confirm_close_tab": ("'{name}' kaydedilmedi. Yine de kapatılsın mı?",
                              "'{name}' is not saved. Close anyway?"),
    "sql.nothing_to_run": ("Çalıştırılacak ifade yok.", "Nothing to execute."),
    "sql.no_result": ("Dışa aktarılacak sonuç yok.", "There is no result to export."),
    "sql.msg_error": ("Hata: {error}", "Error: {error}"),
    "sql.msg_at_line": ("Satır {line}: {sql}", "At line {line}: {sql}"),
    "sql.msg_done_before_error": ("Hatadan önce {n} ifade başarıyla çalıştı.",
                                  "{n} statement(s) succeeded before the error."),
    "sql.msg_rows": ("Çalıştırma hatasız bitti. Sonuç: {n} satır döndü, {ms} ms.",
                     "Execution finished without errors. Result: {n} rows returned in {ms} ms."),
    "sql.msg_truncated": ("Not: yalnızca ilk {n} satır gösteriliyor.",
                          "Note: only the first {n} rows are shown."),
    "sql.msg_ok": ("Çalıştırma hatasız bitti. Etkilenen satır: {n}, {ms} ms.",
                   "Execution finished without errors. Rows affected: {n}, {ms} ms."),
    "sql.msg_total": ("Toplam {n} ifade, {ms} ms.", "{n} statements in total, {ms} ms."),
    # pragmas
    "pragma.save": ("Kaydet", "Save"),
    "pragma.undo": ("Geri al", "Undo"),
    "pragma.saved": ("Pragma değerleri kaydedildi.", "Pragma values saved."),
    "pragma.note": (
        "foreign_keys ve journal_mode bekleyen değişiklik varken değiştirilemez. auto_vacuum "
        "mevcut bir veritabanında ancak VACUUM sonrası etkili olur.",
        "foreign_keys and journal_mode cannot be changed while changes are pending. "
        "auto_vacuum takes effect on an existing database only after VACUUM.",
    ),
    "pragma.foreign_keys": ("Yabancı anahtarlar", "Foreign keys"),
    "pragma.foreign_keys.help": ("Yabancı anahtar kısıtlarını uygula",
                                 "Enforce foreign key constraints"),
    "pragma.journal_mode": ("Günlük modu", "Journal mode"),
    "pragma.journal_mode.help": ("Geri alma günlüğünün tutulma şekli",
                                 "How the rollback journal is kept"),
    "pragma.synchronous": ("Senkronizasyon", "Synchronous"),
    "pragma.synchronous.help": ("Diske yazma güvenliği / hız dengesi",
                                "Durability vs. speed of disk writes"),
    "pragma.user_version": ("Kullanıcı sürümü", "User version"),
    "pragma.user_version.help": ("Uygulamanın kullanabileceği sürüm numarası",
                                 "Version number free for applications"),
    "pragma.cache_size": ("Önbellek boyutu", "Cache size"),
    "pragma.cache_size.help": ("Sayfa (pozitif) veya KiB (negatif) cinsinden önbellek",
                               "Cache in pages (positive) or KiB (negative)"),
    "pragma.auto_vacuum": ("Otomatik vakum", "Auto vacuum"),
    "pragma.auto_vacuum.help": ("Silinen sayfaların otomatik geri kazanımı",
                                "Automatic reclaiming of freed pages"),
    "pragma.encoding": ("Kodlama", "Encoding"),
    "pragma.encoding.help": ("Metin kodlaması (salt okunur)", "Text encoding (read-only)"),
    "pragma.page_size": ("Sayfa boyutu", "Page size"),
    "pragma.page_size.help": ("Bayt cinsinden sayfa boyutu (salt okunur)",
                              "Page size in bytes (read-only)"),
    # dialogs
    "dlg.create_table": ("Tablo Oluştur", "Create Table"),
    "dlg.modify_table": ("Tabloyu Değiştir: {name}", "Modify Table: {name}"),
    "dlg.table_name": ("Tablo adı:", "Table name:"),
    "dlg.add_field": ("Alan ekle", "Add field"),
    "dlg.remove_field": ("Alanı kaldır", "Remove field"),
    "dlg.move_up": ("Yukarı taşı", "Move up"),
    "dlg.move_down": ("Aşağı taşı", "Move down"),
    "dlg.default": ("Varsayılan", "Default"),
    "dlg.check": ("Kontrol (CHECK)", "Check"),
    "dlg.foreign_key": ("Yabancı anahtar", "Foreign key"),
    "dlg.tip_nn": ("NOT NULL — boş bırakılamaz", "NOT NULL"),
    "dlg.tip_pk": ("PRIMARY KEY — birincil anahtar", "PRIMARY KEY"),
    "dlg.tip_ai": ("AUTOINCREMENT — otomatik artan (INTEGER PK)", "AUTOINCREMENT (INTEGER PK)"),
    "dlg.tip_u": ("UNIQUE — benzersiz", "UNIQUE"),
    "dlg.tip_fk": ("tablo(sütun) biçiminde, ör. kategoriler(id)",
                   "As table(column), e.g. categories(id)"),
    "dlg.modify_hint": (
        "Basit değişiklikler ALTER TABLE ile yapılır; diğerleri için tablo yeniden oluşturulur "
        "(yeni tablo → veri kopyala → eskisini sil → yeniden adlandır). Değişiklikleri Geri Al "
        "ile geri alınabilir.",
        "Simple changes use ALTER TABLE; others rebuild the table (new table → copy data → "
        "drop old → rename). Revert Changes can undo it.",
    ),
    "dlg.create_index": ("İndeks Oluştur", "Create Index"),
    "dlg.index_name": ("İndeks adı:", "Index name:"),
    "dlg.table": ("Tablo:", "Table:"),
    "dlg.unique": ("Benzersiz (UNIQUE)", "Unique"),
    "dlg.where": ("Koşul (kısmi indeks):", "Condition (partial index):"),
    "dlg.where_placeholder": ("isteğe bağlı, ör. durum = 'aktif'",
                              "optional, e.g. status = 'active'"),
    "dlg.index_columns": ("Sütunlar (işaretleyin):", "Columns (tick them):"),
    "dlg.order": ("Sıra", "Order"),
    "dlg.select_columns": ("-- En az bir sütun seçin", "-- Select at least one column"),
    "dlg.import_csv": ("CSV İçe Aktar — {name}", "Import CSV — {name}"),
    "dlg.export_csv": ("CSV Dışa Aktar", "Export CSV"),
    "dlg.export_sql": ("SQL Dökümü Dışa Aktar", "Export SQL Dump"),
    "dlg.source": ("Kaynak:", "Source:"),
    "dlg.query_result": ("Sorgu sonucu", "Query result"),
    "dlg.tables_to_export": ("Dışa aktarılacak tablolar:", "Tables to export:"),
    "dlg.select_all": ("Tümünü seç", "Select all"),
    "dlg.select_none": ("Hiçbiri", "Select none"),
    "dump.schema_and_data": ("Şema ve veri", "Schema and data"),
    "dump.schema_only": ("Yalnızca şema", "Schema only"),
    "dump.data_only": ("Yalnızca veri", "Data only"),
    "dump.other_objects": ("İndeks, tetikleyici ve görünümleri de ekle",
                           "Include indexes, triggers and views"),
    # csv
    "csv.header": ("İlk satır sütun adlarını içeriyor", "First row contains column names"),
    "csv.header_out": ("İlk satıra sütun adlarını yaz", "Write column names in first row"),
    "csv.delimiter": ("Ayraç:", "Separator:"),
    "csv.quote": ("Tırnak karakteri:", "Quote character:"),
    "csv.encoding": ("Kodlama:", "Encoding:"),
    "csv.newline": ("Satır sonu:", "New line:"),
    "csv.empty_as_null": ("Boş değerleri NULL olarak al", "Treat empty values as NULL"),
    "csv.new_table": ("Yeni tablo:", "New table:"),
    "csv.existing_table": ("Mevcut tabloya ekle:", "Append to table:"),
    "csv.preview": ("Önizleme (ilk 50 satır):", "Preview (first 50 rows):"),
    "csv.preview_error": ("Dosya okunamadı: {error}", "Cannot read file: {error}"),
    "csv.empty_file": ("Dosya boş.", "The file is empty."),
    "csv.table_exists": ("'{name}' adında bir tablo zaten var. Başka bir ad girin veya "
                         "mevcut tabloya ekleyin.",
                         "A table named '{name}' already exists. Choose another name or "
                         "append to the existing table."),
    # file dialog filters
    "filter.db": ("SQLite veritabanları (*.db *.sqlite *.sqlite3 *.db3);;Tüm dosyalar (*)",
                  "SQLite databases (*.db *.sqlite *.sqlite3 *.db3);;All files (*)"),
    "filter.sql": ("SQL dosyaları (*.sql);;Tüm dosyalar (*)", "SQL files (*.sql);;All files (*)"),
    "filter.csv": ("CSV dosyaları (*.csv *.tsv *.txt);;Tüm dosyalar (*)",
                   "CSV files (*.csv *.tsv *.txt);;All files (*)"),
    # validation errors (codes from table_ops.validate_table_def)
    "err.empty_table_name": ("Tablo adı boş olamaz.", "Table name must not be empty."),
    "err.no_columns": ("En az bir alan gerekli.", "At least one field is required."),
    "err.empty_column_name": ("Alan adı boş olamaz.", "Field name must not be empty."),
    "err.duplicate_column": ("Aynı ada sahip birden fazla alan: {detail}",
                             "Duplicate field name: {detail}"),
    "err.invalid_type": ("Geçersiz tür: {detail}", "Invalid type: {detail}"),
    "err.autoincrement_requires_integer_pk": (
        "AUTOINCREMENT yalnızca tek başına INTEGER PRIMARY KEY olan alanda kullanılabilir: "
        "{detail}",
        "AUTOINCREMENT requires a single INTEGER PRIMARY KEY field: {detail}",
    ),
    "err.without_rowid_requires_pk": ("WITHOUT ROWID tablolar birincil anahtar gerektirir.",
                                      "WITHOUT ROWID tables need a primary key."),
    "err.autoincrement_without_rowid": ("AUTOINCREMENT, WITHOUT ROWID ile kullanılamaz.",
                                        "AUTOINCREMENT cannot be used WITHOUT ROWID."),
    # messages
    "msg.no_database": ("Önce bir veritabanı açın veya oluşturun.",
                        "Open or create a database first."),
    "msg.no_tables": ("Veritabanında tablo yok.", "The database has no tables."),
    "msg.select_table": ("Önce bir tablo seçin.", "Select a table first."),
    "msg.select_object": ("Önce Veritabanı Yapısı sekmesinden bir nesne seçin.",
                          "Select an object in the Database Structure tab first."),
    "msg.unsaved_changes": ("Kaydedilmemiş değişiklikler var. Diske yazılsın mı?",
                            "There are unsaved changes. Write them to disk?"),
    "msg.unsaved_sql": ("Bazı SQL sekmeleri kaydedilmedi. Yine de çıkılsın mı?",
                        "Some SQL tabs are not saved. Quit anyway?"),
    "msg.confirm_revert": ("Son yazmadan sonraki tüm değişiklikler geri alınsın mı?",
                           "Revert all changes made since the last write?"),
    "msg.file_not_found": ("Dosya bulunamadı:\n{path}", "File not found:\n{path}"),
    "msg.open_failed": ("Veritabanı açılamadı: {path}", "Could not open database: {path}"),
    "msg.confirm_delete": ("'{name}' {type} nesnesi silinsin mi?\n(Değişiklikleri Geri Al ile "
                           "geri alınabilir.)",
                           "Delete {type} '{name}'?\n(Revert Changes can undo this.)"),
    "msg.modify_failed": ("Tablo değiştirilemedi.", "Could not modify the table."),
    "msg.modify_warnings": ("Tablo değiştirildi ama bazı nesneler yeniden oluşturulamadı:",
                            "The table was modified but some objects could not be restored:"),
    "msg.fk_rebuild": (
        "Bu değişiklik tablonun yeniden oluşturulmasını gerektiriyor ve yabancı anahtarlar "
        "açık. Devam edilirse bekleyen değişiklikler yazılacak, yabancı anahtarlar geçici "
        "olarak kapatılacak ve işlem sonunda değişiklikler yine yazılacak. Devam edilsin mi?",
        "This change needs a table rebuild while foreign keys are enabled. Continuing writes "
        "pending changes, temporarily disables foreign keys and writes the result. Continue?",
    ),
    "msg.fk_violations": ("Uyarı: {n} yabancı anahtar ihlali bulundu (Araçlar > Yabancı Anahtar "
                          "Kontrolü).",
                          "Warning: {n} foreign key violations found (Tools > Foreign-Key "
                          "Check)."),
    "msg.commit_first_sql": (
        "Bu SQL (VACUUM, PRAGMA foreign_keys/journal_mode, ATTACH...) bir işlem (transaction) "
        "içinde çalışamaz. Önce bekleyen değişiklikler yazılsın mı?",
        "This SQL (VACUUM, PRAGMA foreign_keys/journal_mode, ATTACH...) cannot run inside a "
        "transaction. Write pending changes first?",
    ),
    "msg.commit_first_pragma": ("Bu pragma değişikliği için önce bekleyen değişiklikler "
                                "yazılmalı. Yazılsın mı?",
                                "Pending changes must be written before changing this pragma. "
                                "Write them?"),
    "msg.commit_first_vacuum": ("Sıkıştırmadan önce bekleyen değişiklikler yazılmalı. "
                                "Yazılsın mı?",
                                "Pending changes must be written before compacting. "
                                "Write them?"),
    "msg.vacuum_done": ("Veritabanı sıkıştırıldı.\nÖnce: {before}\nSonra: {after}",
                        "Database compacted.\nBefore: {before}\nAfter: {after}"),
    "msg.integrity_ok": ("Bütünlük kontrolü başarılı: sorun bulunmadı (ok).",
                         "Integrity check passed: no problems found (ok)."),
    "msg.integrity_bad": ("Bütünlük kontrolü {n} sorun buldu:",
                          "Integrity check found {n} problem(s):"),
    "msg.fk_ok": ("Yabancı anahtar ihlali bulunamadı.", "No foreign key violations found."),
    "msg.fk_bad": ("{n} yabancı anahtar ihlali bulundu:", "{n} foreign key violation(s) found:"),
    "msg.import_failed": ("İçe aktarma başarısız oldu.", "Import failed."),
    "msg.import_done": ("{n} satır '{table}' tablosuna aktarıldı.",
                        "{n} rows imported into '{table}'."),
    "msg.import_sql_new_db": ("İçe aktarma için yeni veritabanı dosyası",
                              "New database file for the import"),
    "msg.confirm_import_sql": (
        "SQL dosyasındaki ifadeler açık veritabanında çalıştırılacak. (Dosyadaki BEGIN/COMMIT "
        "ifadeleri atlanır; işlem Değişiklikleri Geri Al ile geri alınabilir.) Devam edilsin mi?",
        "The statements of the SQL file will run on the open database. (BEGIN/COMMIT in the "
        "file are skipped; Revert Changes can undo the import.) Continue?",
    ),
    "msg.dump_failed": ("SQL dosyası içe aktarılamadı (satır {line}). İçe aktarma geri "
                        "alındı.\n\n{sql}",
                        "Could not import the SQL file (line {line}). The import was rolled "
                        "back.\n\n{sql}"),
    "msg.dump_done": ("{n} ifade çalıştırıldı. Kalıcı olması için Değişiklikleri Yaz'ı "
                      "kullanın.",
                      "{n} statements executed. Use Write Changes to make them permanent."),
    "msg.export_failed": ("Dışa aktarma başarısız oldu.", "Export failed."),
    "msg.unexpected": ("Beklenmeyen bir hata oluştu. Ayrıntılar günlük dosyasına yazıldı:\n{log}",
                       "An unexpected error occurred. Details were written to:\n{log}"),
}
STRINGS.update(FEATURE_STRINGS)


def load_language(language: object) -> None:
    """Select the UI language ('tr' or 'en'); unknown values fall back to Turkish."""
    global _language
    _language = language if language in LANGUAGES else "tr"


def current_language() -> str:
    """The active UI language code."""
    return _language


def t(key: str, **kwargs: object) -> str:
    """Translate ``key`` and format it with ``kwargs``; unknown keys return the key itself."""
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry[LANGUAGES.index(_language)]
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return text
    return text


def format_int(number: int) -> str:
    """Integer with the thousands separator of the UI language (1.177 / 1,177)."""
    text = f"{number:,}"
    return text.replace(",", ".") if _language == "tr" else text


def format_percent(value: float) -> str:
    """Percentage in the style of the UI language (%37,7 / 37.7%)."""
    return f"%{value:.1f}".replace(".", ",") if _language == "tr" else f"{value:.1f}%"
