"""Top toolbar: back, forward, up, address bar, view toggle."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QToolButton, QLineEdit,
    QSizePolicy, QButtonGroup, QPushButton
)


class Toolbar(QWidget):
    go_back      = pyqtSignal()
    go_forward   = pyqtSignal()
    go_up        = pyqtSignal()
    navigate     = pyqtSignal(str)   # address bar enter
    view_icons   = pyqtSignal()
    view_details = pyqtSignal()
    toggle_hidden = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("toolbar")

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(4)

        self._btn_back = self._nav_btn("←", self.go_back)
        self._btn_fwd  = self._nav_btn("→", self.go_forward)
        self._btn_up   = self._nav_btn("↑", self.go_up)

        lay.addWidget(self._btn_back)
        lay.addWidget(self._btn_fwd)
        lay.addWidget(self._btn_up)

        self._address = QLineEdit()
        self._address.setObjectName("addressBar")
        self._address.setPlaceholderText("Path…")
        self._address.returnPressed.connect(
            lambda: self.navigate.emit(self._address.text().strip())
        )
        lay.addWidget(self._address)

        # view toggle buttons
        self._btn_icons   = QPushButton("⊞")
        self._btn_details = QPushButton("☰")
        for b in (self._btn_icons, self._btn_details):
            b.setObjectName("viewToggle")
            b.setFixedSize(28, 28)
            b.setCheckable(True)

        self._btn_icons.setChecked(True)
        self._btn_icons.clicked.connect(lambda: self._set_view("icons"))
        self._btn_details.clicked.connect(lambda: self._set_view("details"))

        lay.addWidget(self._btn_icons)
        lay.addWidget(self._btn_details)

        # hidden files toggle
        self._btn_hidden = QPushButton(".")
        self._btn_hidden.setObjectName("viewToggle")
        self._btn_hidden.setFixedSize(28, 28)
        self._btn_hidden.setCheckable(True)
        self._btn_hidden.setToolTip("Show hidden files")
        self._btn_hidden.toggled.connect(self.toggle_hidden)
        lay.addWidget(self._btn_hidden)

    def _nav_btn(self, label: str, signal) -> QToolButton:
        btn = QToolButton()
        btn.setText(label)
        btn.setObjectName("navBtn")
        btn.clicked.connect(signal)
        return btn

    def update_path(self, path: str):
        self._address.setText(path)

    def set_back_enabled(self, enabled: bool):
        self._btn_back.setEnabled(enabled)

    def set_forward_enabled(self, enabled: bool):
        self._btn_fwd.setEnabled(enabled)

    def _set_view(self, mode: str):
        if mode == "icons":
            self._btn_icons.setChecked(True)
            self._btn_details.setChecked(False)
            self.view_icons.emit()
        else:
            self._btn_details.setChecked(True)
            self._btn_icons.setChecked(False)
            self.view_details.emit()
