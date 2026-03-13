"""Main application window."""
import os
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut, QAction
from PyQt6.QtWidgets import (
    QMainWindow, QSplitter, QMenuBar, QMenu,
    QInputDialog, QMessageBox, QApplication, QToolBar
)

from ui.sidebar   import Sidebar
from ui.toolbar   import Toolbar
from ui.browser   import FileBrowser
from ui.statusbar import StatusBar
from ui.themes    import THEMES, build_qss
from core import fs


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("macfm")
        self.resize(1100, 680)

        self._clipboard: list[str] = []
        self._clipboard_mode: str = "copy"
        self._current_theme_key: str = "dark"

        # ── widgets ──────────────────────────────────────────────────────────
        self._toolbar   = Toolbar()
        self._sidebar   = Sidebar()
        self._browser   = FileBrowser()
        self._statusbar = StatusBar()

        tb = QToolBar()
        tb.setMovable(False)
        tb.setObjectName("mainToolbar")
        tb.addWidget(self._toolbar)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, tb)
        self.setStatusBar(self._statusbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._sidebar)
        splitter.addWidget(self._browser)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([190, 910])
        splitter.setHandleWidth(1)
        self.setCentralWidget(splitter)

        # ── menu bar ─────────────────────────────────────────────────────────
        self._build_menu()

        # ── toolbar connections ───────────────────────────────────────────────
        self._toolbar.go_back.connect(self._browser.go_back)
        self._toolbar.go_forward.connect(self._browser.go_forward)
        self._toolbar.go_up.connect(self._browser.go_up)
        self._toolbar.navigate.connect(self._browser.navigate)
        self._toolbar.view_icons.connect(self._browser.set_icon_view)
        self._toolbar.view_details.connect(self._browser.set_detail_view)
        self._toolbar.toggle_hidden.connect(self._browser.toggle_hidden)

        self._sidebar.navigate.connect(self._browser.navigate)

        # ── browser connections ───────────────────────────────────────────────
        self._browser.navigated.connect(self._on_navigated)
        self._browser.selection_changed.connect(self._on_selection_changed)

        # context-menu → main window actions
        self._browser.request_copy.connect(self._copy)
        self._browser.request_cut.connect(self._cut)
        self._browser.request_paste.connect(self._paste)
        self._browser.request_delete.connect(self._delete)
        self._browser.request_rename.connect(self._rename)
        self._browser.request_new_folder.connect(self._new_folder)
        self._browser.request_new_file.connect(self._new_file)
        self._browser.request_open_terminal.connect(self._open_terminal)

        # ── keyboard shortcuts ────────────────────────────────────────────────
        QShortcut(QKeySequence("Alt+Left"),     self, self._browser.go_back)
        QShortcut(QKeySequence("Alt+Right"),    self, self._browser.go_forward)
        QShortcut(QKeySequence("Alt+Up"),       self, self._browser.go_up)
        QShortcut(QKeySequence("Ctrl+C"),       self, self._copy)
        QShortcut(QKeySequence("Ctrl+X"),       self, self._cut)
        QShortcut(QKeySequence("Ctrl+V"),       self, self._paste)
        QShortcut(QKeySequence("Delete"),       self, self._delete)
        QShortcut(QKeySequence("F2"),           self, self._rename)
        QShortcut(QKeySequence("Ctrl+Shift+N"), self, self._new_folder)
        QShortcut(QKeySequence("Ctrl+H"),       self, self._toolbar._btn_hidden.toggle)
        QShortcut(QKeySequence("F5"),           self, self._browser.refresh)

        self._on_navigated(self._browser.current_path())

    # ── menu bar ──────────────────────────────────────────────────────────────

    def _build_menu(self):
        mb = self.menuBar()

        # File
        fm = mb.addMenu("File")
        self._add_action(fm, "New Folder",        "Ctrl+Shift+N", self._new_folder)
        self._add_action(fm, "New File",          "Ctrl+N",       self._new_file)
        fm.addSeparator()
        self._add_action(fm, "Open",              "Ctrl+O",       self._open_selected)
        self._add_action(fm, "Open in Terminal",  "Ctrl+T",       self._open_terminal)
        self._add_action(fm, "Reveal in Finder",  "",             self._reveal)
        fm.addSeparator()
        self._add_action(fm, "Quit",              "Ctrl+Q",       QApplication.quit)

        # Edit
        em = mb.addMenu("Edit")
        self._add_action(em, "Copy",              "Ctrl+C",       self._copy)
        self._add_action(em, "Cut",               "Ctrl+X",       self._cut)
        self._add_action(em, "Paste",             "Ctrl+V",       self._paste)
        em.addSeparator()
        self._add_action(em, "Rename",            "F2",           self._rename)
        self._add_action(em, "Move to Trash",     "Delete",       self._delete)
        em.addSeparator()
        self._add_action(em, "Compress…",         "",             self._compress_selected)
        em.addSeparator()
        self._add_action(em, "Get Info",          "Ctrl+I",       self._get_info)

        # View
        vm = mb.addMenu("View")
        self._add_action(vm, "Icons",             "Ctrl+1",       self._browser.set_icon_view)
        self._add_action(vm, "Details",           "Ctrl+2",       self._browser.set_detail_view)
        vm.addSeparator()
        self._add_action(vm, "Show Hidden Files", "Ctrl+H",       self._toolbar._btn_hidden.toggle)
        self._add_action(vm, "Refresh",           "F5",           self._browser.refresh)
        vm.addSeparator()

        # Theme submenu
        theme_menu = vm.addMenu("Theme")
        for key, t in THEMES.items():
            act = QAction(t["name"], self)
            act.setCheckable(True)
            act.setChecked(key == self._current_theme_key)
            act.triggered.connect(lambda checked, k=key: self._apply_theme(k))
            theme_menu.addAction(act)
        self._theme_menu = theme_menu

        # Go
        gm = mb.addMenu("Go")
        self._add_action(gm, "Back",              "Alt+Left",     self._browser.go_back)
        self._add_action(gm, "Forward",           "Alt+Right",    self._browser.go_forward)
        self._add_action(gm, "Up",                "Alt+Up",       self._browser.go_up)
        gm.addSeparator()
        self._add_action(gm, "Home",              "Ctrl+Home",    lambda: self._browser.navigate(str(Path.home())))
        self._add_action(gm, "Desktop",           "",             lambda: self._browser.navigate(str(Path.home() / "Desktop")))
        self._add_action(gm, "Downloads",         "",             lambda: self._browser.navigate(str(Path.home() / "Downloads")))
        self._add_action(gm, "Documents",         "",             lambda: self._browser.navigate(str(Path.home() / "Documents")))

    def _add_action(self, menu: QMenu, label: str, shortcut: str, slot) -> QAction:
        action = QAction(label, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(slot)
        menu.addAction(action)
        return action

    # ── theme ─────────────────────────────────────────────────────────────────

    def _apply_theme(self, key: str):
        self._current_theme_key = key
        QApplication.instance().setStyleSheet(build_qss(THEMES[key]))
        # update checkmarks
        for act in self._theme_menu.actions():
            act.setChecked(act.text() == THEMES[key]["name"])

    # ── nav / status ──────────────────────────────────────────────────────────

    def _on_navigated(self, path: str):
        self._toolbar.update_path(path)
        self._toolbar.set_back_enabled(self._browser.can_go_back())
        self._toolbar.set_forward_enabled(self._browser.can_go_forward())
        try:
            count = len(os.listdir(path))
        except PermissionError:
            count = 0
        self._statusbar.set_info(count, 0)

    def _on_selection_changed(self, paths: list[str]):
        try:
            total = len(os.listdir(self._browser.current_path()))
        except PermissionError:
            total = 0
        self._statusbar.set_info(total, len(paths))

    # ── file operations ───────────────────────────────────────────────────────

    def _copy(self):
        sel = self._browser.selected_paths()
        if sel:
            self._clipboard = sel
            self._clipboard_mode = "copy"
            self._statusbar.show_message(f"{len(sel)} item(s) copied")

    def _cut(self):
        sel = self._browser.selected_paths()
        if sel:
            self._clipboard = sel
            self._clipboard_mode = "cut"
            self._statusbar.show_message(f"{len(sel)} item(s) cut")

    def _paste(self):
        if not self._clipboard:
            return
        dst = self._browser.current_path()
        errors = []
        for src in self._clipboard:
            try:
                if self._clipboard_mode == "copy":
                    fs.copy(src, dst)
                else:
                    fs.move(src, dst)
            except Exception as e:
                errors.append(str(e))
        if errors:
            QMessageBox.warning(self, "Paste error", "\n".join(errors))
        if self._clipboard_mode == "cut":
            self._clipboard = []
        self._browser.refresh()

    def _delete(self):
        sel = self._browser.selected_paths()
        if not sel:
            return
        names = "\n".join(Path(p).name for p in sel[:5])
        if len(sel) > 5:
            names += f"\n… and {len(sel) - 5} more"
        reply = QMessageBox.question(
            self, "Move to Trash",
            f"Move to Trash?\n\n{names}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                fs.move_to_trash(sel)
            except Exception as e:
                QMessageBox.warning(self, "Delete error", str(e))
            self._browser.refresh()

    def _rename(self):
        sel = self._browser.selected_paths()
        if len(sel) != 1:
            return
        old_name = Path(sel[0]).name
        new_name, ok = QInputDialog.getText(self, "Rename", "New name:", text=old_name)
        if ok and new_name and new_name != old_name:
            try:
                fs.rename(sel[0], new_name)
            except Exception as e:
                QMessageBox.warning(self, "Rename error", str(e))
            self._browser.refresh()

    def _new_folder(self):
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if ok and name:
            try:
                fs.make_dir(self._browser.current_path(), name)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))
            self._browser.refresh()

    def _new_file(self):
        name, ok = QInputDialog.getText(self, "New File", "File name:", text="untitled.txt")
        if ok and name:
            try:
                fs.make_file(self._browser.current_path(), name)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))
            self._browser.refresh()

    def _open_selected(self):
        for p in self._browser.selected_paths():
            fs.open_file(p)

    def _reveal(self):
        sel = self._browser.selected_paths()
        if sel:
            fs.reveal_in_finder(sel[0])

    def _open_terminal(self):
        fs.open_in_terminal(self._browser.current_path())

    def _compress_selected(self):
        sel = self._browser.selected_paths()
        if not sel:
            return
        try:
            zip_path = fs.compress(sel, self._browser.current_path())
            self._browser.refresh()
            self._statusbar.show_message(f"Created: {Path(zip_path).name}")
        except Exception as e:
            QMessageBox.warning(self, "Compress error", str(e))

    def _get_info(self):
        sel = self._browser.selected_paths()
        if sel:
            self._browser._show_info(sel[0])
