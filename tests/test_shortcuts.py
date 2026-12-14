"""Keyboard shortcuts in the real main window (runs headless)."""
import pytest

pytest.importorskip("PyQt6.QtWidgets")
from PyQt6.QtCore import Qt                     # noqa: E402
from PyQt6.QtGui import QAction, QShortcut     # noqa: E402
from PyQt6.QtTest import QTest                 # noqa: E402

from tests.conftest import browser_at, select   # noqa: E402


def test_cut_and_paste_work_from_the_keyboard(window, tmp_path):
    (tmp_path / "home").mkdir()
    (tmp_path / "dl").mkdir()
    script = tmp_path / "home" / "JForex.sh"
    script.write_text("x")

    b = browser_at(window, tmp_path / "home")
    select(b, script)
    QTest.keyClick(b._active_view(), Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
    b = browser_at(window, tmp_path / "dl")
    QTest.keyClick(b._active_view(), Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    QTest.qWait(50)

    assert (tmp_path / "dl" / "JForex.sh").exists()
    assert not script.exists()


def test_every_shortcut_key_is_bound_once(window):
    keys = [a.shortcut().toString() for a in window.findChildren(QAction) if not a.shortcut().isEmpty()]
    keys += [s.key().toString() for s in window.findChildren(QShortcut)]
    duplicates = sorted({k for k in keys if keys.count(k) > 1})
    assert duplicates == []
