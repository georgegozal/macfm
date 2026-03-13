"""Sidebar: bookmarks (Home, Desktop, Downloads, etc.) + mounted volumes."""
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QListWidget, QListWidgetItem, QLabel, QVBoxLayout, QWidget, QFrame

from core.fs import list_volumes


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


class Sidebar(QWidget):
    navigate = pyqtSignal(str)   # emitted when user clicks a place/volume

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(180)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(_section_label("  PLACES"))
        self._places_list = self._make_list()
        layout.addWidget(self._places_list)

        self._sep = QFrame()
        self._sep.setFrameShape(QFrame.Shape.HLine)
        self._sep.setObjectName("sidebarSep")
        layout.addWidget(self._sep)

        layout.addWidget(_section_label("  DEVICES"))
        self._volumes_list = self._make_list()
        layout.addWidget(self._volumes_list)

        layout.addStretch()

        self._populate_places()
        self._populate_volumes()

    def _make_list(self) -> QListWidget:
        lw = QListWidget()
        lw.setObjectName("sidebarList")
        lw.setFrameShape(QFrame.Shape.NoFrame)
        lw.setSpacing(1)
        lw.itemClicked.connect(self._on_item_clicked)
        return lw

    def _populate_places(self):
        for label, path, _icon in PLACES:
            if Path(path).exists():
                item = QListWidgetItem(f"  {label}")
                item.setData(Qt.ItemDataRole.UserRole, path)
                self._places_list.addItem(item)

    def _populate_volumes(self):
        self._volumes_list.clear()
        for vol in list_volumes():
            name = Path(vol).name
            item = QListWidgetItem(f"  {name}")
            item.setData(Qt.ItemDataRole.UserRole, vol)
            self._volumes_list.addItem(item)

    def _on_item_clicked(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            self.navigate.emit(path)

    def refresh_volumes(self):
        self._populate_volumes()
