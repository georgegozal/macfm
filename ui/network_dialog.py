"""Dialog for connecting to a network share (SMB)."""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QFrame,
)


class NetworkConnectDialog(QDialog):
    """Popup to enter SMB connection credentials.

    Pre-filled from a parsed URL when supplied.  After exec():
        .result_host     – str or None if cancelled
        .result_share    – str or None if cancelled
        .result_username – str (may be empty)
        .result_password – str (may be empty)
    """

    def __init__(self, host: str = "", share: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Connect to Server")
        self.setMinimumWidth(380)

        # Public result slots — None means the user cancelled
        self.result_host: str | None = None
        self.result_share: str | None = None
        self.result_username: str | None = None
        self.result_password: str | None = None

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        layout.addWidget(QLabel("<b>Connect to SMB Share</b>"))

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        form = QFormLayout()
        form.setSpacing(8)

        self._host_edit = QLineEdit(host)
        self._host_edit.setPlaceholderText("e.g. 192.168.1.100")
        form.addRow("Host:", self._host_edit)

        self._share_edit = QLineEdit(share)
        self._share_edit.setPlaceholderText("Share name")
        form.addRow("Share:", self._share_edit)

        self._user_edit = QLineEdit()
        self._user_edit.setPlaceholderText("Username (optional)")
        form.addRow("Username:", self._user_edit)

        self._pass_edit = QLineEdit()
        self._pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._pass_edit.setPlaceholderText("Password (optional)")
        form.addRow("Password:", self._pass_edit)

        layout.addLayout(form)

        # Inline error label — hidden until validation fails
        self._status = QLabel()
        self._status.setStyleSheet("color: red;")
        self._status.hide()
        layout.addWidget(self._status)

        # Button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_connect = QPushButton("Connect")
        btn_connect.setDefault(True)
        btn_connect.clicked.connect(self._on_connect)
        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_connect)
        layout.addLayout(btn_row)

    # ------------------------------------------------------------------

    def _on_connect(self) -> None:
        host = self._host_edit.text().strip()
        share = self._share_edit.text().strip()

        if not host:
            self._show_error("Host is required.")
            return
        if not share:
            self._show_error("Share name is required.")
            return

        self.result_host = host
        self.result_share = share
        self.result_username = self._user_edit.text().strip()
        self.result_password = self._pass_edit.text()
        self.accept()

    def _show_error(self, msg: str) -> None:
        self._status.setText(msg)
        self._status.show()
