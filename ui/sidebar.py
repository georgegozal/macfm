"""Sidebar: places, bookmarks, recent files, and mounted volumes."""
import json
import os
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtWidgets import (
    QListWidget, QListWidgetItem, QLabel, QVBoxLayout, QWidget, QFrame,
    QAbstractItemView, QMenu, QSizePolicy,
)

from core.fs import list_volumes, human_size
from core.trash import system_trash


_BOOKMARKS_FILE = (
    Path.home() / "Library" / "Application Support" / "macfm" / "bookmarks.json"
)
_RECENTS_FILE = (
    Path.home() / "Library" / "Application Support" / "macfm" / "recents.json"
)
_MAX_RECENTS = 10
_TRASH = system_trash().files_dir

_ROLE_PATH      = Qt.ItemDataRole.UserRole
_ROLE_REMOVABLE = Qt.ItemDataRole.UserRole + 1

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


def _trash_size() -> str:
    """Return human-readable total size of the Trash."""
    try:
        total = 0
        for entry in os.scandir(_TRASH):
            try:
                if entry.is_file(follow_symlinks=False):
                    total += entry.stat(follow_symlinks=False).st_size
                elif entry.is_dir(follow_symlinks=False):
                    for root, _, files in os.walk(entry.path):
                        for fn in files:
                            try:
                                total += os.path.getsize(os.path.join(root, fn))
                            except OSError:
                                pass
            except OSError:
                pass
        return human_size(total) if total > 0 else ""
    except (OSError, StopIteration):
        return ""


class _PlacesList(QListWidget):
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

        # ── Places ───────────────────────────────────────────────────────────
        layout.addWidget(_section_label("  PLACES"))
        self._places_list = _PlacesList()
        self._places_list.setObjectName("sidebarList")
        self._places_list.setFrameShape(QFrame.Shape.NoFrame)
        self._places_list.setSpacing(1)
        self._places_list.itemClicked.connect(self._on_item_clicked)
        self._places_list.folder_dropped.connect(self._add_bookmark)
        self._places_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._places_list.customContextMenuRequested.connect(self._places_context_menu)
        layout.addWidget(self._places_list, stretch=1)

        # ── Recent ───────────────────────────────────────────────────────────
        layout.addWidget(_sep())
        self._recent_section = _section_label("  RECENT")
        layout.addWidget(self._recent_section)
        self._recent_list = QListWidget()
        self._recent_list.setObjectName("sidebarList")
        self._recent_list.setFrameShape(QFrame.Shape.NoFrame)
        self._recent_list.setSpacing(1)
        self._recent_list.itemClicked.connect(self._on_item_clicked)
        self._recent_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self._recent_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._recent_list.customContextMenuRequested.connect(self._recent_context_menu)
        layout.addWidget(self._recent_list)

        # ── Devices ──────────────────────────────────────────────────────────
        layout.addWidget(_sep())
        layout.addWidget(_section_label("  DEVICES"))
        self._volumes_list = _PlacesList()
        self._volumes_list.setObjectName("sidebarList")
        self._volumes_list.setFrameShape(QFrame.Shape.NoFrame)
        self._volumes_list.setSpacing(1)
        self._volumes_list.itemClicked.connect(self._on_item_clicked)
        self._volumes_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout.addWidget(self._volumes_list)

        self._populate_places()
        self._load_bookmarks()
        self._populate_recents()
        self._populate_volumes()

        # Refresh trash size every 30 s
        self._trash_timer = QTimer(self)
        self._trash_timer.timeout.connect(self._refresh_trash_label)
        self._trash_timer.start(30_000)
        self._refresh_trash_label()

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
                self._places_list.addItem(self._make_item(label, path))

    def _refresh_trash_label(self):
        """Update or add the Trash entry with current size."""
        # Find existing trash item
        for i in range(self._places_list.count()):
            item = self._places_list.item(i)
            if item.data(_ROLE_PATH) == str(_TRASH):
                sz = _trash_size()
                label = f"Trash  {sz}" if sz else "Trash"
                item.setText(f"  {label}")
                return
        # Not yet added — create it (the folder may not exist on a fresh system)
        try:
            _TRASH.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        sz = _trash_size()
        label = f"Trash  {sz}" if sz else "Trash"
        self._places_list.addItem(self._make_item(label, str(_TRASH)))

    # ── bookmarks ─────────────────────────────────────────────────────────────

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
                data.append({"label": item.text().strip(), "path": item.data(_ROLE_PATH)})
        _BOOKMARKS_FILE.parent.mkdir(parents=True, exist_ok=True)
        _BOOKMARKS_FILE.write_text(json.dumps(data, indent=2))

    def _add_bookmark(self, path: str):
        for i in range(self._places_list.count()):
            if self._places_list.item(i).data(_ROLE_PATH) == path:
                return
        self._places_list.addItem(self._make_item(Path(path).name, path, removable=True))
        self._save_bookmarks()

    def _places_context_menu(self, pos):
        item = self._places_list.itemAt(pos)
        if item is None or not item.data(_ROLE_REMOVABLE):
            return
        menu = QMenu(self)
        menu.addAction("Remove from Places").triggered.connect(
            lambda: self._remove_bookmark(item)
        )
        menu.exec(self._places_list.mapToGlobal(pos))

    def _remove_bookmark(self, item: QListWidgetItem):
        self._places_list.takeItem(self._places_list.row(item))
        self._save_bookmarks()

    # ── recents ───────────────────────────────────────────────────────────────

    def _load_recents(self) -> list[str]:
        if not _RECENTS_FILE.exists():
            return []
        try:
            return json.loads(_RECENTS_FILE.read_text())
        except Exception:
            return []

    def _save_recents(self, paths: list[str]):
        _RECENTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        _RECENTS_FILE.write_text(json.dumps(paths, indent=2))

    def _populate_recents(self):
        self._recent_list.clear()
        for path in self._load_recents():
            p = Path(path)
            if p.exists():
                self._recent_list.addItem(self._make_item(p.name, path))
        self._recent_section.setVisible(self._recent_list.count() > 0)
        # Update max height
        self._recent_list.setVisible(self._recent_list.count() > 0)

    def push_recent(self, path: str):
        """Call this whenever the user navigates to a directory."""
        recents = self._load_recents()
        if path in recents:
            recents.remove(path)
        recents.insert(0, path)
        recents = recents[:_MAX_RECENTS]
        self._save_recents(recents)
        self._populate_recents()

    def _recent_context_menu(self, pos):
        menu = QMenu(self)
        menu.addAction("Clear Recent").triggered.connect(self._clear_recents)
        menu.exec(self._recent_list.mapToGlobal(pos))

    def _clear_recents(self):
        self._save_recents([])
        self._populate_recents()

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
