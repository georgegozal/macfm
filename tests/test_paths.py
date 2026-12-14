"""Where macfm keeps its settings (bookmarks, recents) on each platform."""
from pathlib import Path

from core.paths import app_data_dir, migrate_legacy_data_dir

HOME = Path("/home/u")


def test_linux_uses_the_xdg_config_folder():
    assert app_data_dir("linux", {}, HOME) == HOME / ".config" / "macfm"


def test_linux_respects_xdg_config_home():
    env = {"XDG_CONFIG_HOME": "/data/cfg"}
    assert app_data_dir("linux", env, HOME) == Path("/data/cfg/macfm")


def test_linux_ignores_a_relative_xdg_config_home():
    env = {"XDG_CONFIG_HOME": "relative/cfg"}
    assert app_data_dir("linux", env, HOME) == HOME / ".config" / "macfm"


def test_macos_uses_application_support():
    assert app_data_dir("darwin", {}, HOME) == HOME / "Library" / "Application Support" / "macfm"


def test_windows_uses_appdata():
    env = {"APPDATA": r"C:\Users\u\AppData\Roaming"}
    assert app_data_dir("win32", env, HOME) == Path(r"C:\Users\u\AppData\Roaming") / "macfm"


def test_linux_moves_settings_from_the_old_macos_style_folder(tmp_path):
    old = tmp_path / "Library" / "Application Support" / "macfm"
    old.mkdir(parents=True)
    (old / "recents.json").write_text('["/home/u/Music"]')
    new = tmp_path / ".config" / "macfm"

    migrate_legacy_data_dir("linux", tmp_path, new)

    assert (new / "recents.json").read_text() == '["/home/u/Music"]'
    assert not (tmp_path / "Library").exists()


def _both_have_recents(tmp_path, legacy_text, new_text, legacy_is_newer):
    import os
    old = tmp_path / "Library" / "Application Support" / "macfm"
    old.mkdir(parents=True)
    (old / "recents.json").write_text(legacy_text)
    (tmp_path / "Library" / "Application Support" / "other-app").mkdir()
    new = tmp_path / ".config" / "macfm"
    new.mkdir(parents=True)
    (new / "recents.json").write_text(new_text)
    older, newer = (new, old) if legacy_is_newer else (old, new)
    os.utime(older / "recents.json", (1_000_000, 1_000_000))
    os.utime(newer / "recents.json", (2_000_000, 2_000_000))
    return old, new


def test_migration_never_deletes_settings_when_the_new_copy_is_newer(tmp_path):
    old, new = _both_have_recents(tmp_path, "legacy", "current", legacy_is_newer=False)

    migrate_legacy_data_dir("linux", tmp_path, new)

    assert (new / "recents.json").read_text() == "current"
    assert (old / "recents.json").read_text() == "legacy"
    assert (tmp_path / "Library" / "Application Support" / "other-app").is_dir()


def test_migration_brings_over_a_newer_legacy_copy_and_keeps_the_older_one(tmp_path):
    old, new = _both_have_recents(tmp_path, "legacy", "current", legacy_is_newer=True)

    migrate_legacy_data_dir("linux", tmp_path, new)

    assert (new / "recents.json").read_text() == "legacy"
    assert (old / "recents.json").read_text() == "current"


def test_migration_does_nothing_on_macos(tmp_path):
    old = tmp_path / "Library" / "Application Support" / "macfm"
    old.mkdir(parents=True)
    (old / "recents.json").write_text("x")

    migrate_legacy_data_dir("darwin", tmp_path, old)

    assert (old / "recents.json").read_text() == "x"
