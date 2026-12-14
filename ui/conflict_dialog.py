"""File conflict dialog — shown when a copy/move destination already exists."""
import datetime
import stat
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QCheckBox, QFrame
)

from core.transfer import Choice


def _file_info(path: Path) -> str:
    try:
        st = path.stat()
        size = _human(st.st_size)
        mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
        return f"{size}  ·  {mtime}"
    except Exception:
        return ""


def _human(n: int) -> str:
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} GB"


class ConflictDialog(QDialog):
    """
    Shows when a file already exists at the destination.

    Result via .choice:  a core.transfer.Choice (SKIP if the dialog is closed)
    .apply_to_all:       True if user checked the checkbox
    """

    def __init__(self, src: str, dst: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("File Already Exists")
        self.setMinimumWidth(480)
        self.choice: Choice = Choice.SKIP
        self.apply_to_all: bool = False

        src_p, dst_p = Path(src), Path(dst)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        # ── header ───────────────────────────────────────────────────────────
        title = QLabel(f'<b>"{dst_p.name}"</b> already exists at this location.')
        title.setWordWrap(True)
        layout.addWidget(title)

        # ── file info rows ───────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        grid = QHBoxLayout()
        grid.addWidget(self._info_box("Existing file", dst_p))
        grid.addWidget(self._info_box("New file (source)", src_p))
        layout.addLayout(grid)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep2)

        # ── apply to all ─────────────────────────────────────────────────────
        self._chk = QCheckBox("Apply to all remaining conflicts")
        layout.addWidget(self._chk)

        # ── buttons ───────────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        btn_skip = QPushButton("Skip")
        btn_skip.setToolTip("Do not copy/move this file")
        btn_skip.clicked.connect(lambda: self._choose(Choice.SKIP))

        btn_replace = QPushButton("Replace")
        btn_replace.setToolTip("Overwrite the existing file")
        btn_replace.clicked.connect(lambda: self._choose(Choice.REPLACE))

        btn_keep = QPushButton("Keep Both")
        btn_keep.setDefault(True)
        btn_keep.setToolTip('Save as "<name> copy.<ext>"')
        btn_keep.clicked.connect(lambda: self._choose(Choice.KEEP_BOTH))

        for b in (btn_skip, btn_replace, btn_keep):
            btn_row.addWidget(b)

        layout.addLayout(btn_row)

    def _info_box(self, label: str, path: Path) -> QLabel:
        info = _file_info(path)
        w = QLabel(f"<b>{label}</b><br><small>{path.name}</small><br><small style='color:gray'>{info}</small>")
        w.setObjectName("conflictInfoBox")
        w.setAlignment(Qt.AlignmentFlag.AlignTop)
        return w

    def _choose(self, choice: Choice):
        self.choice = choice
        self.apply_to_all = self._chk.isChecked()
        self.accept()
