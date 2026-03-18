"""Sidebar: places (fixed + user bookmarks) and mounted volumes."""
import json
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QListWidget, QListWidgetItem, QLabel, QVBoxLayout, QWidget, QFrame,
    QAbstractItemView, QMenu, QSizePolicy,
)

from core.fs import list_volumes


_BOOKMARKS_FILE = (
    Path.home() / "Library" / "Application Support" / "macfm" / "bookmarks.json"
)

_ROLE_PATH      = Qt.ItemDataRole.UserRole
_ROLE_REMOVABLE = Qt.ItemDataRole.UserRole + 1   # True for user-added entries

PLACES = [
    ("Home",      str(Path.home())),
    ("Desktop",   str(Path.home() / "Desktop")),
    ("Documents", str(Path.home() / "Documents")),
    ("Downloads", str(Path.home() / "Downloads")),
    ("Music",     str(Path.home() / "Music")),
    ("Pictures",  str(Path.home() / "Pictures")),
    ("Videos",    str(Path.home() / "Movies")),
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


class _PlacesList(QListWidget):
    """Places list that accepts folder drops to add custom bookmarks."""

    folder_dropped = pyqtSignal(str)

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
        self.setMinimumWidth(120)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(0)

        # ── Places (fixed defaults + user bookmarks) ─────────────────────────
        layout.addWidget(_section_label("  PLACES"))
        self._places_list = _PlacesList()
        self._places_list.setObjectName("sidebarList")
        self._places_list.setFrameShape(QFrame.Shape.NoFrame)
        self._places_list.setSpacing(1)
        self._places_list.itemClicked.connect(self._on_item_clicked)
        self._places_list.folder_dropped.connect(self._add_bookmark)
        self._places_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._places_list.customContextMenuRequested.connect(self._places_context_menu)
        # Places gets all the available vertical space
        layout.addWidget(self._places_list, stretch=1)

        # ── Devices ──────────────────────────────────────────────────────────
        layout.addWidget(_sep())
        layout.addWidget(_section_label("  DEVICES"))
        self._volumes_list = _PlacesList()
        self._volumes_list.setObjectName("sidebarList")
        self._volumes_list.setFrameShape(QFrame.Shape.NoFrame)
        self._volumes_list.setSpacing(1)
        self._volumes_list.itemClicked.connect(self._on_item_clicked)
        # Devices only takes as much height as its content needs
        self._volumes_list.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )
        layout.addWidget(self._volumes_list)

        self._populate_places()
        self._load_bookmarks()
        self._populate_volumes()

    # ── helpers ───────────────────────────────────────────────────────────────

    def _make_item(self, label: str, path: str, removable: bool = False) -> QListWidgetItem:
        item = QListWidgetItem(f"  {label}")
        item.setData(_ROLE_PATH, path)
        item.setData(_ROLE_REMOVABLE, removable)
        return item

    # ── places ────────────────────────────────────────────────────────────────

    def _populate_places(self):
        for label, path in PLACES:
            if Path(path).exists():
                self._places_list.addItem(self._make_item(label, path, removable=False))

    # ── bookmarks (stored at end of places list) ──────────────────────────────

    def _load_bookmarks(self):
        if not _BOOKMARKS_FILE.exists():
            return
        try:
            bookmarks = json.loads(_BOOKMARKS_FILE.read_text())
        except Exception:
            return
        for bk in bookmarks:
            p = bk.get("path", "")
            if Path(p).exists():
                self._places_list.addItem(
                    self._make_item(bk.get("label", Path(p).name), p, removable=True)
                )

    def _save_bookmarks(self):
        data = []
        for i in range(self._places_list.count()):
            item = self._places_list.item(i)
            if item.data(_ROLE_REMOVABLE):
                data.append({
                    "label": item.text().strip(),
                    "path":  item.data(_ROLE_PATH),
                })
        _BOOKMARKS_FILE.parent.mkdir(parents=True, exist_ok=True)
        _BOOKMARKS_FILE.write_text(json.dumps(data, indent=2))

    def _add_bookmark(self, path: str):
        # avoid duplicates
        for i in range(self._places_list.count()):
            if self._places_list.item(i).data(_ROLE_PATH) == path:
                return
        self._places_list.addItem(self._make_item(Path(path).name, path, removable=True))
        self._save_bookmarks()

    def _places_context_menu(self, pos):
        item = self._places_list.itemAt(pos)
        if item is None or not item.data(_ROLE_REMOVABLE):
            return   # no menu for fixed places
        menu = QMenu(self)
        act = menu.addAction("Remove from Places")
        act.triggered.connect(lambda: self._remove_bookmark(item))
        menu.exec(self._places_list.mapToGlobal(pos))

    def _remove_bookmark(self, item: QListWidgetItem):
        self._places_list.takeItem(self._places_list.row(item))
        self._save_bookmarks()

    # ── volumes ───────────────────────────────────────────────────────────────

    def _populate_volumes(self):
        self._volumes_list.clear()
        for vol in list_volumes():
            self._volumes_list.addItem(self._make_item(Path(vol).name, vol))

    def refresh_volumes(self):
        self._populate_volumes()

    # ── clicks ────────────────────────────────────────────────────────────────

    def _on_item_clicked(self, item: QListWidgetItem):
        path = item.data(_ROLE_PATH)
        if path:
            self.navigate.emit(path)
