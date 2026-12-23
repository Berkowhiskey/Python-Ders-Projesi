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
