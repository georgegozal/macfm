"""Bulk rename dialog with optional regex find/replace."""
import re
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QCheckBox, QMessageBox,
)

from core import fs


class RenameDialog(QDialog):
    def __init__(self, paths: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Bulk Rename — {len(paths)} items")
        self.resize(720, 480)
        self._paths = paths
        self._build_ui()
        self._populate()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # Find / replace row
        top = QHBoxLayout()
        self._chk_regex = QCheckBox("Regex")
        self._txt_find = QLineEdit()
        self._txt_find.setPlaceholderText("Find…")
        self._txt_replace = QLineEdit()
        self._txt_replace.setPlaceholderText("Replace with…")
        btn_preview = QPushButton("Preview")
        btn_preview.clicked.connect(self._preview)
        btn_reset = QPushButton("Reset")
        btn_reset.clicked.connect(self._reset)
        top.addWidget(self._chk_regex)
        top.addWidget(self._txt_find, 2)
        top.addWidget(QLabel("→"))
        top.addWidget(self._txt_replace, 2)
        top.addWidget(btn_preview)
        top.addWidget(btn_reset)
        layout.addLayout(top)

        # Live preview table
        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels(["Current name", "New name"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.setShowGrid(False)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setDefaultSectionSize(22)
        layout.addWidget(self._table)

        hint = QLabel('Edit "New name" cells directly, or use Find/Replace above. '
                      "Unchanged rows are skipped.")
        hint.setObjectName("hintLabel")
        layout.addWidget(hint)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        self._btn_ok = QPushButton("Rename")
        self._btn_ok.setDefault(True)
        self._btn_ok.clicked.connect(self._do_rename)
        btns.addWidget(btn_cancel)
        btns.addWidget(self._btn_ok)
        layout.addLayout(btns)

    def _populate(self):
        self._table.setRowCount(len(self._paths))
        for i, path in enumerate(self._paths):
            name = Path(path).name
            old = QTableWidgetItem(name)
            old.setFlags(old.flags() & ~Qt.ItemFlag.ItemIsEditable)
            new = QTableWidgetItem(name)
            self._table.setItem(i, 0, old)
            self._table.setItem(i, 1, new)

    def _preview(self):
        find = self._txt_find.text()
        replace = self._txt_replace.text()
        if not find:
            return
        for row in range(self._table.rowCount()):
            old_name = self._table.item(row, 0).text()
            try:
                if self._chk_regex.isChecked():
                    new_name = re.sub(find, replace, old_name)
                else:
                    new_name = old_name.replace(find, replace)
                self._table.item(row, 1).setText(new_name)
            except re.error as e:
                QMessageBox.warning(self, "Regex error", str(e))
                return

    def _reset(self):
        for row in range(self._table.rowCount()):
            self._table.item(row, 1).setText(self._table.item(row, 0).text())

    def _do_rename(self):
        errors = []
        renamed = 0
        for row in range(self._table.rowCount()):
            old_name = self._table.item(row, 0).text()
            new_name = self._table.item(row, 1).text().strip()
            if not new_name or new_name == old_name:
                continue
            try:
                fs.rename(self._paths[row], new_name)
                renamed += 1
            except Exception as e:
                errors.append(f"{old_name}: {e}")
        if errors:
            QMessageBox.warning(self, "Rename errors", "\n".join(errors))
        self.renamed_count = renamed
        self.accept()
