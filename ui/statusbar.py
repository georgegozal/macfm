"""Bottom status bar."""
from PyQt6.QtWidgets import QStatusBar, QLabel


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

    def show_message(self, msg: str, timeout_ms: int = 3000):
        self.showMessage(msg, timeout_ms)
