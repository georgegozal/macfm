"""Sidebar: places, bookmarks (drag-and-drop), and mounted volumes."""
import json
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QListWidget, QListWidgetItem, QLabel, QVBoxLayout, QWidget, QFrame,
    QAbstractItemView, QMenu,
)

from core.fs import list_volumes


_BOOKMARKS_FILE = (
    Path.home() / "Library" / "Application Support" / "macfm" / "bookmarks.json"
)

PLACES = [
    ("Home",      str(Path.home()),                     "user-home"),
    ("Desktop",   str(Path.home() / "Desktop"),         "user-desktop"),
    ("Documents", str(Path.home() / "Documents"),       "folder-documents"),
    ("Downloads", str(Path.home() / "Downloads"),       "folder-downloads"),
    ("Music",     str(Path.home() / "Music"),           "folder-music"),
    ("Pictures",  str(Path.home() / "Pictures"),        "folder-pictures"),
    ("Videos",    str(Path.home() / "Movies"),          "folder-videos"),
]


def _section_label(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("sidebarSection")
    return lbl


def _sep() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    f.setObjectName("sidebarSep")
    return f


class _DropList(QListWidget):
    """QListWidget that accepts folder drag-and-drop from the file browser or Finder."""

    folder_dropped = pyqtSignal(str)   # emits the dropped folder path

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            if any(Path(u.toLocalFile()).is_dir() for u in event.mimeData().urls()):
                event.acceptProposedAction()
                return
        event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if Path(path).is_dir():
                self.folder_dropped.emit(path)
        event.acceptProposedAction()


class Sidebar(QWidget):
    navigate = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setMinimumWidth(120)   # resizable — no fixed width

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(0)

        # ── Places ──────────────────────────────────────────────────────────
        layout.addWidget(_section_label("  PLACES"))
        self._places_list = self._make_list()
        layout.addWidget(self._places_list)

        # ── Bookmarks ────────────────────────────────────────────────────────
        layout.addWidget(_sep())
        layout.addWidget(_section_label("  BOOKMARKS"))

        self._bk_list = _DropList()
        self._bk_list.setObjectName("sidebarList")
        self._bk_list.setFrameShape(QFrame.Shape.NoFrame)
        self._bk_list.setSpacing(1)
        self._bk_list.itemClicked.connect(self._on_item_clicked)
        self._bk_list.folder_dropped.connect(self._add_bookmark)
        self._bk_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._bk_list.customContextMenuRequested.connect(self._bk_context_menu)
        layout.addWidget(self._bk_list)

        # empty-state hint
        self._bk_hint = QLabel("  Drop folders here")
        self._bk_hint.setObjectName("sidebarHint")
        layout.addWidget(self._bk_hint)

        # ── Devices ──────────────────────────────────────────────────────────
        layout.addWidget(_sep())
        layout.addWidget(_section_label("  DEVICES"))
        self._volumes_list = self._make_list()
        layout.addWidget(self._volumes_list)

        layout.addStretch()

        self._populate_places()
        self._load_bookmarks()
        self._populate_volumes()

    # ── helpers ───────────────────────────────────────────────────────────────

    def _make_list(self) -> QListWidget:
        lw = QListWidget()
        lw.setObjectName("sidebarList")
        lw.setFrameShape(QFrame.Shape.NoFrame)
        lw.setSpacing(1)
        lw.itemClicked.connect(self._on_item_clicked)
        return lw

    def _make_item(self, label: str, path: str) -> QListWidgetItem:
        item = QListWidgetItem(f"  {label}")
        item.setData(Qt.ItemDataRole.UserRole, path)
        return item

    # ── places ────────────────────────────────────────────────────────────────

    def _populate_places(self):
        for label, path, _icon in PLACES:
            if Path(path).exists():
                self._places_list.addItem(self._make_item(label, path))

    # ── bookmarks ─────────────────────────────────────────────────────────────

    def _load_bookmarks(self):
        self._bk_list.clear()
        bookmarks = []
        if _BOOKMARKS_FILE.exists():
            try:
                bookmarks = json.loads(_BOOKMARKS_FILE.read_text())
            except Exception:
                pass
        for bk in bookmarks:
            p = bk.get("path", "")
            if Path(p).exists():
                self._bk_list.addItem(
                    self._make_item(bk.get("label", Path(p).name), p)
                )
        self._update_bk_hint()

    def _save_bookmarks(self):
        data = []
        for i in range(self._bk_list.count()):
            item = self._bk_list.item(i)
            data.append({
                "label": item.text().strip(),
                "path":  item.data(Qt.ItemDataRole.UserRole),
            })
        _BOOKMARKS_FILE.parent.mkdir(parents=True, exist_ok=True)
        _BOOKMARKS_FILE.write_text(json.dumps(data, indent=2))

    def _add_bookmark(self, path: str):
        # avoid duplicates
        for i in range(self._bk_list.count()):
            if self._bk_list.item(i).data(Qt.ItemDataRole.UserRole) == path:
                return
        self._bk_list.addItem(self._make_item(Path(path).name, path))
        self._save_bookmarks()
        self._update_bk_hint()

    def _update_bk_hint(self):
        self._bk_hint.setVisible(self._bk_list.count() == 0)

    def _bk_context_menu(self, pos):
        item = self._bk_list.itemAt(pos)
        if item is None:
            return
        menu = QMenu(self)
        act = menu.addAction("Remove Bookmark")
        act.triggered.connect(lambda: self._remove_bookmark(item))
        menu.exec(self._bk_list.mapToGlobal(pos))

    def _remove_bookmark(self, item: QListWidgetItem):
        self._bk_list.takeItem(self._bk_list.row(item))
        self._save_bookmarks()
        self._update_bk_hint()

    # ── volumes ───────────────────────────────────────────────────────────────

    def _populate_volumes(self):
        self._volumes_list.clear()
        for vol in list_volumes():
            self._volumes_list.addItem(self._make_item(Path(vol).name, vol))

    def refresh_volumes(self):
        self._populate_volumes()

    # ── clicks ────────────────────────────────────────────────────────────────

    def _on_item_clicked(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            self.navigate.emit(path)
