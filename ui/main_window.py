"""Main application window."""
import os
import sys
import urllib.parse
from pathlib import Path

from PyQt6.QtCore import Qt, QObject, QThread, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut, QAction, QPalette, QColor
from PyQt6.QtWidgets import (
    QMainWindow, QSplitter, QMenu, QDialog,
    QInputDialog, QMessageBox, QApplication, QToolBar
)

from ui.sidebar          import Sidebar
from ui.toolbar          import Toolbar
from ui.tab_manager      import TabManager
from ui.statusbar        import StatusBar
from ui.themes           import THEMES, build_qss
from ui.conflict_dialog  import ConflictDialog
from ui.network_dialog   import NetworkConnectDialog
from core import fs
from core.fs import CONFLICT_EXISTS


class _MountWorker(QObject):
    """Worker that runs mount_smb() in a background thread."""
    mounted = pyqtSignal(str)   # emits mount path on success
    error   = pyqtSignal(str)   # emits error message on failure

    def __init__(self, host: str, share: str, username: str, password: str):
        super().__init__()
        self._args = host, share, username, password

    def run(self) -> None:
        try:
            path = fs.mount_smb(*self._args)
            self.mounted.emit(path)
        except Exception as exc:
            self.error.emit(str(exc))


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
        self._tabs      = TabManager()
        self._statusbar = StatusBar()

        tb = QToolBar()
        tb.setMovable(False)
        tb.setObjectName("mainToolbar")
        tb.addWidget(self._toolbar)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, tb)
        self.setStatusBar(self._statusbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._sidebar)
        splitter.addWidget(self._tabs)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([200, 900])
        splitter.setHandleWidth(4)
        self.setCentralWidget(splitter)

        # ── menu bar ─────────────────────────────────────────────────────────
        self._build_menu()

        # ── toolbar → tabs ────────────────────────────────────────────────────
        self._toolbar.go_back.connect(self._tabs.go_back)
        self._toolbar.go_forward.connect(self._tabs.go_forward)
        self._toolbar.go_up.connect(self._tabs.go_up)
        self._toolbar.navigate.connect(self._handle_navigate)
        self._toolbar.view_icons.connect(self._tabs.set_icon_view)
        self._toolbar.view_details.connect(self._tabs.set_detail_view)
        self._toolbar.toggle_hidden.connect(self._tabs.toggle_hidden)

        self._sidebar.navigate.connect(self._tabs.navigate)

        # ── tabs → window ─────────────────────────────────────────────────────
        self._tabs.navigated.connect(self._on_navigated)
        self._tabs.selection_changed.connect(self._on_selection_changed)
        self._tabs.request_copy.connect(self._copy)
        self._tabs.request_cut.connect(self._cut)
        self._tabs.request_paste.connect(self._paste)
        self._tabs.request_delete.connect(self._delete)
        self._tabs.request_rename.connect(self._rename)
        self._tabs.request_new_folder.connect(self._new_folder)
        self._tabs.request_new_file.connect(self._new_file)
        self._tabs.request_open_terminal.connect(self._open_terminal)
        self._tabs.request_open_in_new_tab.connect(self._tabs.new_tab)

        # ── keyboard shortcuts ────────────────────────────────────────────────
        QShortcut(QKeySequence("Alt+Left"),       self, self._tabs.go_back)
        QShortcut(QKeySequence("Alt+Right"),      self, self._tabs.go_forward)
        QShortcut(QKeySequence("Alt+Up"),         self, self._tabs.go_up)
        QShortcut(QKeySequence("Ctrl+C"),         self, self._copy)
        QShortcut(QKeySequence("Ctrl+X"),         self, self._cut)
        QShortcut(QKeySequence("Ctrl+V"),         self, self._paste)
        QShortcut(QKeySequence("Delete"),         self, self._delete)
        QShortcut(QKeySequence("F2"),             self, self._rename)
        QShortcut(QKeySequence("Ctrl+Shift+N"),   self, self._new_folder)
        QShortcut(QKeySequence("Ctrl+H"),         self, self._toolbar._btn_hidden.toggle)
        QShortcut(QKeySequence("F5"),             self, self._tabs.refresh)
        QShortcut(QKeySequence("Ctrl+T"),         self, self._new_tab)
        QShortcut(QKeySequence("Ctrl+W"),         self, self._tabs.close_current_tab)
        QShortcut(QKeySequence("Ctrl+Tab"),       self, self._tabs.next_tab)
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, self._tabs.prev_tab)

        self._on_navigated(self._tabs.current_path())

    # ── menu bar ──────────────────────────────────────────────────────────────

    def _build_menu(self):
        mb = self.menuBar()

        # File
        fm = mb.addMenu("File")
        self._add_action(fm, "New Tab",           "Ctrl+T",         self._new_tab)
        self._add_action(fm, "Close Tab",         "Ctrl+W",         self._tabs.close_current_tab)
        fm.addSeparator()
        self._add_action(fm, "New Folder",        "Ctrl+Shift+N",   self._new_folder)
        self._add_action(fm, "New File",          "Ctrl+N",         self._new_file)
        fm.addSeparator()
        self._add_action(fm, "Open",              "Ctrl+O",         self._open_selected)
        self._add_action(fm, "Open in Terminal",  "Ctrl+Alt+T",     self._open_terminal)
        self._add_action(fm, "Reveal in Finder",  "",               self._reveal)
        fm.addSeparator()
        self._add_action(fm, "Quit",              "Ctrl+Q",         QApplication.quit)

        # Edit
        em = mb.addMenu("Edit")
        self._add_action(em, "Copy",              "Ctrl+C",         self._copy)
        self._add_action(em, "Cut",               "Ctrl+X",         self._cut)
        self._add_action(em, "Paste",             "Ctrl+V",         self._paste)
        em.addSeparator()
        self._add_action(em, "Rename",            "F2",             self._rename)
        self._add_action(em, "Move to Trash",     "Delete",         self._delete)
        em.addSeparator()
        self._add_action(em, "Compress…",         "",               self._compress_selected)
        em.addSeparator()
        self._add_action(em, "Get Info",          "Ctrl+I",         self._get_info)

        # View
        vm = mb.addMenu("View")
        self._add_action(vm, "Icons",             "Ctrl+1",         self._tabs.set_icon_view)
        self._add_action(vm, "Details",           "Ctrl+2",         self._tabs.set_detail_view)
        vm.addSeparator()
        self._add_action(vm, "Show Hidden Files", "Ctrl+H",         self._toolbar._btn_hidden.toggle)
        self._add_action(vm, "Refresh",           "F5",             self._tabs.refresh)
        vm.addSeparator()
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
        self._add_action(gm, "Back",              "Alt+Left",       self._tabs.go_back)
        self._add_action(gm, "Forward",           "Alt+Right",      self._tabs.go_forward)
        self._add_action(gm, "Up",                "Alt+Up",         self._tabs.go_up)
        gm.addSeparator()
        self._add_action(gm, "Next Tab",          "Ctrl+Tab",       self._tabs.next_tab)
        self._add_action(gm, "Previous Tab",      "Ctrl+Shift+Tab", self._tabs.prev_tab)
        gm.addSeparator()
        self._add_action(gm, "Home",      "Ctrl+Home", lambda: self._tabs.navigate(str(Path.home())))
        self._add_action(gm, "Desktop",   "",          lambda: self._tabs.navigate(str(Path.home() / "Desktop")))
        self._add_action(gm, "Downloads", "",          lambda: self._tabs.navigate(str(Path.home() / "Downloads")))
        self._add_action(gm, "Documents", "",          lambda: self._tabs.navigate(str(Path.home() / "Documents")))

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
        t = THEMES[key]
        app = QApplication.instance()
        app.setStyleSheet(build_qss(t))
        palette = app.palette()
        palette.setColor(QPalette.ColorRole.Highlight, QColor(t["list_selected"]))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        app.setPalette(palette)
        for act in self._theme_menu.actions():
            act.setChecked(act.text() == t["name"])

    # ── nav / status ──────────────────────────────────────────────────────────

    def _on_navigated(self, path: str):
        self._toolbar.update_path(path)
        self._toolbar.set_back_enabled(self._tabs.can_go_back())
        self._toolbar.set_forward_enabled(self._tabs.can_go_forward())
        try:
            count = len(os.listdir(path))
        except PermissionError:
            count = 0
        self._statusbar.set_info(count, 0)

    # ── network (SMB) ─────────────────────────────────────────────────────────

    def _handle_navigate(self, path: str) -> None:
        """Route address-bar input: SMB URLs open the connect dialog."""
        if path.lower().startswith("smb://"):
            self._connect_smb(path)
        else:
            self._tabs.navigate(path)

    def _connect_smb(self, url: str) -> None:
        """Parse an smb:// URL, show the credentials dialog, then mount."""
        parsed = urllib.parse.urlparse(url)
        host  = parsed.hostname or ""
        # path is "/share" or "" — grab only the first component
        share = parsed.path.lstrip("/").split("/")[0]

        dlg = NetworkConnectDialog(host=host, share=share, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            # Restore the real current path in the address bar on cancel
            self._toolbar.update_path(self._tabs.current_path())
            return

        self._mount_worker = _MountWorker(
            dlg.result_host, dlg.result_share,
            dlg.result_username, dlg.result_password,
        )
        self._mount_thread = QThread(self)
        self._mount_worker.moveToThread(self._mount_thread)

        self._mount_thread.started.connect(self._mount_worker.run)
        self._mount_worker.mounted.connect(self._on_mount_success)
        self._mount_worker.error.connect(self._on_mount_error)
        self._mount_worker.mounted.connect(self._mount_thread.quit)
        self._mount_worker.error.connect(self._mount_thread.quit)

        self._statusbar.show_message("Mounting SMB share…")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        self._mount_thread.start()

    def _on_mount_success(self, mount_path: str) -> None:
        QApplication.restoreOverrideCursor()
        self._sidebar.refresh_volumes()
        self._tabs.navigate(mount_path)
        self._statusbar.show_message(f"Mounted: {mount_path}")

    def _on_mount_error(self, msg: str) -> None:
        QApplication.restoreOverrideCursor()
        self._toolbar.update_path(self._tabs.current_path())
        self._statusbar.show_message("Mount failed")
        QMessageBox.critical(self, "SMB Connection Failed", msg)

    # ── selection ─────────────────────────────────────────────────────────────

    def _on_selection_changed(self, paths: list[str]):
        try:
            total = len(os.listdir(self._tabs.current_path()))
        except PermissionError:
            total = 0
        self._statusbar.set_info(total, len(paths))

    # ── tabs ──────────────────────────────────────────────────────────────────

    def _new_tab(self):
        self._tabs.new_tab(self._tabs.current_path())

    # ── paste with conflict resolution ───────────────────────────────────────

    def _resolve_conflicts(self, sources: list[str], dst_dir: str,
                           mode: str) -> None:
        """
        Copy or move each source into dst_dir, showing the conflict dialog
        whenever a destination already exists. Supports "Apply to all".
        """
        remembered: str | None = None   # set when user checks "apply to all"

        for src in sources:
            dst_path = Path(dst_dir) / Path(src).name

            # Determine conflict resolution for this file
            resolution = remembered
            if resolution is None and dst_path.exists():
                dlg = ConflictDialog(src, str(dst_path), self)
                dlg.exec()
                resolution = dlg.choice
                if dlg.apply_to_all:
                    remembered = resolution

            # Execute with chosen resolution (or "replace" if no conflict)
            on_conflict = resolution if resolution else "replace"
            try:
                if mode == "copy":
                    fs.copy(src, dst_dir, on_conflict=on_conflict)
                else:
                    fs.move(src, dst_dir, on_conflict=on_conflict)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))

        self._tabs.refresh()

    # ── file operations ───────────────────────────────────────────────────────

    def _copy(self):
        sel = self._tabs.selected_paths()
        if sel:
            self._clipboard = sel
            self._clipboard_mode = "copy"
            self._statusbar.show_message(f"{len(sel)} item(s) copied")

    def _cut(self):
        sel = self._tabs.selected_paths()
        if sel:
            self._clipboard = sel
            self._clipboard_mode = "cut"
            self._statusbar.show_message(f"{len(sel)} item(s) cut")

    def _paste(self):
        if not self._clipboard:
            return
        dst = self._tabs.current_path()
        self._resolve_conflicts(self._clipboard, dst, self._clipboard_mode)
        if self._clipboard_mode == "cut":
            self._clipboard = []

    def _delete(self):
        sel = self._tabs.selected_paths()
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
            self._tabs.refresh()

    def _rename(self):
        sel = self._tabs.selected_paths()
        if len(sel) != 1:
            return
        old_name = Path(sel[0]).name
        new_name, ok = QInputDialog.getText(self, "Rename", "New name:", text=old_name)
        if ok and new_name and new_name != old_name:
            try:
                fs.rename(sel[0], new_name)
            except Exception as e:
                QMessageBox.warning(self, "Rename error", str(e))
            self._tabs.refresh()

    def _new_folder(self):
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if ok and name:
            try:
                fs.make_dir(self._tabs.current_path(), name)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))
            self._tabs.refresh()

    def _new_file(self):
        name, ok = QInputDialog.getText(self, "New File", "File name:", text="untitled.txt")
        if ok and name:
            try:
                fs.make_file(self._tabs.current_path(), name)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))
            self._tabs.refresh()

    def _open_selected(self):
        for p in self._tabs.selected_paths():
            fs.open_file(p)

    def _reveal(self):
        sel = self._tabs.selected_paths()
        if sel:
            fs.reveal_in_finder(sel[0])

    def _open_terminal(self):
        fs.open_in_terminal(self._tabs.current_path())

    def _compress_selected(self):
        sel = self._tabs.selected_paths()
        if not sel:
            return
        try:
            zip_path = fs.compress(sel, self._tabs.current_path())
            self._tabs.refresh()
            self._statusbar.show_message(f"Created: {Path(zip_path).name}")
        except Exception as e:
            QMessageBox.warning(self, "Compress error", str(e))

    def _get_info(self):
        sel = self._tabs.selected_paths()
        if sel:
            self._tabs._show_info(sel[0])
