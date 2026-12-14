"""Keyboard shortcuts in the real main window (runs headless)."""
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PyQt6.QtWidgets")
from PyQt6.QtCore import Qt                     # noqa: E402
from PyQt6.QtGui import QAction, QShortcut     # noqa: E402
from PyQt6.QtTest import QTest                 # noqa: E402

_app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def window(tmp_path, monkeypatch):
    import ui.sidebar as sidebar
    monkeypatch.setattr(sidebar, "_RECENTS_FILE", tmp_path / "cfg" / "recents.json")
    monkeypatch.setattr(sidebar, "_BOOKMARKS_FILE", tmp_path / "cfg" / "bookmarks.json")
    monkeypatch.setattr(sidebar, "_TRASH", tmp_path / "Trash")
    from ui.main_window import MainWindow
    w = MainWindow()
    w.show()
    QTest.qWait(50)
    yield w
    w.close()


def _browser_at(window, path: Path):
    b = window._tabs._active_browser()
    b.navigate(str(path))
    QTest.qWait(300)
    return b


def _select(browser, path: Path):
    idx = browser._proxy.mapFromSource(browser._model.index(str(path)))
    view = browser._active_view()
    view.setCurrentIndex(idx)
    view.setFocus()


def test_cut_and_paste_work_from_the_keyboard(window, tmp_path):
    (tmp_path / "home").mkdir()
    (tmp_path / "dl").mkdir()
    script = tmp_path / "home" / "JForex.sh"
    script.write_text("x")

    b = _browser_at(window, tmp_path / "home")
    _select(b, script)
    QTest.keyClick(b._active_view(), Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
    b = _browser_at(window, tmp_path / "dl")
    QTest.keyClick(b._active_view(), Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    QTest.qWait(50)

    assert (tmp_path / "dl" / "JForex.sh").exists()
    assert not script.exists()


def test_every_shortcut_key_is_bound_once(window):
    keys = [a.shortcut().toString() for a in window.findChildren(QAction) if not a.shortcut().isEmpty()]
    keys += [s.key().toString() for s in window.findChildren(QShortcut)]
    duplicates = sorted({k for k in keys if keys.count(k) > 1})
    assert duplicates == []
