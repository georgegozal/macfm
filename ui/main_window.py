"""Main application window."""
import os
import sys
import urllib.parse
from pathlib import Path

from PyQt6.QtCore import Qt, QObject, QThread, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut, QAction, QPalette, QColor
from PyQt6.QtWidgets import (
    QMainWindow, QSplitter, QMenu, QDialog,
    QInputDialog, QMessageBox, QApplication, QToolBar,
)

from ui.sidebar          import Sidebar
from ui.toolbar          import Toolbar
from ui.tab_manager      import TabManager
from ui.statusbar        import StatusBar
from ui.themes           import THEMES, build_qss
from ui.conflict_dialog  import ConflictDialog
from ui.network_dialog   import NetworkConnectDialog
from ui.rename_dialog    import RenameDialog
from ui.terminal_pane    import TerminalPane
from core import fs
from core.transfer import Choice, Clipboard, Conflict
from core.trash import system_trash


class _MountWorker(QObject):
    mounted = pyqtSignal(str)
    error   = pyqtSignal(str)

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
    def __init__(self, start_path: str | None = None):
        super().__init__()
        self.setWindowTitle("macfm")
        self.resize(1200, 720)
        self._start_path = start_path

        self._clipboard = Clipboard()
        self._current_theme_key: str = "dark"

        # ── widgets ──────────────────────────────────────────────────────────
        self._toolbar   = Toolbar()
        self._sidebar   = Sidebar()
        self._statusbar = StatusBar()

        # Primary pane
        self._tabs  = TabManager()
        # Secondary pane (dual mode)
        self._tabs2 = TabManager()
        self._tabs2.hide()
        self._active_pane: TabManager = self._tabs

        # Browser splitter (horizontal, holds both panes)
        self._browser_split = QSplitter(Qt.Orientation.Horizontal)
        self._browser_split.addWidget(self._tabs)
        self._browser_split.addWidget(self._tabs2)

        # Terminal pane
        self._terminal = TerminalPane(cwd=str(Path.home()))
        self._terminal.hide()
        self._terminal.close_requested.connect(self._hide_terminal)
        self._terminal.cwd_changed.connect(self._on_terminal_cwd)

        # Content splitter (vertical: browsers on top, terminal on bottom)
        self._content_split = QSplitter(Qt.Orientation.Vertical)
        self._content_split.addWidget(self._browser_split)
        self._content_split.addWidget(self._terminal)
        self._content_split.setStretchFactor(0, 3)
        self._content_split.setStretchFactor(1, 1)

        # Main horizontal splitter: sidebar | content
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._sidebar)
        splitter.addWidget(self._content_split)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([200, 1000])
        splitter.setHandleWidth(4)
        self.setCentralWidget(splitter)

        tb = QToolBar()
        tb.setMovable(False)
        tb.setObjectName("mainToolbar")
        tb.addWidget(self._toolbar)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, tb)
        self.setStatusBar(self._statusbar)

        self._build_menu()
        self._connect_pane(self._tabs)
        self._connect_pane(self._tabs2)

        # ── toolbar → tabs ────────────────────────────────────────────────────
        self._toolbar.go_back.connect(lambda: self._active_pane.go_back())
        self._toolbar.go_forward.connect(lambda: self._active_pane.go_forward())
        self._toolbar.go_up.connect(lambda: self._active_pane.go_up())
        self._toolbar.navigate.connect(self._handle_navigate)
        self._toolbar.view_icons.connect(lambda: self._active_pane.set_icon_view())
        self._toolbar.view_details.connect(lambda: self._active_pane.set_detail_view())
        self._toolbar.toggle_hidden.connect(self._on_toggle_hidden)

        self._sidebar.navigate.connect(lambda p: self._active_pane.navigate(p))

        # ── keyboard shortcuts ────────────────────────────────────────────────
        QShortcut(QKeySequence("Alt+Left"),       self, lambda: self._active_pane.go_back())
        QShortcut(QKeySequence("Alt+Right"),      self, lambda: self._active_pane.go_forward())
        QShortcut(QKeySequence("Alt+Up"),         self, lambda: self._active_pane.go_up())
        QShortcut(QKeySequence("Ctrl+C"),         self, self._copy)
        QShortcut(QKeySequence("Ctrl+X"),         self, self._cut)
        QShortcut(QKeySequence("Ctrl+V"),         self, self._paste)
        QShortcut(QKeySequence("Delete"),         self, self._delete)
        QShortcut(QKeySequence("F2"),             self, self._rename)
        QShortcut(QKeySequence("Ctrl+Shift+N"),   self, self._new_folder)
        QShortcut(QKeySequence("Ctrl+H"),         self, self._toolbar._btn_hidden.toggle)
        QShortcut(QKeySequence("F5"),             self, lambda: self._active_pane.refresh())
        QShortcut(QKeySequence("Ctrl+T"),         self, self._new_tab)
        QShortcut(QKeySequence("Ctrl+W"),         self, lambda: self._active_pane.close_current_tab())
        QShortcut(QKeySequence("Ctrl+Tab"),       self, lambda: self._active_pane.next_tab())
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, lambda: self._active_pane.prev_tab())
        QShortcut(QKeySequence("Ctrl+F"),         self, self._show_filter)
        QShortcut(QKeySequence("F3"),             self, self._toggle_dual_pane)
        QShortcut(QKeySequence("F4"),             self, self._toggle_terminal)

        self._on_navigated(self._tabs.current_path())

        # If launched with a folder argument (CLI or Finder "Open With"), navigate to it
        if self._start_path:
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, lambda: self.navigate_to(self._start_path))

    # ── public API ────────────────────────────────────────────────────────────

    def navigate_to(self, path: str):
        """Navigate the active pane to *path* (called from CLI arg or Finder open-file event)."""
        self._active_pane.navigate(path)
        self.raise_()
        self.activateWindow()

    # ── pane wiring ───────────────────────────────────────────────────────────

    def _connect_pane(self, pane: TabManager):
        pane.navigated.connect(lambda p, t=pane: self._on_pane_navigated(p, t))
        pane.selection_changed.connect(self._on_selection_changed)
        pane.request_copy.connect(self._copy)
        pane.request_cut.connect(self._cut)
        pane.request_paste.connect(self._paste)
        pane.request_delete.connect(self._delete)
        pane.request_rename.connect(self._rename)
        pane.request_new_folder.connect(self._new_folder)
        pane.request_new_file.connect(self._new_file)
        pane.request_open_terminal.connect(self._open_terminal)
        pane.request_open_in_new_tab.connect(pane.new_tab)
        # New signals from FileBrowser (forwarded through TabManager)
        pane.status_message.connect(self._statusbar.show_message)
        pane.request_bulk_rename.connect(self._bulk_rename)

    def _on_pane_navigated(self, path: str, pane: TabManager):
        if pane is self._active_pane:
            self._on_navigated(path)
        self._sidebar.push_recent(path)
        if self._terminal.isVisible():
            self._terminal.change_dir(path)

    def _set_active(self, pane: TabManager):
        self._active_pane = pane
        self._on_navigated(pane.current_path())

    # ── menu bar ──────────────────────────────────────────────────────────────

    def _build_menu(self):
        mb = self.menuBar()

        # File
        fm = mb.addMenu("File")
        self._add_action(fm, "New Tab",           "Ctrl+T",         self._new_tab)
        self._add_action(fm, "Close Tab",         "Ctrl+W",         lambda: self._active_pane.close_current_tab())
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
        self._add_action(em, "Copy",            "Ctrl+C",  self._copy)
        self._add_action(em, "Cut",             "Ctrl+X",  self._cut)
        self._add_action(em, "Paste",           "Ctrl+V",  self._paste)
        em.addSeparator()
        self._add_action(em, "Rename",          "F2",      self._rename)
        self._add_action(em, "Bulk Rename…",    "",        lambda: self._bulk_rename(self._active_pane.selected_paths()))
        self._add_action(em, "Move to Trash",   "Delete",  self._delete)
        em.addSeparator()
        self._add_action(em, "Compress…",       "",        self._compress_selected)
        em.addSeparator()
        self._add_action(em, "Get Info",        "Ctrl+I",  self._get_info)

        # View
        vm = mb.addMenu("View")
        self._add_action(vm, "Icons",             "Ctrl+1",  lambda: self._active_pane.set_icon_view())
        self._add_action(vm, "Details",           "Ctrl+2",  lambda: self._active_pane.set_detail_view())
        vm.addSeparator()
        self._add_action(vm, "Filter…",           "Ctrl+F",  self._show_filter)
        vm.addSeparator()
        self._add_action(vm, "Dual Pane",         "F3",      self._toggle_dual_pane)
        self._add_action(vm, "Terminal",          "F4",      self._toggle_terminal)
        vm.addSeparator()
        self._add_action(vm, "Show Hidden Files", "Ctrl+H",  self._toolbar._btn_hidden.toggle)
        self._add_action(vm, "Refresh",           "F5",      lambda: self._active_pane.refresh())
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
        self._add_action(gm, "Back",              "Alt+Left",       lambda: self._active_pane.go_back())
        self._add_action(gm, "Forward",           "Alt+Right",      lambda: self._active_pane.go_forward())
        self._add_action(gm, "Up",                "Alt+Up",         lambda: self._active_pane.go_up())
        gm.addSeparator()
        self._add_action(gm, "Next Tab",          "Ctrl+Tab",       lambda: self._active_pane.next_tab())
        self._add_action(gm, "Previous Tab",      "Ctrl+Shift+Tab", lambda: self._active_pane.prev_tab())
        gm.addSeparator()
        home = str(Path.home())
        self._add_action(gm, "Home",      "Ctrl+Home", lambda: self._active_pane.navigate(home))
        self._add_action(gm, "Desktop",   "",          lambda: self._active_pane.navigate(str(Path.home() / "Desktop")))
        self._add_action(gm, "Downloads", "",          lambda: self._active_pane.navigate(str(Path.home() / "Downloads")))
        self._add_action(gm, "Documents", "",          lambda: self._active_pane.navigate(str(Path.home() / "Documents")))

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

    # ── dual pane ─────────────────────────────────────────────────────────────

    def _toggle_dual_pane(self):
        if self._tabs2.isVisible():
            self._tabs2.hide()
            self._active_pane = self._tabs
            self._on_navigated(self._tabs.current_path())
        else:
            self._tabs2.show()
            if not self._tabs2.current_path() or self._tabs2.current_path() == str(Path.home()):
                self._tabs2.navigate(self._tabs.current_path())
            self._browser_split.setSizes([600, 600])
            # Click in either pane → set it as active
            self._tabs.selection_changed.connect(lambda _: self._set_active(self._tabs))
            self._tabs2.selection_changed.connect(lambda _: self._set_active(self._tabs2))

    # ── terminal ──────────────────────────────────────────────────────────────

    def _toggle_terminal(self):
        if self._terminal.isVisible():
            self._hide_terminal()
        else:
            cwd = self._active_pane.current_path()
            self._terminal.open(cwd)
            self._terminal.show()
            total = self._content_split.height()
            self._content_split.setSizes([max(total - 220, 200), 220])
            self._terminal._view.setFocus()

    def _on_terminal_cwd(self, path: str):
        """Browser follows the terminal's current directory."""
        if path != self._active_pane.current_path():
            self._active_pane.navigate(path)

    def _hide_terminal(self):
        self._terminal.hide()
        self._terminal._shutdown()

    # ── filter ────────────────────────────────────────────────────────────────

    def _show_filter(self):
        b = self._active_pane._active_browser()
        if b:
            b.show_filter()

    # ── nav / status ──────────────────────────────────────────────────────────

    def _on_navigated(self, path: str):
        self._toolbar.update_path(path)
        self._toolbar.set_back_enabled(self._active_pane.can_go_back())
        self._toolbar.set_forward_enabled(self._active_pane.can_go_forward())
        try:
            count = len(os.listdir(path))
        except PermissionError:
            count = 0
        self._statusbar.set_info(count, 0)

    def _on_toggle_hidden(self, show: bool):
        self._tabs.toggle_hidden(show)
        if self._tabs2.isVisible():
            self._tabs2.toggle_hidden(show)

    # ── network (SMB) ─────────────────────────────────────────────────────────

    def _handle_navigate(self, path: str) -> None:
        if path.lower().startswith("smb://"):
            self._connect_smb(path)
        else:
            self._active_pane.navigate(path)

    def _connect_smb(self, url: str) -> None:
        parsed = urllib.parse.urlparse(url)
        host  = parsed.hostname or ""
        share = parsed.path.lstrip("/").split("/")[0]
        dlg = NetworkConnectDialog(host=host, share=share, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self._toolbar.update_path(self._active_pane.current_path())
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
        self._active_pane.navigate(mount_path)
        self._statusbar.show_message(f"Mounted: {mount_path}")

    def _on_mount_error(self, msg: str) -> None:
        QApplication.restoreOverrideCursor()
        self._toolbar.update_path(self._active_pane.current_path())
        self._statusbar.show_message("Mount failed")
        QMessageBox.critical(self, "SMB Connection Failed", msg)

    # ── selection ─────────────────────────────────────────────────────────────

    def _on_selection_changed(self, paths: list[str]):
        try:
            total = len(os.listdir(self._active_pane.current_path()))
        except PermissionError:
            total = 0
        self._statusbar.set_info(total, len(paths))

    # ── tabs ──────────────────────────────────────────────────────────────────

    def _new_tab(self):
        self._active_pane.new_tab(self._active_pane.current_path())

    # ── copy / cut / paste ───────────────────────────────────────────────────

    def _copy(self):
        sel = self._active_pane.selected_paths()
        if sel:
            self._clipboard.copy(sel)
            self._statusbar.show_message(f"{len(sel)} item(s) copied")

    def _cut(self):
        sel = self._active_pane.selected_paths()
        if sel:
            self._clipboard.cut(sel)
            self._statusbar.show_message(f"{len(sel)} item(s) cut")

    def _paste(self):
        if self._clipboard.is_empty():
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            result = self._clipboard.paste(
                self._active_pane.current_path(), self._ask_conflict
            )
        finally:
            QApplication.restoreOverrideCursor()
        self._active_pane.refresh()

        msg = f"{len(result.done)} item(s) pasted"
        if result.skipped:
            msg += f", {len(result.skipped)} skipped"
        if result.failed:
            msg += f", {len(result.failed)} failed"
            lines = [f"{Path(src).name}: {reason}" for src, reason in result.failed[:10]]
            if len(result.failed) > 10:
                lines.append(f"… and {len(result.failed) - 10} more")
            QMessageBox.warning(self, "Some items could not be pasted", "\n".join(lines))
        self._statusbar.show_message(msg)

    def _ask_conflict(self, conflict: Conflict) -> tuple[Choice, bool]:
        QApplication.restoreOverrideCursor()
        try:
            dlg = ConflictDialog(conflict.source, conflict.destination, self)
            dlg.exec()
            return dlg.choice, dlg.apply_to_all
        finally:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

    # ── file operations ───────────────────────────────────────────────────────

    def _delete(self):
        sel = self._active_pane.selected_paths()
        if not sel:
            return
        trash = system_trash()
        in_trash = trash.contains(sel[0])
        names = "\n".join(Path(p).name for p in sel[:5])
        if len(sel) > 5:
            names += f"\n… and {len(sel) - 5} more"
        if in_trash:
            title, question = "Delete Permanently", f"Delete permanently? This cannot be undone.\n\n{names}"
        else:
            title, question = "Move to Trash", f"Move to Trash?\n\n{names}"
        reply = QMessageBox.question(
            self, title, question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        failed = trash.erase(sel) if in_trash else trash.put(sel)
        self._active_pane.refresh()
        self._sidebar._refresh_trash_label()
        if failed:
            lines = [f"{Path(p).name}: {reason}" for p, reason in failed[:10]]
            if len(failed) > 10:
                lines.append(f"… and {len(failed) - 10} more")
            QMessageBox.warning(self, "Some items could not be deleted", "\n".join(lines))
        else:
            done = "Deleted" if in_trash else "Moved to Trash"
            self._statusbar.show_message(f"{done}: {len(sel)} item(s)")

    def _rename(self):
        sel = self._active_pane.selected_paths()
        if len(sel) == 1:
            old_name = Path(sel[0]).name
            new_name, ok = QInputDialog.getText(self, "Rename", "New name:", text=old_name)
            if ok and new_name and new_name != old_name:
                try:
                    fs.rename(sel[0], new_name)
                except Exception as e:
                    QMessageBox.warning(self, "Rename error", str(e))
                self._active_pane.refresh()
        elif len(sel) > 1:
            self._bulk_rename(sel)

    def _bulk_rename(self, paths: list[str]):
        if not paths:
            return
        dlg = RenameDialog(paths, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._active_pane.refresh()
            n = getattr(dlg, "renamed_count", 0)
            if n:
                self._statusbar.show_message(f"Renamed {n} item(s)")

    def _new_folder(self):
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if ok and name:
            try:
                fs.make_dir(self._active_pane.current_path(), name)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))
            self._active_pane.refresh()

    def _new_file(self):
        name, ok = QInputDialog.getText(self, "New File", "File name:", text="untitled.txt")
        if ok and name:
            try:
                fs.make_file(self._active_pane.current_path(), name)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))
            self._active_pane.refresh()

    def _open_selected(self):
        for p in self._active_pane.selected_paths():
            fs.open_file(p)

    def _reveal(self):
        sel = self._active_pane.selected_paths()
        if sel:
            fs.reveal_in_finder(sel[0])

    def _open_terminal(self):
        fs.open_in_terminal(self._active_pane.current_path())

    def _compress_selected(self):
        sel = self._active_pane.selected_paths()
        if not sel:
            return
        try:
            zip_path = fs.compress(sel, self._active_pane.current_path())
            self._active_pane.refresh()
            self._statusbar.show_message(f"Created: {Path(zip_path).name}")
        except Exception as e:
            QMessageBox.warning(self, "Compress error", str(e))

    def _get_info(self):
        sel = self._active_pane.selected_paths()
        if sel:
            self._active_pane._show_info(sel[0])
