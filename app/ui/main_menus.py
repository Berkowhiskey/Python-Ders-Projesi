"""Menu, action and toolbar construction for the main window (mixin)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QStyle

from app.ui import theme
from app.ui.i18n import LANGUAGES, current_language, t


class MenuMixin:
    """Builds the QActions, menus and the toolbar of :class:`MainWindow`."""

    def _action(self, text_key: str, slot, shortcut=None, icon=None, tip_key=None) -> QAction:
        action = QAction(t(text_key), self)
        if shortcut is not None:
            if isinstance(shortcut, list):
                action.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                action.setShortcut(QKeySequence(shortcut))
        if icon is not None:
            action.setIcon(self.style().standardIcon(icon))
        if tip_key:
            action.setStatusTip(t(tip_key))
        action.triggered.connect(slot)
        return action

    def _create_actions(self) -> None:
        sp = QStyle.StandardPixmap
        self.new_action = self._action("act.new", self.new_database, QKeySequence.StandardKey.New,
                                       sp.SP_FileIcon, "tip.new")
        self.open_action = self._action("act.open", self.open_database_dialog,
                                        QKeySequence.StandardKey.Open, sp.SP_DialogOpenButton,
                                        "tip.open")
        self.close_action = self._action("act.close", self.close_database,
                                         ["Ctrl+F4", "Ctrl+W"], sp.SP_DialogCloseButton)
        self.write_action = self._action("act.write", self.write_changes,
                                         QKeySequence.StandardKey.Save, sp.SP_DialogSaveButton,
                                         "tip.write")
        self.revert_action = self._action("act.revert", self.revert_changes, None,
                                          sp.SP_DialogResetButton, "tip.revert")
        self.backup_action = self._action("act.backup", self.backup, "Ctrl+B",
                                          sp.SP_DriveHDIcon, "tip.backup")
        self.quit_action = self._action("act.quit", self.close, "Ctrl+Q")
        self.import_csv_action = self._action("act.import_csv", self.import_csv)
        self.import_sql_action = self._action("act.import_sql", self.import_sql)
        self.export_csv_action = self._action("act.export_csv", self.export_csv)
        self.export_sql_action = self._action("act.export_sql", self.export_sql)
        self.import_json_action = self._action("act.import_json", lambda: self.import_json())
        self.export_format_actions = [
            self._action(f"act.export_{fmt}", lambda _c=False, f=fmt: self.export_table_format(f))
            for fmt in ("json", "markdown", "html")
        ]
        self.create_table_action = self._action("act.create_table", self.create_table,
                                                None, sp.SP_FileDialogNewFolder)
        self.modify_table_action = self._action("act.modify_table", self.modify_selected_table)
        self.delete_object_action = self._action("act.delete_object", self.delete_selected_object)
        self.create_index_action = self._action("act.create_index",
                                                lambda: self.create_index(""))
        self.create_view_action = self._action("act.create_view", lambda: self.create_view())
        self.create_trigger_action = self._action("act.create_trigger",
                                                  lambda: self.create_trigger())
        # explicit keys: Qt has no standard Preferences/Quit shortcut on Windows
        self.preferences_action = self._action("act.preferences", self.show_preferences,
                                               "Ctrl+,")
        self.vacuum_action = self._action("act.vacuum", self.compact_database)
        self.integrity_action = self._action("act.integrity", self.integrity_check)
        self.fk_check_action = self._action("act.fk_check", self.foreign_key_check)
        self.about_action = self._action("act.about", self.show_about)
        self.shortcuts_action = self._action("act.shortcuts", self.show_shortcuts,
                                             QKeySequence.StandardKey.HelpContents)
        self.tab_actions = []
        for number in range(1, 6):
            action = QAction(self)
            action.setShortcut(QKeySequence(f"Ctrl+{number}"))
            action.triggered.connect(lambda _c=False, i=number - 1: self.tabs.setCurrentIndex(i))
            self.addAction(action)
            self.tab_actions.append(action)
        self.er_action = self._action("act.er_diagram", self.show_er_diagram)
        self.stats_action = self._action("act.stats", self.show_stats)
        self.new_pane_action = self._action("act.new_pane", self.new_browse_pane, "Ctrl+Shift+B")
        self.fake_data_action = self._action("act.fake_data", lambda: self.generate_test_data())
        self.db_actions = [
            self.close_action, self.import_csv_action, self.export_csv_action,
            self.export_sql_action, self.create_table_action, self.modify_table_action,
            self.delete_object_action, self.create_index_action, self.vacuum_action,
            self.create_view_action, self.create_trigger_action, self.backup_action,
            self.integrity_action, self.fk_check_action, self.import_json_action,
            *self.export_format_actions, self.stats_action, self.fake_data_action,
            self.new_pane_action,
        ]

    def _create_menus(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu(t("menu.file"))
        for action in (self.new_action, self.open_action):
            file_menu.addAction(action)
        self.recent_menu = file_menu.addMenu(t("menu.recent"))
        file_menu.addAction(self.close_action)
        file_menu.addSeparator()
        file_menu.addAction(self.write_action)
        file_menu.addAction(self.revert_action)
        file_menu.addAction(self.backup_action)
        file_menu.addSeparator()
        import_menu = file_menu.addMenu(t("menu.import"))
        import_menu.addAction(self.import_csv_action)
        import_menu.addAction(self.import_sql_action)
        import_menu.addAction(self.import_json_action)
        export_menu = file_menu.addMenu(t("menu.export"))
        export_menu.addAction(self.export_csv_action)
        export_menu.addAction(self.export_sql_action)
        export_menu.addSeparator()
        for action in self.export_format_actions:
            export_menu.addAction(action)
        file_menu.addSeparator()
        file_menu.addAction(self.quit_action)

        edit_menu = bar.addMenu(t("menu.edit"))
        for action in (self.create_table_action, self.modify_table_action,
                       self.delete_object_action):
            edit_menu.addAction(action)
        edit_menu.addSeparator()
        for action in (self.create_index_action, self.create_view_action,
                       self.create_trigger_action):
            edit_menu.addAction(action)
        edit_menu.addSeparator()
        edit_menu.addAction(self.preferences_action)

        view_menu = bar.addMenu(t("menu.view"))
        for dock in (self.edit_cell_dock, self.schema_dock, self.sql_log_dock,
                     self.history_dock, self.plot_dock):
            view_menu.addAction(dock.toggleViewAction())
        view_menu.addSeparator()
        view_menu.addAction(self.new_pane_action)
        view_menu.addSeparator()
        theme_menu = view_menu.addMenu(t("menu.theme"))
        self.theme_group = QActionGroup(self)
        self.theme_actions: dict[str, QAction] = {}
        for name in theme.THEMES:
            action = theme_menu.addAction(t(f"theme.{name}"))
            action.setCheckable(True)
            action.setChecked(name == theme.current_theme())
            action.triggered.connect(lambda _checked=False, n=name: self.set_theme(n))
            self.theme_group.addAction(action)
            self.theme_actions[name] = action
        language_menu = view_menu.addMenu(t("menu.language"))
        self.language_group = QActionGroup(self)
        self.language_actions: dict[str, QAction] = {}
        for code in LANGUAGES:
            action = language_menu.addAction(t(f"language.{code}"))
            action.setCheckable(True)
            action.setChecked(code == current_language())
            action.triggered.connect(lambda _checked=False, c=code: self.set_language(c))
            self.language_group.addAction(action)
            self.language_actions[code] = action

        tools_menu = bar.addMenu(t("menu.tools"))
        for action in (self.vacuum_action, self.integrity_action, self.fk_check_action):
            tools_menu.addAction(action)
        tools_menu.addSeparator()
        tools_menu.addAction(self.stats_action)
        tools_menu.addAction(self.fake_data_action)
        tools_menu.addAction(self.er_action)

        help_menu = bar.addMenu(t("menu.help"))
        help_menu.addAction(self.shortcuts_action)
        help_menu.addSeparator()
        help_menu.addAction(self.about_action)
        self._rebuild_recent_menu()

    def _create_toolbar(self) -> None:
        toolbar = self.addToolBar(t("toolbar.main"))
        toolbar.setObjectName("MainToolbar")
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for action in (self.new_action, self.open_action, self.write_action, self.revert_action,
                       self.backup_action):
            toolbar.addAction(action)
        toolbar.addSeparator()
        toolbar.addAction(self.create_table_action)
        toolbar.addAction(self.er_action)
