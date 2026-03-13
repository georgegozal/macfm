"""Bottom status bar: item count + selection info."""
from PyQt6.QtWidgets import QStatusBar, QLabel
from PyQt6.QtCore import Qt


class StatusBar(QStatusBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._label = QLabel()
        self.addWidget(self._label)
        self.setSizeGripEnabled(False)

    def set_info(self, total: int, selected: int):
        if selected:
            self._label.setText(f"{selected} selected  /  {total} items")
        else:
            self._label.setText(f"{total} items")
