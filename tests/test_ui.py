"""Offscreen GUI tests: drive the main window like a user (dialogs auto-answered)."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def wait_idle(window, qapp, timeout: float = 10.0) -> None:
    """Process events until the background SQL query (if any) has finished."""
    import time

    end = time.monotonic() + timeout
    while window.sql_tab.is_running() and time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.005)
    qapp.processEvents()
    assert not window.sql_tab.is_running(), "background query did not finish"


def test_open_shows_schema_everywhere(window):
    tree = window.structure_tab.tree
    assert tree.topLevelItem(0).text(0).startswith("Tablolar (7)")
    assert window.browse_tab.table_combo.count() == 8  # 7 tables + 1 view
    assert window.schema_dock.tree.topLevelItemCount() == 4
    assert "demo.db" in window.windowTitle() and "*" not in window.windowTitle()


def test_browse_edit_and_dirty_title(window, qapp):
    window.browse_table("musteriler")
    model = window.browse_tab.model
    assert model.total_rows == 200 and model.rowCount() == 200
    index = model.index(0, 1)
    assert model.setData(index, "Zeynep Su")
    assert model.value(0, 1) == "Zeynep Su"
    qapp.processEvents()
    assert window.windowTitle().endswith("*")
    assert window.write_action.isEnabled()
    window.revert_changes()
    qapp.processEvents()
    assert not window.windowTitle().endswith("*")
    assert model.value(0, 1) != "Zeynep Su"


def test_numeric_edit_keeps_type(window):
    window.browse_table("urunler")
    model = window.browse_tab.model
    col = model.columns.index("stok")
    assert model.setData(model.index(0, col), "42")
    assert model.value(0, col) == 42


def test_lazy_loading_chunks(window):
    window.browse_table("siparis_detaylari")
    model = window.browse_tab.model
    assert model.total_rows == 1177 and model.rowCount() == 1000
    assert model.canFetchMore()
    model.fetchMore()
    assert model.rowCount() == 1177 and not model.canFetchMore()


def test_filters_and_sort(window):
    window.browse_table("urunler")
    model = window.browse_tab.model
    model.set_filters({"fiyat": ">1000"})
    assert 0 < model.total_rows < 45
    assert all(model.value(r, model.columns.index("fiyat")) > 1000
               for r in range(model.rowCount()))
    model.sort(model.columns.index("fiyat"), Qt.SortOrder.DescendingOrder)
    prices = [model.value(r, model.columns.index("fiyat")) for r in range(model.rowCount())]
    assert prices == sorted(prices, reverse=True)
    window.browse_tab.header.clear_filters()
    assert model.total_rows == 45


def test_insert_and_delete_rows(window):
    window.browse_table("kategoriler")
    tab = window.browse_tab
    tab._on_insert_clicked()
    assert tab.model.total_rows == 7
    assert window.errors == []
    tab.view.setCurrentIndex(tab.model.index(6, 0))
    tab.view.selectRow(6)
    tab._on_delete_clicked()
    assert tab.model.total_rows == 6


def test_view_is_read_only(window):
    window.browse_table("musteri_siparis_ozeti")
    model = window.browse_tab.model
    assert not model.editable
    assert not (model.flags(model.index(0, 0)) & Qt.ItemFlag.ItemIsEditable)
    assert not window.browse_tab.insert_button.isEnabled()


def test_edit_cell_dock_roundtrip(window, qapp):
    window.browse_table("urunler")
    tab = window.browse_tab
    gorsel = tab.model.columns.index("gorsel")
    row = next(r for r in range(tab.model.rowCount()) if tab.model.value(r, gorsel))
    tab.select_cell(row, gorsel)
    qapp.processEvents()
    dock = window.edit_cell_dock
    assert dock.mode_combo.currentIndex() == 2  # image mode for PNG BLOB
    tab.select_cell(0, 1)
    qapp.processEvents()
    dock.text_edit.setPlainText("Yeni ürün adı ğüşıöç")
    dock._on_apply_clicked()
    assert tab.model.value(0, 1) == "Yeni ürün adı ğüşıöç"
    dock._on_null_clicked()
    assert tab.model.value(0, 1) is None or window.errors  # NOT NULL column -> error shown
    dock.mode_combo.setCurrentIndex(1)
    dock.hex_edit.setPlainText("41 42")
    tab.select_cell(0, tab.model.columns.index("stok"))
    qapp.processEvents()
    dock.mode_combo.setCurrentIndex(1)
    dock.hex_edit.setPlainText("00 FF")
    dock._on_apply_clicked()
    assert tab.model.value(0, tab.model.columns.index("stok")) == b"\x00\xff"


def test_sql_tab_execution_and_error_line(window, qapp):
    sql_tab = window.sql_tab
    result = sql_tab.run_sql("SELECT ad, fiyat FROM urunler ORDER BY fiyat DESC LIMIT 3;")
    page = sql_tab.current_page()
    assert result.error is None and page.result_model.rowCount() == 3
    assert "3" in page.messages.toPlainText()
    page.editor.setPlainText("SELECT 1;\n\nSELECT * FROM yok;")
    sql_tab.run_all()
    wait_idle(window, qapp)
    assert "yok" in page.messages.toPlainText()
    assert page.editor._error_line == 3


def test_sql_ddl_refreshes_schema(window, qapp):
    window.sql_tab.run_sql('CREATE TABLE "yeni tablo" (a INTEGER);')
    qapp.processEvents()
    assert window.browse_tab.table_combo.findText("yeni tablo") >= 0
    assert window.windowTitle().endswith("*")
    window.db.rollback()
    qapp.processEvents()
    assert window.browse_tab.table_combo.findText("yeni tablo") < 0


def test_create_and_modify_table_via_actions(window, qapp, monkeypatch):
    from app.core import schema
    from app.core.table_ops import ColumnDef
    from app.ui.dialogs import create_table as ct

    def fake_exec(dialog):
        if dialog.modify_mode:
            dialog._def.columns.append(ColumnDef("not", "TEXT"))
            dialog._def.columns[1].type = "VARCHAR(100)"  # forces rebuild
        else:
            dialog.name_edit.setText("öğrenciler")
            dialog._on_add_clicked()
        dialog._on_changed()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ct.CreateTableDialog, "exec", fake_exec)
    window.create_table()
    qapp.processEvents()
    assert schema.get_column_names(window.db, "öğrenciler") == ["id", "alan2"]
    window.modify_table("kategoriler")
    qapp.processEvents()
    assert window.errors == []
    assert schema.get_column_names(window.db, "kategoriler")[-1] == "not"
    assert window.db.fetchone("SELECT COUNT(*) FROM kategoriler") == (6,)


def test_delete_and_create_index_actions(window, qapp, monkeypatch):
    from app.core import schema
    from app.ui.dialogs import create_index as ci

    def fake_exec(dialog):
        dialog.columns.item(1, 0).setCheckState(Qt.CheckState.Checked)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ci.CreateIndexDialog, "exec", fake_exec)
    window.create_index("musteriler")
    assert "idx_musteriler" in schema.list_indexes(window.db)
    window.delete_object("trigger", "trg_siparis_detay_stok")
    window.delete_object("view", "musteri_siparis_ozeti")
    qapp.processEvents()
    assert schema.list_triggers(window.db) == []
    assert window.browse_tab.table_combo.findText("musteri_siparis_ozeti") < 0


def test_csv_and_sql_export_import_actions(window, qapp, tmp_path, monkeypatch):
    from app.core import schema
    from app.ui import main_actions

    csv_path = tmp_path / "musteriler.csv"
    sql_path = tmp_path / "dump.sql"
    monkeypatch.setattr(main_actions.ExportCsvDialog, "exec",
                        lambda d: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(main_actions.ExportSqlDialog, "exec",
                        lambda d: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(main_actions.ImportCsvDialog, "exec",
                        lambda d: QDialog.DialogCode.Accepted)
    window.browse_table("musteriler")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(csv_path), ""))
    window.export_csv()
    assert csv_path.read_text(encoding="utf-8").count("\n") == 201
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(sql_path), ""))
    window.export_sql()
    assert "CREATE TABLE" in sql_path.read_text(encoding="utf-8")
    window.import_csv(str(csv_path))
    qapp.processEvents()
    assert window.errors == []
    assert window.db.fetchone("SELECT COUNT(*) FROM musteriler_2")[0] == 200  # no name clash
    window.db.rollback()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(sql_path), ""))
    window.close_database()
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        lambda *a, **k: (str(tmp_path / "from_dump.db"), ""))
    window.import_sql()
    qapp.processEvents()
    assert window.errors == []
    assert "musteriler" in schema.list_tables(window.db)
    assert window.db.in_transaction


def test_tools_and_pragmas(window, qapp, monkeypatch):
    from app.ui.dialogs import results

    shown = []
    monkeypatch.setattr(results.ResultsDialog, "exec", lambda d: shown.append(d.windowTitle()))
    window.integrity_check()
    window.foreign_key_check()
    window.browse_table("kategoriler")
    window.browse_tab.model.setData(window.browse_tab.model.index(0, 1), "X")
    window.compact_database()  # asks to write first (auto-answered Yes)
    assert len(shown) == 3 and not window.db.in_transaction
    tab = window.pragmas_tab
    tab._editors["foreign_keys"].setChecked(True)
    tab._editors["user_version"].setValue(5)
    tab._on_save_clicked()
    assert tab._loaded["foreign_keys"] is True and tab._loaded["user_version"] == 5


def test_recent_files_and_close_prompt(window, qapp):
    assert window.recent_files()[0].endswith("demo.db")
    window.browse_table("kategoriler")
    window.browse_tab.model.setData(window.browse_tab.model.index(0, 1), "Y")
    window.answers["question"] = QMessageBox.StandardButton.Cancel
    assert not window.close_database()
    assert window.db.is_open
    window.answers["question"] = QMessageBox.StandardButton.Discard
    assert window.close_database()
    assert not window.db.is_open and window.windowTitle() == "PyDB Browser"


def test_keyboard_shortcuts_execute_sql(window, qapp):
    from PySide6.QtTest import QTest

    window.show()
    window.raise_()
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window, 2000)
    window.tabs.setCurrentIndex(3)
    page = window.sql_tab.current_page()
    page.editor.setPlainText("SELECT 1;\nSELECT 2, 3;")
    page.editor.setFocus()
    qapp.processEvents()
    QTest.keyClick(page.editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    wait_idle(window, qapp)
    assert page.result_model.columnCount() == 2  # Ctrl+Return ran everything
    cursor = page.editor.textCursor()
    cursor.movePosition(cursor.MoveOperation.Start)
    page.editor.setTextCursor(cursor)
    QTest.keyClick(page.editor, Qt.Key.Key_F5, Qt.KeyboardModifier.ShiftModifier)
    wait_idle(window, qapp)
    assert page.result_model.columnCount() == 1  # Shift+F5 ran only line 1
    QTest.keyClick(page.editor, Qt.Key.Key_F5)
    wait_idle(window, qapp)
    assert page.result_model.columnCount() == 2  # F5 ran everything


def test_edit_cell_large_blob_is_protected(window, qapp):
    big = bytes(range(256)) * 400  # 100 KB, larger than the 64 KB preview
    window.browse_table("urunler")
    tab = window.browse_tab
    col = tab.model.columns.index("gorsel")
    tab.model.set_cell_value(0, col, big)
    tab.select_cell(0, col)
    qapp.processEvents()
    dock = window.edit_cell_dock
    assert dock.hex_edit.isReadOnly() and not dock.apply_button.isEnabled()
    dock._on_apply_clicked()
    assert tab.model.value(0, col) == big


def test_er_diagram_tab(window, qapp, tmp_path):
    er = window.er_tab
    window.show_er_diagram()
    qapp.processEvents()
    assert window.tabs.currentWidget() is er
    view = er.view
    assert len(view.items_by_name) == 7 and len(view.relation_items) >= 6
    assert "7" in er.info.text()
    # dragging a box keeps its position across a schema refresh
    item = view.items_by_name["urunler"]
    item.setPos(1234, 567)
    window.sql_tab.run_sql("CREATE TABLE er_yeni (id INTEGER PRIMARY KEY, "
                           "urun_id INTEGER REFERENCES urunler(id))")
    qapp.processEvents()
    assert er._dirty  # hidden tab: rebuilt lazily
    er.ensure_built()
    assert view.items_by_name["urunler"].pos().x() == 1234
    assert "er_yeni" in view.items_by_name and len(view.items_by_name) == 8
    # views option, export and auto layout
    er.views_check.setChecked(True)
    assert view.items_by_name["musteri_siparis_ozeti"].table.is_view
    png, svg = tmp_path / "er.png", tmp_path / "er.svg"
    assert view.export(png) and png.stat().st_size > 1000
    assert view.export(svg) and "<svg" in svg.read_text(encoding="utf-8")
    view.auto_arrange()
    assert view.items_by_name["urunler"].pos().x() != 1234
    # double click on a box browses the table
    view.table_activated.emit("kategoriler")
    assert window.browse_tab.current_table() == "kategoriler"


def test_theme_switch(window, qapp):
    from app.ui import theme
    from app.ui.app_settings import settings

    page = window.sql_tab.current_page()
    window.set_theme("dark")
    try:
        assert theme.is_dark() and settings().value("theme") == "dark"
        assert qapp.palette().window().color().lightness() < 100
        assert page.editor.colors == theme.DARK_EDITOR_COLORS
        assert window.theme_actions["dark"].isChecked()
        new_page = window.sql_tab.new_page()
        assert new_page.editor.colors["keyword"] == theme.DARK_EDITOR_COLORS["keyword"]
        assert "errorLabel" in qapp.styleSheet()
    finally:
        window.set_theme("light")
    assert qapp.palette().window().color().lightness() > 150
    assert page.editor.colors == theme.LIGHT_EDITOR_COLORS
    assert theme.apply_theme("bogus") == "light"


def test_display_text_formats(qapp):
    from app.ui.models.cell_format import display_text

    assert display_text(5583.849999999999) == "5583.85"
    assert display_text(2.0) == "2.0" and display_text(0.1 + 0.2) == "0.3"
    assert display_text(None, "∅") == "∅" and display_text("a\nb") == "a ⏎ b"
    assert "5" in display_text(b"\x00" * 5)


def test_query_history_and_favorites(window, qapp, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    dock = window.history_dock
    window.sql_tab.run_sql("SELECT COUNT(*) FROM çalışanlar")
    window.sql_tab.run_sql("SELECT ad FROM urunler")
    assert dock.tree.topLevelItemCount() == 2
    assert (tmp_path / "data" / "history.json").exists()  # never the real home folder
    dock.search.setText("ÇALIŞAN")
    assert dock.tree.topLevelItemCount() == 1
    dock.search.clear()

    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Ürün adları", True))
    dock.tree.setCurrentItem(dock.tree.topLevelItem(0))
    dock.favorite_button.click()
    dock.scope.setCurrentIndex(1)
    assert dock.tree.topLevelItemCount() == 1
    assert "[Ürün adları]" in dock.tree.topLevelItem(0).text(2)

    # snippet from the editor
    page = window.sql_tab.current_page()
    page.editor.setPlainText("SELECT * FROM kategoriler")
    window.sql_tab.favorite_button.click()
    assert dock.tree.topLevelItemCount() == 2

    # double click / "open in editor" puts the SQL into a new tab (editor not empty)
    count = window.sql_tab.tabs.count()
    dock.tree.setCurrentItem(dock.tree.topLevelItem(1))
    dock.use_button.click()
    assert window.sql_tab.tabs.count() == count + 1
    assert window.sql_tab.current_page().editor.toPlainText() == "SELECT ad FROM urunler"

    dock.scope.setCurrentIndex(0)
    dock.clear_button.click()  # answered "Yes"; favourites are kept
    assert dock.tree.topLevelItemCount() == 2
    dock.tree.setCurrentItem(dock.tree.topLevelItem(0))
    dock.delete_button.click()
    assert dock.tree.topLevelItemCount() == 1


def test_sql_autocompletion(window, qapp):
    from PySide6.QtTest import QTest

    page = window.sql_tab.current_page()
    editor = page.editor
    popup = editor.completer.popup()
    window.tabs.setCurrentWidget(window.sql_tab)
    editor.setPlainText("SELECT * FROM ")
    editor.moveCursor(editor.textCursor().MoveOperation.End)
    QTest.keyClicks(editor, "musk")
    assert not popup.isVisible()  # no table starts with "musk"
    QTest.keyClick(editor, Qt.Key.Key_Backspace)  # "mus"
    QTest.keyClick(editor, Qt.Key.Key_T)  # "must"
    assert popup.isVisible()
    assert editor.completer.model().index(0, 0).data() == "musteriler"
    QTest.keyClick(editor, Qt.Key.Key_Return)
    assert editor.toPlainText() == "SELECT * FROM musteriler"
    assert not popup.isVisible()

    # alias-qualified columns, accepted with Tab
    editor.setPlainText("SELECT  FROM urunler u")
    cursor = editor.textCursor()
    cursor.setPosition(len("SELECT "))
    editor.setTextCursor(cursor)
    QTest.keyClicks(editor, "u.fi")
    assert popup.isVisible() and editor.completer.model().rowCount() == 1
    QTest.keyClick(editor, Qt.Key.Key_Tab)
    assert editor.toPlainText() == "SELECT u.fiyat FROM urunler u"

    # Ctrl+Space forces the popup, Escape closes it; new DDL is picked up
    window.sql_tab.run_sql("CREATE TABLE tamamlama_testi (x)")
    qapp.processEvents()
    editor.setPlainText("tama")
    editor.moveCursor(editor.textCursor().MoveOperation.End)
    QTest.keyClick(editor, Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier)
    assert popup.isVisible()
    assert editor.completer.model().index(0, 0).data() == "tamamlama_testi"
    QTest.keyClick(editor, Qt.Key.Key_Escape)
    assert not popup.isVisible() and editor.toPlainText() == "tama"
    # new tabs get the schema too
    assert "musteriler" in window.sql_tab.new_page().editor.completer.columns


def test_background_query_and_cancel(window, qapp):
    import time

    tab = window.sql_tab
    page = tab.current_page()
    # a normal background run: results arrive through signals, DDL refreshes the schema
    page.editor.setPlainText("CREATE TABLE arka (x); INSERT INTO arka VALUES (1); "
                             "SELECT COUNT(*) FROM urunler;")
    tab.run_all()
    wait_idle(window, qapp)
    assert page.result_model.rows == [(45,)]
    assert window.browse_tab.table_combo.findText("arka") >= 0
    assert window.windowTitle().endswith("*") and window.write_action.isEnabled()

    # an endless query keeps the UI alive and can be cancelled
    page.editor.setPlainText("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) "
                             "SELECT COUNT(*) FROM c;")
    tab.run_all()
    assert tab.is_running() and tab.stop_button.isEnabled() and not tab.run_button.isEnabled()
    assert not window.tabs.isTabEnabled(window.tabs.indexOf(window.browse_area))
    assert not window.write_action.isEnabled() and not window.open_action.isEnabled()
    end = time.monotonic() + 0.3
    while time.monotonic() < end:  # the event loop keeps running meanwhile
        qapp.processEvents()
        time.sleep(0.01)
    assert tab.is_running()
    tab.run_all()  # a second run while busy is ignored
    tab.stop_button.click()
    wait_idle(window, qapp)
    assert "interrupt" in page.messages.toPlainText().lower()
    assert "iptal" in page.messages.toPlainText().lower()
    assert page.editor._error_line is None
    assert window.tabs.isTabEnabled(window.tabs.indexOf(window.browse_area))
    assert window.write_action.isEnabled()  # the earlier changes are still pending
    assert window.db.fetchone("SELECT COUNT(*) FROM arka") == (1,)


def test_editor_find_replace_comment_format(window, qapp):
    from PySide6.QtTest import QTest

    page = window.sql_tab.current_page()
    editor, bar = page.editor, page.find_bar
    editor.setPlainText("select ad from urunler where ad like 'ad%';\nselect kadar from t;")
    bar.show_bar(replace=True)
    assert not bar.isHidden() and not bar.replace_edit.isHidden()
    bar.find_edit.setText("ad")
    assert len(bar.matches) == 4 and len(editor._matches) == 4
    bar.word_check.setChecked(True)
    assert len(bar.matches) == 3  # "kadar" excluded
    assert editor.textCursor().selectedText() == "ad"
    bar.find_next()
    bar.find_next(backward=True)
    assert "1 / 3" in bar.count_label.text()
    bar.replace_edit.setText("isim")
    bar.replace_current()
    assert editor.toPlainText().startswith("select isim from")
    assert bar.replace_everything() == 2
    assert "ad" not in editor.toPlainText().replace("kadar", "")
    editor.undo()  # replace-all is one undo step
    assert editor.toPlainText().count("ad") == 3
    QTest.keyClick(bar.find_edit, Qt.Key.Key_Escape)
    assert bar.isHidden() and editor._matches == []

    # Ctrl+/ comments the current line, again uncomments it
    editor.setPlainText("SELECT 1;\nSELECT 2;")
    editor.moveCursor(editor.textCursor().MoveOperation.Start)
    QTest.keyClick(editor, Qt.Key.Key_Slash, Qt.KeyboardModifier.ControlModifier)
    assert editor.toPlainText() == "-- SELECT 1;\nSELECT 2;"
    editor.selectAll()
    editor.toggle_comment()
    assert editor.toPlainText() == "-- -- SELECT 1;\n-- SELECT 2;"
    editor.toggle_comment()
    assert editor.toPlainText() == "-- SELECT 1;\nSELECT 2;"

    editor.setPlainText("select a, b from t where x = 1 and y = 2")
    editor.format_sql()
    assert editor.toPlainText() == "SELECT a,\n    b\nFROM t\nWHERE x = 1\n    AND y = 2"
    editor.undo()
    assert editor.toPlainText() == "select a, b from t where x = 1 and y = 2"


def test_query_plan_view(window, qapp):
    from app.core.query import ScriptResult

    tab = window.sql_tab
    page = tab.current_page()
    page.editor.setPlainText("SELECT 1;\nSELECT * FROM siparisler WHERE musteri_id = 5;")
    cursor = page.editor.textCursor()
    cursor.movePosition(cursor.MoveOperation.End)
    page.editor.setTextCursor(cursor)
    tab.explain_current()  # Ctrl+E
    tree = page.plan_tree
    assert page.result_tabs.currentWidget() is tree and tree.topLevelItemCount() >= 1
    top = tree.topLevelItem(0)
    assert "idx_siparisler_musteri" in top.text(0) and "✓" in top.text(1)
    assert not window.db.in_transaction
    page.editor.setPlainText("SELECT * FROM yok_boyle")
    tab.explain_current()
    assert "yok_boyle" in page.messages.toPlainText() and page.editor._error_line == 1
    tab.run_sql("SELECT 2")
    assert page.result_tabs.currentWidget() is page.result_view
    page.show_result(ScriptResult())  # an empty result never crashes


def test_extra_formats_and_copy_as(window, qapp, tmp_path, monkeypatch):
    import json

    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QInputDialog

    from app.ui.widgets.grid_copy import copy_as_insert, copy_as_markdown

    out = {"path": ""}
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (out["path"], ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (out["path"], ""))
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: ("kategoriler", True))
    for fmt, name in (("json", "k.json"), ("markdown", "k.md"), ("html", "k")):
        out["path"] = str(tmp_path / name)
        window.export_table_format(fmt)
    data = json.loads((tmp_path / "k.json").read_text(encoding="utf-8"))
    assert len(data) == 6 and "ad" in data[0]
    assert (tmp_path / "k.md").read_text(encoding="utf-8").startswith("| id |")
    assert "<table>" in (tmp_path / "k.html").read_text(encoding="utf-8")  # suffix added

    # query result as JSON, then import it back as a new table
    window.sql_tab.run_sql("SELECT id, ad FROM urunler WHERE id <= 3")
    out["path"] = str(tmp_path / "sonuc.json")
    window.sql_tab._on_export_clicked("json")
    assert len(json.loads((tmp_path / "sonuc.json").read_text(encoding="utf-8"))) == 3
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("json_ürünler", True))
    window.import_json()
    assert window.db.fetchone('SELECT COUNT(*) FROM "json_ürünler"') == (3,)
    assert window.browse_tab.current_table() == "json_ürünler"
    assert not window.errors

    # copy the first two rows of two columns as INSERT / Markdown
    view = window.browse_tab.view
    model = view.model()
    selection = view.selectionModel()
    selection.clearSelection()
    for row in (0, 1):
        for col in (0, 1):
            selection.select(model.index(row, col), QItemSelectionModel.SelectionFlag.Select)
    copy_as_insert(view, window.browse_tab.current_table())
    text = qapp.clipboard().text()
    assert text.count("INSERT INTO \"json_ürünler\"") == 2 and '("id", "ad")' in text
    window.db.execute(text.splitlines()[0].replace("VALUES (1,", "VALUES (99,"))
    copy_as_markdown(window.sql_tab.current_page().result_view)  # nothing selected: no-op
    page = window.sql_tab.current_page()
    page.result_view.selectAll()
    copy_as_markdown(page.result_view)
    assert qapp.clipboard().text().startswith("| id | ad |")


def test_plot_dock(window, qapp, tmp_path):
    from app.core.plot_data import X_CATEGORY, X_DATE

    dock = window.plot_dock
    window.browse_table("urunler")
    window.show_plot()
    assert dock.canvas is not None and dock.source_combo.currentData() == "browse"
    assert dock.selected_y_names() == ["fiyat"]  # ids are skipped by default
    ax = dock.figure.axes[0]
    assert len(ax.lines) == 1 and len(ax.lines[0].get_xdata()) == 45
    dock.x_combo.setCurrentText("ad")
    assert dock.current_data().x_kind == X_CATEGORY
    dock.chart_combo.setCurrentIndex(dock.chart_combo.findData("bar"))
    assert len(dock.figure.axes[0].patches) == 45
    png = tmp_path / "plot.png"
    dock.save_png(png)
    assert png.read_bytes()[:4] == b"\x89PNG"

    window.sql_tab.run_sql("SELECT tarih, toplam, durum FROM siparisler ORDER BY id LIMIT 40")
    dock.set_source("sql")
    dock.x_combo.setCurrentText("tarih")
    data = dock.current_data()
    assert data.x_kind == X_DATE and len(data.x) == 40 and data.series[0].name == "toplam"
    window.set_theme("dark")
    window.set_theme("light")  # redraw with both palettes must not fail
    dock.y_list.item(1).setCheckState(Qt.CheckState.Unchecked)
    assert "Y" in dock.info.text() or "sütun" in dock.info.text()


def test_stats_dialog(window, qapp, monkeypatch):
    from app.ui.dialogs.stats_dialog import StatsDialog

    shown = []
    monkeypatch.setattr(StatsDialog, "exec", lambda self: shown.append(self) or 0)
    window.show_stats()
    dialog = shown[0]
    assert dialog.table.rowCount() == 7
    assert dialog.table.item(0, 1).text() == "1.177"  # most rows first
    dialog.copy_markdown()
    assert qapp.clipboard().text().startswith("| Tablo | Satır |")
    assert window.stats_action.isEnabled()


def test_number_formats_follow_language():
    from app.ui import i18n

    try:
        i18n.load_language("en")
        assert i18n.format_int(1177) == "1,177" and i18n.format_percent(37.66) == "37.7%"
    finally:
        i18n.load_language("tr")
    assert i18n.format_int(1177) == "1.177" and i18n.format_percent(37.66) == "%37,7"


def _visible_texts(window):
    from PySide6.QtWidgets import (
        QAbstractButton,
        QDockWidget,
        QGroupBox,
        QLabel,
        QMenu,
        QTabWidget,
        QTreeWidget,
    )

    texts = []
    for widget in window.findChildren(QAbstractButton):
        texts += [widget.text(), widget.toolTip()]
    for widget in window.findChildren(QLabel):
        texts.append(widget.text())
    for widget in window.findChildren(QGroupBox) + window.findChildren(QDockWidget):
        texts.append(widget.title() if isinstance(widget, QGroupBox) else widget.windowTitle())
    for tabs in window.findChildren(QTabWidget):
        texts += [tabs.tabText(i) for i in range(tabs.count())]
    for tree in window.findChildren(QTreeWidget):
        header = tree.headerItem()
        texts += [header.text(i) for i in range(header.columnCount())]
    for menu in window.findChildren(QMenu):
        texts += [a.text() for a in menu.actions()] + [menu.title()]
    return [x for x in texts if x]


def test_english_ui_has_no_turkish_texts(qapp, tmp_path, monkeypatch):
    import re

    from app.ui import i18n
    from app.ui.app_settings import settings
    from app.ui.main_window import MainWindow

    monkeypatch.setenv("PYDB_DATA_DIR", str(tmp_path))
    settings().setValue("language", "en")
    try:
        win = MainWindow()
        allowed = {"Türkçe", "Dil / Language"}
        turkish = [x for x in _visible_texts(win)
                   if x not in allowed and re.search("[çğıİşöüÇĞŞÖÜ]", x)]
        assert turkish == []
        assert win.tabs.tabText(0) == "Database Structure"
        win.close()
        win.deleteLater()
    finally:
        settings().setValue("language", "tr")
        i18n.load_language("tr")


def test_language_switch_restarts(window, qapp, monkeypatch):
    from PySide6.QtCore import QProcess

    from app.ui.app_settings import settings
    from app.ui.i18n import current_language

    started = []
    monkeypatch.setattr(QProcess, "startDetached", lambda *a: started.append(a) or True)
    try:
        window.answers["question"] = QMessageBox.StandardButton.No
        window.set_language("en")
        assert settings().value("language") == "en" and not started
        assert window.language_actions["en"].isChecked() and current_language() == "tr"
        window.answers["question"] = QMessageBox.StandardButton.Yes
        window.set_language("en")
        assert started and started[0][1][0].endswith("main.py")
        assert started[0][1][1].endswith("demo.db")  # the open database is reopened
        assert not window.db.is_open
    finally:
        settings().setValue("language", "tr")


def test_help_dialogs_and_tab_shortcuts(window, qapp, monkeypatch):
    from app import TEAM_MEMBERS, __version__
    from app.ui.dialogs.help_dialogs import SHORTCUTS, AboutDialog, ShortcutsDialog

    shown = []
    monkeypatch.setattr(ShortcutsDialog, "exec", lambda self: shown.append(self) or 0)
    monkeypatch.setattr(AboutDialog, "exec", lambda self: shown.append(self) or 0)
    window.show_shortcuts()
    dialog = shown[0]
    assert dialog.entry_count() == len(SHORTCUTS)
    dialog.search.setText("biçimlendir")
    assert dialog.entry_count() == 1
    dialog.search.setText("ctrl+e")
    assert dialog.entry_count() == 1
    window.show_about()
    about = shown[1].label.text()
    assert __version__ in about and TEAM_MEMBERS[0] in about and "SQLite" in about
    assert window.shortcuts_action.shortcut().toString() == "F1"
    assert [a.shortcut().toString() for a in window.tab_actions] == [
        f"Ctrl+{i}" for i in range(1, 6)]
    window.tab_actions[4].trigger()
    assert window.tabs.currentWidget() is window.er_tab
    window.tab_actions[1].trigger()
    assert window.tabs.currentWidget() is window.browse_area


def test_conditional_formatting(window, qapp, monkeypatch):
    from PySide6.QtGui import QColor

    from app.core.cond_format import FormatRule
    from app.ui.dialogs.cond_format_dialog import CondFormatDialog

    window.browse_table("urunler")
    tab = window.browse_tab
    model = tab.model
    col = model.columns.index("fiyat")
    expensive = next(r for r in range(model.rowCount()) if model.value(r, col) > 1000)
    cheap = next(r for r in range(model.rowCount()) if model.value(r, col) < 100)
    bg = Qt.ItemDataRole.BackgroundRole

    def accept(dialog):
        assert dialog.rules() == []  # an empty starter row is ignored
        dialog.grid.cellWidget(0, 0).setCurrentText("fiyat")
        dialog.grid.cellWidget(0, 1).setText(">1000")
        dialog.grid.cellWidget(0, 4).setChecked(True)
        dialog.add_rule(FormatRule("ad", "kitap", "#b7e4c7"))
        return CondFormatDialog.DialogCode.Accepted

    monkeypatch.setattr(CondFormatDialog, "exec", accept)
    tab.edit_format_rules()
    assert len(model.format_rules) == 2
    color = model.data(model.index(expensive, col), bg).color()
    assert color == QColor("#ffe08a")
    assert model.data(model.index(expensive, col), Qt.ItemDataRole.FontRole).bold()
    assert model.data(model.index(cheap, col), bg) is None
    # remembered per table: another table has no rules, coming back restores them
    window.browse_table("kategoriler")
    assert tab.model.format_rules == []
    window.browse_table("urunler")
    assert [r.condition for r in tab.model.format_rules] == [">1000", "kitap"]
    tab.set_format_rules([])
    assert tab.model.data(tab.model.index(expensive, col), bg) is None


def test_preferences_dialog_applies_everywhere(window, qapp, monkeypatch):
    from app.ui import preferences
    from app.ui.dialogs.import_csv import encoding_combo
    from app.ui.dialogs.preferences_dialog import PreferencesDialog

    original_font = qapp.font().pointSize()

    def accept(dialog):
        dialog.editor_font.setValue(16)
        dialog.ui_font.setValue(13)
        dialog.encoding.setCurrentText("cp1254")
        dialog.chunk.setValue(200)
        dialog.null_text.setText("∅")
        return PreferencesDialog.DialogCode.Accepted

    monkeypatch.setattr(PreferencesDialog, "exec", accept)
    try:
        window.show_preferences()
        prefs = preferences.current()
        assert (prefs.editor_font_size, prefs.chunk_size, prefs.null_text) == (16, 200, "∅")
        assert preferences.load() == prefs  # persisted in QSettings
        assert window.sql_tab.current_page().editor.font().pointSize() == 16
        assert window.sql_tab.new_page().editor.font().pointSize() == 16
        assert qapp.font().pointSize() == 13
        assert encoding_combo().currentText() == "cp1254"
        window.browse_table("siparis_detaylari")  # 1177 rows
        model = window.browse_tab.model
        model.reload()
        assert model.rowCount() == 200 and model.canFetchMore()
        window.browse_table("urunler")
        model = window.browse_tab.model
        col = model.columns.index("gorsel")
        null_row = next(r for r in range(model.rowCount()) if model.value(r, col) is None)
        assert model.data(model.index(null_row, col)) == "∅"
        assert preferences.Preferences(99, -5, "bogus", 1, "").normalized() == \
            preferences.Preferences(32, 0, "utf-8", 100, "NULL")
    finally:
        window.apply_preferences(preferences.save(preferences.Preferences()))
    assert qapp.font().pointSize() == original_font


def test_generate_test_data(window, qapp, monkeypatch):
    from app.ui.dialogs.fake_data_dialog import FakeDataDialog

    seen = []

    def accept(dialog):
        seen.append(dialog)
        assert dialog.table() == "siparisler" and dialog.preview.rowCount() == 6
        assert "musteri_id" in dialog.preview.horizontalHeaderItem(0).text()
        dialog.count_spin.setValue(250)
        return FakeDataDialog.DialogCode.Accepted

    monkeypatch.setattr(FakeDataDialog, "exec", accept)
    window.browse_table("siparisler")
    window.generate_test_data()
    assert seen and window.db.fetchone("SELECT COUNT(*) FROM siparisler") == (750,)
    assert window.browse_tab.model.total_rows == 750
    assert window.windowTitle().endswith("*")
    window.db.rollback()
    window.sql_tab.run_sql("CREATE TABLE ebeveyn (id INTEGER PRIMARY KEY); "
                           "CREATE TABLE cocuk (eid INTEGER NOT NULL REFERENCES ebeveyn(id))")
    dialog = FakeDataDialog(window.db, ["cocuk"], "cocuk", window)
    assert not dialog.ok_button.isEnabled() and "ebeveyn" in dialog.plan_label.text()


def test_multiple_browse_panes(window, qapp):
    area = window.browse_area
    window.browse_table("urunler")
    primary = area.primary
    window.new_browse_pane()
    assert len(area.panes()) == 2
    second = area.panes()[1]
    assert window.browse_tab is second  # a new pane becomes active
    assert second.current_table() and second.current_table() != "urunler"
    assert "2 / 2" in area.active_label.text()
    window.browse_table("kategoriler")  # goes to the active pane
    assert second.current_table() == "kategoriler" and primary.current_table() == "urunler"

    # Edit Cell writes into the pane whose cell was selected
    second.select_cell(0, 1)
    qapp.processEvents()
    area.set_active(primary)
    window.edit_cell_dock.value_applied.emit("Yeni Kategori")
    assert window.db.fetchone("SELECT ad FROM kategoriler WHERE id = 1") == ("Yeni Kategori",)

    # schema changes and SQL writes reach every pane
    window.sql_tab.run_sql("CREATE TABLE panel_testi (x)")
    qapp.processEvents()
    assert all(p.table_combo.findText("panel_testi") >= 0 for p in area.panes())
    window.sql_tab.run_sql("UPDATE urunler SET ad = 'Değişti' WHERE id = 1")
    qapp.processEvents()
    col = primary.model.columns.index("ad")
    assert primary.model.value(0, col) == "Değişti"

    for _ in range(5):
        window.new_browse_pane()
    assert len(area.panes()) == 4 and not area.add_button.isEnabled()
    area.toggle_orientation()
    assert area.splitter.orientation() == Qt.Orientation.Vertical
    for pane in area.panes()[1:]:
        pane.close_requested.emit()
    qapp.processEvents()
    assert area.panes() == [primary] and window.browse_tab is primary
    area.close_pane(primary)  # the primary pane cannot be closed
    assert area.panes() == [primary]


def test_closing_warns_about_sql_that_was_never_saved(window, qapp):
    editor = window.sql_tab.current_page().editor
    assert not window.sql_tab.has_unsaved_pages()  # an empty page needs no warning
    editor.insertPlainText("SELECT 'önemli sorgu';")
    window.answers["question"] = QMessageBox.StandardButton.No
    assert not window.close()
    assert "önemli sorgu" in editor.toPlainText() and window.db.is_open
    window.answers["question"] = QMessageBox.StandardButton.Yes


def test_grid_edits_one_row_of_a_table_with_a_rowid_column(window):
    window.db.execute("CREATE TABLE r (rowid TEXT, v TEXT)")
    window.db.executemany("INSERT INTO r VALUES (?, ?)", [("a", "1"), ("a", "2")])
    window.browse_table("r")
    model = window.browse_tab.model
    assert model.setData(model.index(0, 1), "x")
    assert window.db.fetchall("SELECT v FROM r") == [("x",), ("2",)]
    assert model.delete_rows([0]) == 1 and model.total_rows == 1
    window.db.execute("CREATE TABLE hidden (rowid, _rowid_, oid)")
    window.browse_table("hidden")
    assert not window.browse_tab.model.editable


def test_generated_columns_are_shown_in_place_and_read_only(window):
    window.db.execute("CREATE TABLE g (a INT, b INT GENERATED ALWAYS AS (a * 2), c TEXT)")
    window.db.execute("INSERT INTO g (a, c) VALUES (1, 'x')")
    window.browse_table("g")
    model = window.browse_tab.model
    assert model.columns == ["a", "b", "c"]
    assert [model.value(0, i) for i in range(3)] == [1, 2, "x"]
    assert not model.flags(model.index(0, 1)) & Qt.ItemFlag.ItemIsEditable
    assert not model.set_cell_value(0, 1, 5)
    assert model.setData(model.index(0, 0), "4")
    assert model.value(0, 1) == 8 and window.errors == []


def test_shift_click_sorts_by_several_columns(window, qapp):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    from app.ui.widgets.grid_copy import selection_data

    window.show()
    window.browse_table("musteriler")
    tab = window.browse_tab
    model, header = tab.model, tab.header
    qapp.processEvents()

    def click(column, modifier=Qt.KeyboardModifier.NoModifier):
        x = header.sectionViewportPosition(model.columns.index(column)) + 12
        QTest.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, modifier, QPoint(x, 6))

    shift = Qt.KeyboardModifier.ShiftModifier
    click("sehir")
    assert model.query.sort == [("sehir", "ASC")] and header.isSortIndicatorShown()
    click("sehir")
    assert model.query.sort == [("sehir", "DESC")]
    click("sehir")
    click("id", shift)
    click("id", shift)
    assert model.query.sort == [("sehir", "ASC"), ("id", "DESC")]
    horizontal = Qt.Orientation.Horizontal
    city, key = model.columns.index("sehir"), model.columns.index("id")
    assert model.headerData(city, horizontal) == "sehir ▲1"
    assert model.headerData(key, horizontal) == "id ▼2"
    pairs = [(model.value(r, city), model.value(r, key)) for r in range(model.rowCount())]
    for (city_a, id_a), (city_b, id_b) in zip(pairs, pairs[1:], strict=False):
        assert city_a != city_b or id_a > id_b
    assert not tab.view.selectionModel().hasSelection()  # titles sort, they do not select
    tab.view.selectAll()
    assert selection_data(tab.view)[0] == model.columns  # copied names have no arrows
    model.set_filters({"id": "<100"})
    window.db.execute("CREATE TABLE yeni (a)")  # a schema refresh keeps the sort and filter
    qapp.processEvents()
    assert model.total_rows == 99
    assert model.query.sort == [("sehir", "ASC"), ("id", "DESC")]
    click("id", shift)
    assert model.headerData(city, horizontal) == "sehir"
    window.browse_table("urunler")
    assert model.query.sort == [] and not header.isSortIndicatorShown()


def test_create_view_and_trigger_dialogs(window, qapp, monkeypatch):
    from app.core import schema
    from app.ui.dialogs.create_view import CreateTriggerDialog, CreateViewDialog

    attempts = []

    def view_exec(dialog):
        attempts.append(dialog)
        ok = dialog.button_box.button(dialog.button_box.StandardButton.Ok)
        if len(attempts) == 1:
            assert not ok.isEnabled() and dialog.error_label.text()
            dialog.name_edit.setText("pahalı ürünler")
            dialog.editor.setPlainText("SELECT ad, fiyatt FROM urunler WHERE fiyat > 1000;")
        else:  # the same dialog comes back with the text still there
            assert dialog is attempts[0] and "fiyatt" in dialog.editor.toPlainText()
            dialog.editor.setPlainText("SELECT ad, fiyat FROM urunler WHERE fiyat > 1000;")
        assert ok.isEnabled()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(CreateViewDialog, "exec", view_exec)
    window.create_view_action.trigger()
    qapp.processEvents()
    assert len(attempts) == 2 and len(window.errors) == 1 and "fiyatt" in window.errors[0]
    window.browse_table("pahalı ürünler")
    assert window.browse_tab.model.total_rows == 5

    def trigger_exec(dialog):
        assert dialog.table_combo.currentText() == "urunler"
        dialog.name_edit.setText("trg_ad")
        dialog.event_combo.setCurrentText("UPDATE")
        dialog.column_list.item(1).setCheckState(Qt.CheckState.Checked)
        dialog.when_edit.setText("NEW.ad <> OLD.ad")
        dialog.editor.setPlainText("INSERT INTO kategoriler (ad) VALUES (NEW.ad)")
        assert 'UPDATE OF "ad" ON "urunler"' in dialog.preview.toPlainText()
        dialog.table_combo.setCurrentText("pahalı ürünler")
        assert dialog.timing_combo.currentText() == "INSTEAD OF"
        dialog.table_combo.setCurrentText("urunler")
        dialog.column_list.item(1).setCheckState(Qt.CheckState.Checked)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(CreateTriggerDialog, "exec", trigger_exec)
    window.structure_tab.create_trigger_requested.emit("urunler")
    assert "trg_ad" in schema.list_triggers(window.db)
    window.db.execute("UPDATE urunler SET ad = 'Yeni ad' WHERE id = 1")
    assert window.db.fetchone("SELECT COUNT(*) FROM kategoriler WHERE ad = 'Yeni ad'") == (1,)


def test_backup_action(window, tmp_path):
    window.backup_action.trigger()
    copies = list(tmp_path.glob("demo_yedek_*.db"))
    assert len(copies) == 1 and copies[0].name in window.statusBar().currentMessage()
    assert window.db.path.name == "demo.db" and not window.db.in_transaction
    window.db.execute("DELETE FROM stok_hareketleri")
    window.backup_action.trigger()
    assert len(list(tmp_path.glob("demo_yedek_*.db"))) == 2
    assert "Yazılmamış" in window.statusBar().currentMessage()
    window.db.rollback()
    window.close_database()
    assert not window.backup_action.isEnabled()


def test_cancel_button_stops_an_import(window, qapp, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QProgressDialog

    from app.core import schema
    from app.ui import main_actions, progress

    path = tmp_path / "büyük.csv"
    path.write_text("a,b\n" + "1,x\n" * 60_000, encoding="utf-8")
    monkeypatch.setattr(main_actions.ImportCsvDialog, "exec",
                        lambda d: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(progress, "SHOW_AFTER_MS", 0)
    monkeypatch.setattr(progress, "REFRESH_S", 0)
    window.show()
    seen = []
    original = QProgressDialog.setValue

    def set_value(dialog, value):
        original(dialog, value)
        seen.append(value)
        assert window._busy and not window.import_csv_action.isEnabled()
        if value > 600:
            dialog.cancel()

    monkeypatch.setattr(QProgressDialog, "setValue", set_value)
    window.tabs.setCurrentWidget(window.pragmas_tab)
    window.import_csv(str(path))
    assert window.tabs.currentWidget() is window.pragmas_tab  # the user is not moved away
    qapp.processEvents()
    assert seen[-1] > 600 and "iptal" in window.statusBar().currentMessage()
    assert "büyük" not in schema.list_tables(window.db) and window.errors == []
    assert not window._busy and window.import_csv_action.isEnabled()
    assert not window.windowTitle().endswith("*")
    monkeypatch.setattr(QProgressDialog, "setValue", original)
    window.import_csv(str(path))
    assert window.browse_tab.current_table() == "büyük"
    assert window.browse_tab.model.total_rows == 60_000


def test_browse_find_and_replace(window, qapp):
    from PySide6.QtTest import QTest

    window.show()
    window.browse_table("siparis_detaylari")
    tab, bar = window.browse_tab, window.browse_tab.find_bar
    tab.view.setFocus()
    qapp.processEvents()
    QTest.keyClick(tab.view, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    assert bar.isVisible() and not bar.replace_edit.isVisible()
    # a match beyond the 1000 loaded rows is found and loaded
    last = window.db.fetchone("SELECT siparis_id FROM siparis_detaylari "
                              "ORDER BY rowid DESC LIMIT 1")[0]
    bar.column_combo.setCurrentText("siparis_id")
    bar.find_edit.setText(str(last))
    QTest.keyClick(bar.find_edit, Qt.Key.Key_Return)
    row = tab.view.currentIndex().row()
    assert row >= 1000 and tab.model.value(row, 0) == last
    bar.find_edit.setText("yok böyle bir şey")
    assert not tab.find_next() and bar.message.text() == "Bulunamadı"

    window.browse_table("musteriler")
    model = tab.model
    city = model.columns.index("sehir")
    assert bar.column() is None  # the column belonged to the other table
    total = window.db.fetchone("SELECT COUNT(*) FROM musteriler WHERE sehir = 'İzmir'")[0]
    model.set_filters({"sehir": "izmir"})
    tab.view.setCurrentIndex(model.index(0, 0))
    bar.show_bar(replace=True)
    bar.find_edit.setText("izmir")
    bar.replace_edit.setText("Manisa")
    tab.replace_current()  # goes to the first match
    assert tab.view.currentIndex().column() == city and not window.db.in_transaction
    tab.replace_current()  # replaces it; the row leaves the filter, the next one is selected
    assert model.total_rows == total - 1
    assert tab.view.currentIndex().row() == 0 and model.value(0, city) == "İzmir"
    bar.replace_edit.setText("İzmirli")  # still matches: goes on instead of repeating
    row = tab.view.currentIndex().row()
    tab.replace_current()
    assert tab.view.currentIndex().row() == row + 1 and model.value(row, city) == "İzmirli"
    bar.replace_edit.setText("Manisa")
    window.answers["question"] = QMessageBox.StandardButton.No
    assert tab.replace_all() == 0 and model.total_rows == total - 1
    window.answers["question"] = QMessageBox.StandardButton.Yes
    assert tab.replace_all() == total - 1 and model.total_rows == 0
    assert window.db.fetchone("SELECT COUNT(*) FROM musteriler WHERE sehir LIKE 'Manisa%'")[0] \
        >= total
    QTest.keyClick(bar.find_edit, Qt.Key.Key_Escape)
    assert not bar.isVisible() and window.errors == []
    window.browse_table("musteri_siparis_ozeti")  # views can be searched, not changed
    bar.find_edit.setText("a")
    assert bar.next_button.isEnabled() and not bar.replace_all_button.isEnabled()
    window.revert_changes()
