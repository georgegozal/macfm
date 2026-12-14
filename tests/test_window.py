"""Paste targets and selection in the real main window (headless)."""
from pathlib import Path

import pytest

pytest.importorskip("PyQt6.QtWidgets")
from PyQt6.QtWidgets import QMenu              # noqa: E402
from PyQt6.QtTest import QTest                 # noqa: E402

from tests.conftest import browser_at, select   # noqa: E402


_menus = []   # keep built menus (and their actions) alive during a test


def _menu_for(browser):
    menu = QMenu()
    _menus.append(menu)
    browser._show_context_menu_into(menu)
    return {a.text(): a for a in menu.actions()}


def test_right_click_paste_into_a_selected_folder(window, tmp_path):
    (tmp_path / "home" / "Downloads").mkdir(parents=True)
    script = tmp_path / "home" / "JForex.sh"
    script.write_text("x")

    b = browser_at(window, tmp_path / "home")
    select(b, script)
    window._cut()
    select(b, tmp_path / "home" / "Downloads")
    _menu_for(b)["Paste Into Folder"].trigger()
    QTest.qWait(50)

    assert (tmp_path / "home" / "Downloads" / "JForex.sh").exists()
    assert not script.exists()


def test_cut_and_paste_in_the_same_folder_says_so(window, tmp_path):
    (tmp_path / "home").mkdir()
    script = tmp_path / "home" / "JForex.sh"
    script.write_text("x")

    b = browser_at(window, tmp_path / "home")
    select(b, script)
    window._cut()
    window._paste()

    assert "already in this folder" in window._statusbar.currentMessage().lower()


def test_changing_folder_clears_the_selection(window, tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "f.txt").write_text("x")

    b = browser_at(window, tmp_path / "a")
    select(b, tmp_path / "a" / "f.txt")
    assert b.selected_paths() == [str(tmp_path / "a" / "f.txt")]
    b = browser_at(window, tmp_path / "b")

    assert b.selected_paths() == []
