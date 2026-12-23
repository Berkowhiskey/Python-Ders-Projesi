"""Audit of FEATURES.md claims that had no direct test (Phase 1 UI details).

Each test drives the real widgets offscreen; dialogs are answered automatically.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QDialog, QFileDialog

ROOT = Path(__file__).resolve().parent.parent



def _png() -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QColor, QImage

    image = QImage(4, 4, QImage.Format.Format_RGB32)
    image.fill(QColor("#3d6fb6"))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def test_structure_double_click_and_copy_create(window, qapp):
    from app.ui.tabs.structure_tab import ROLE_NAME

    tree = window.structure_tab.tree
    tables = tree.topLevelItem(0)
    item = next(tables.child(i) for i in range(tables.childCount())
                if tables.child(i).data(0, ROLE_NAME) == "urunler")
    window.structure_tab._on_item_double_clicked(item, 0)
    assert window.browse_tab.current_table() == "urunler"
    window.structure_tab._copy_create("urunler")
    assert qapp.clipboard().text().startswith("CREATE TABLE urunler")


def test_create_table_dialog_details():
    from app.ui.dialogs.create_table import (
        COL_AI,
        COL_CHECK,
        COL_FK,
        COL_NAME,
        CreateTableDialog,
    )

    dialog = CreateTableDialog()
    ok = dialog.button_box.button(dialog.button_box.StandardButton.Ok)
    assert not ok.isEnabled()  # no name, no columns
    dialog.name_edit.setText("deneme tablosu")
    dialog.add_button.click()
    dialog.add_button.click()
    dialog.grid.item(0, COL_NAME).setText("kimlik")
    dialog.grid.item(0, COL_AI).setCheckState(Qt.CheckState.Checked)  # AI implies PK
    dialog.grid.item(1, COL_NAME).setText("kategori")
    dialog.grid.item(1, COL_FK).setText("kategoriler(id)")
    dialog.grid.item(1, COL_CHECK).setText("kategori > 0")
    assert ok.isEnabled()
    dialog.grid.selectRow(1)
    dialog.up_button.click()  # live preview follows the new order
    sql = dialog.preview.toPlainText()
    assert sql.index('"kategori"') < sql.index('"kimlik"') or \
        sql.index("kategori") < sql.index("kimlik")
    assert "PRIMARY KEY AUTOINCREMENT" in sql and "REFERENCES" in sql and "CHECK" in sql
    dialog.without_rowid.setChecked(True)
    assert "WITHOUT ROWID" in dialog.preview.toPlainText()
    assert dialog.error_label.text()  # AUTOINCREMENT is not allowed WITHOUT ROWID
    dialog.grid.item(0, COL_NAME).setText("kategori")  # duplicate name -> invalid
    assert not ok.isEnabled()


def test_create_index_dialog_partial_index():
    from app.ui.dialogs.create_index import CreateIndexDialog

    dialog = CreateIndexDialog({"urunler": ["id", "ad", "fiyat"]}, "urunler")
    dialog.columns.item(2, 0).setCheckState(Qt.CheckState.Checked)
    dialog.columns.cellWidget(2, 1).setCurrentText("DESC")
    dialog.unique_check.setChecked(True)
    dialog.where_edit.setText("fiyat > 100")
    index = dialog.index_def()
    assert index.columns == [("fiyat", "DESC")] and index.unique and index.where == "fiyat > 100"
    preview = dialog.preview.toPlainText()
    assert "UNIQUE INDEX" in preview and "WHERE fiyat > 100" in preview


def test_edit_cell_modes_and_files(window, qapp, tmp_path, monkeypatch):
    png = _png()
    dock = window.edit_cell_dock
    applied = []
    dock.value_applied.connect(applied.append)
    dock.set_value(png, editable=True)
    assert dock.stack.currentIndex() == 2 and not dock.image_label.pixmap().isNull()  # image
    dock.set_value(b"\x00\x01\xff", editable=True)
    assert dock.stack.currentIndex() == 1 and "00 01 ff" in dock.hex_edit.toPlainText().lower()
    dock.hex_edit.setPlainText("41 42 43")
    dock.apply_button.click()
    assert applied[-1] == b"ABC"
    dock.set_value("Çağla", editable=True)
    out = tmp_path / "hucre.txt"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    dock.export_button.click()
    assert out.read_text(encoding="utf-8") == "Çağla"
    image = tmp_path / "resim.png"
    image.write_bytes(png)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(image), ""))
    dock.import_button.click()
    assert applied[-1] == png
    dock.null_button.click()
    assert applied[-1] is None
    dock.set_value("salt okunur", editable=False)
    assert dock.text_edit.isReadOnly() and not dock.apply_button.isEnabled()


def test_sql_log_filter_and_clear(window, qapp):
    from app.core.database import SOURCE_APP, SOURCE_USER

    log = window.sql_log_dock
    window.sql_tab.run_sql("SELECT 'kullanıcı sorgusu'")
    window.browse_table("kategoriler")  # the app runs its own SELECTs
    assert log.entries(SOURCE_USER) and log.entries(SOURCE_APP)
    log.source_combo.setCurrentIndex(log.source_combo.findData(SOURCE_USER))
    assert "kullanıcı sorgusu" in log.text.toPlainText() and "APP " not in log.text.toPlainText()
    log.source_combo.setCurrentIndex(log.source_combo.findData(SOURCE_APP))
    assert "USER" not in log.text.toPlainText() and "APP " in log.text.toPlainText()
    log._on_clear_clicked()
    assert log.entries() == [] and log.text.toPlainText() == ""


def test_sql_files_and_tabs(window, qapp, tmp_path, monkeypatch):
    tab = window.sql_tab
    script = tmp_path / "sorgu.sql"
    script.write_text("SELECT 'İçerik';\n", encoding="utf-8")
    tab.open_file(script)
    page = tab.current_page()
    assert page.path == script and "İçerik" in page.editor.toPlainText()
    page.editor.appendPlainText("SELECT 2;")
    assert tab.tabs.tabText(tab.tabs.currentIndex()).endswith("*")
    assert tab.save_current()
    assert "SELECT 2;" in script.read_text(encoding="utf-8")
    saved_as = tmp_path / "kopya.sql"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(saved_as), ""))
    tab.new_page("SELECT 3;")
    assert tab.save_current(save_as=True) and saved_as.exists()
    count = tab.tabs.count()
    tab._on_tab_close_requested(tab.tabs.currentIndex())
    assert tab.tabs.count() == count - 1


def _drop(window, path: Path) -> None:
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    event = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, mime,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    window.dropEvent(event)


def test_drag_and_drop(window, qapp, tmp_path, monkeypatch):
    from app.ui import main_actions

    script = tmp_path / "birakilan.sql"
    script.write_text("SELECT 1;", encoding="utf-8")
    _drop(window, script)
    assert window.tabs.currentWidget() is window.sql_tab
    assert window.sql_tab.current_page().path == script
    csv_path = tmp_path / "liste.csv"
    csv_path.write_text("ad;puan\nÖmer;5\n", encoding="utf-8")
    monkeypatch.setattr(main_actions.ImportCsvDialog, "exec",
                        lambda d: QDialog.DialogCode.Accepted)
    _drop(window, csv_path)
    assert window.db.fetchone("SELECT ad, puan FROM liste") == ("Ömer", 5)
    window.db.rollback()
    other = tmp_path / "baska.db"
    import sqlite3

    sqlite3.connect(other).execute("CREATE TABLE t (a)").connection.close()
    _drop(window, other)
    assert window.db.path == other.resolve()


def test_csv_import_options(window, qapp, tmp_path):
    from app.core import import_export
    from app.ui.dialogs.import_csv import ImportCsvDialog

    path = tmp_path / "türkçe.csv"
    path.write_text("şehir;nüfus\nİzmir;4400000\nÇorum;520000\n", encoding="cp1254")
    dialog = ImportCsvDialog(str(path), ["musteriler"])
    dialog.encoding.setCurrentText("cp1254")
    dialog._update_preview()
    assert dialog.options().delimiter == ";"  # guessed
    assert dialog.preview.item(0, 0).text() == "İzmir"
    count = import_export.import_csv(window.db, path, dialog.table_name(), dialog.options(),
                                     create_table=dialog.create_new())
    assert count == 2
    # appending to an existing table
    dialog2 = ImportCsvDialog(str(path), [dialog.table_name()])
    dialog2.encoding.setCurrentText("cp1254")
    dialog2.existing_radio.setChecked(True)
    dialog2.existing_combo.setCurrentText(dialog.table_name())
    assert not dialog2.create_new() and dialog2.table_name() == dialog.table_name()


def test_dump_dialog_options(window, qapp, tmp_path):
    from app.core import import_export
    from app.ui.dialogs.export import ExportSqlDialog

    dialog = ExportSqlDialog(["kategoriler", "urunler"])
    dialog._set_all(False)
    dialog.table_list.item(0).setCheckState(Qt.CheckState.Checked)
    dialog.schema_radio.setChecked(True)
    assert dialog.selected_tables() == ["kategoriler"]
    assert dialog.include_schema() and not dialog.include_data()
    out = tmp_path / "sema.sql"
    import_export.export_sql_dump(window.db, out, tables=dialog.selected_tables(),
                                  include_data=dialog.include_data(),
                                  include_schema=dialog.include_schema())
    text = out.read_text(encoding="utf-8")
    assert "CREATE TABLE kategoriler" in text and "INSERT" not in text and "urunler" not in text


def test_command_line_opens_database(tmp_path):
    sys.path.insert(0, str(ROOT / "sample_data"))
    from create_sample_db import create_sample_db

    db_path = create_sample_db(tmp_path / "komut satırı.db")
    env = {**__import__("os").environ, "QT_QPA_PLATFORM": "offscreen",
           "PYDB_DATA_DIR": str(tmp_path / "data")}
    result = subprocess.run([sys.executable, str(ROOT / "main.py"), "--smoke-test",
                             str(db_path)], env=env, capture_output=True, timeout=120)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")[-2000:]


def test_documented_shortcuts_are_bound(window):
    expected = {
        window.new_action: "Ctrl+N", window.open_action: "Ctrl+O", window.write_action: "Ctrl+S",
        window.quit_action: "Ctrl+Q", window.preferences_action: "Ctrl+,",
        window.shortcuts_action: "F1", window.new_pane_action: "Ctrl+Shift+B",
    }
    for action, keys in expected.items():
        assert keys in [s.toString() for s in action.shortcuts()], action.text()
    assert {"Ctrl+W", "Ctrl+F4"} <= {s.toString() for s in window.close_action.shortcuts()}


def test_browse_ctrl_c_copies_tsv(window, qapp):
    from app.ui.widgets.grid_copy import copy_as_tsv

    window.browse_table("kategoriler")
    view = window.browse_tab.view
    view.selectAll()
    copy_as_tsv(view)
    lines = qapp.clipboard().text().splitlines()
    assert len(lines) == 6 and lines[0].split("\t")[0] == "1"


def test_pragma_needing_commit_asks_first(window, qapp):
    window.browse_table("kategoriler")
    window.browse_tab.model.setData(window.browse_tab.model.index(0, 1), "Bekleyen")
    assert window.db.in_transaction
    tab = window.pragmas_tab
    tab.refresh()
    combo = tab._editors["journal_mode"]
    texts = [combo.itemText(i).upper() for i in range(combo.count())]
    assert len(texts) == len(set(texts))  # no "DELETE" + "delete" duplicates
    assert tab.changed_values() == {}  # nothing changed yet
    combo.setCurrentText("WAL")
    tab._on_save_clicked()  # "write changes first?" is answered Yes by the fixture
    assert not window.db.in_transaction
    assert window.db.fetchone("PRAGMA journal_mode")[0] == "wal"
    assert window.db.fetchone("SELECT ad FROM kategoriler WHERE id = 1") == ("Bekleyen",)


def test_json_drop_imports(window, qapp, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    path = tmp_path / "kayitlar.json"
    path.write_text('[{"ad": "Şebnem", "yas": 31}]', encoding="utf-8")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("kayitlar", True))
    _drop(window, path)
    assert window.db.fetchone("SELECT ad, yas FROM kayitlar") == ("Şebnem", 31)


def test_er_positions_survive_reopen(window, qapp, tmp_path):
    window.show_er_diagram()
    window.er_tab.view.items_by_name["kategoriler"].setPos(777, 333)
    path = window.db.path
    window.close_database()  # positions are saved for the database that was shown
    qapp.processEvents()
    assert window.open_database(path)
    window.show_er_diagram()
    assert window.er_tab.view.items_by_name["kategoriler"].pos().x() == 777


def test_new_database_offers_create_table(window, qapp, tmp_path, monkeypatch):
    from app.ui import main_actions

    target = tmp_path / "yepyeni.db"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    opened = []
    monkeypatch.setattr(main_actions.CreateTableDialog, "exec",
                        lambda d: opened.append(d) or QDialog.DialogCode.Rejected)
    window.new_database()
    assert target.exists() and window.db.path == target.resolve() and opened
