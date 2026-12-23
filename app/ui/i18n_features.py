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
