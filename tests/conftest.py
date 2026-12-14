"""Shared fixtures: a real main window, headless, with settings kept in tmp_path."""
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_qt_app = None   # keep the QApplication alive for the whole session


@pytest.fixture
def window(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PyQt6.QtWidgets")
    from PyQt6.QtTest import QTest
    global _qt_app
    _qt_app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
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


def browser_at(window, path: Path):
    from PyQt6.QtTest import QTest
    b = window._tabs._active_browser()
    b.navigate(str(path))
    QTest.qWait(300)
    return b


def select(browser, path: Path):
    """Select *path* in the browser, waiting for its folder listing to load."""
    from PyQt6.QtTest import QTest
    view = browser._active_view()

    def selected():
        idx = browser._proxy.mapFromSource(browser._model.index(str(path)))
        if idx.isValid():
            from PyQt6.QtCore import QItemSelectionModel as SM
            view.selectionModel().setCurrentIndex(
                idx, SM.SelectionFlag.ClearAndSelect | SM.SelectionFlag.Rows)
        return browser.selected_paths() == [str(path)]

    for _ in range(100):                       # up to ~2 s
        if selected():
            break
        QTest.qWait(20)
    else:
        raise AssertionError(f"could not select {path}; selected={browser.selected_paths()} valid={browser._model.index(str(path)).isValid()} cur={browser.current_path()}")
    view.setFocus()
