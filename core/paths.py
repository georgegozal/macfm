"""Per-user folder for macfm's settings (bookmarks, recents)."""
import os
import shutil
import sys
from pathlib import Path


def app_data_dir(platform: str = sys.platform,
                 env: "dict[str, str] | None" = None,
                 home: "Path | None" = None) -> Path:
    """macOS:   ~/Library/Application Support/macfm
    Windows: %APPDATA%\\macfm
    Linux:   $XDG_CONFIG_HOME/macfm (default ~/.config/macfm). Not
             ~/.local/share/macfm: install.sh puts the app's code there and
             uninstall.sh deletes it.
    """
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    if platform == "darwin":
        return home / "Library" / "Application Support" / "macfm"
    if platform == "win32":
        return Path(env.get("APPDATA") or home / "AppData" / "Roaming") / "macfm"
    xdg = env.get("XDG_CONFIG_HOME", "")
    # The XDG spec says to ignore relative paths.
    base = Path(xdg) if xdg and Path(xdg).is_absolute() else home / ".config"
    return base / "macfm"


def migrate_legacy_data_dir(platform: str, home: Path, data_dir: Path) -> None:
    """Older versions wrote to ~/Library/Application Support/macfm on every OS.

    Off macOS, move those files into *data_dir*, then remove the old folders
    if nothing else lives in them. Nothing is deleted: when both folders hold
    the same file, the newer copy goes to *data_dir* and the older one stays
    in the old folder.
    """
    if platform == "darwin":
        return
    library = home / "Library"
    support = library / "Application Support"
    legacy = support / "macfm"
    if not legacy.is_dir():
        return
    data_dir.mkdir(parents=True, exist_ok=True)
    for item in legacy.iterdir():
        target = data_dir / item.name
        if target.exists():
            if item.is_file() and target.is_file() and _mtime(item) > _mtime(target):
                swap = legacy / f".{item.name}.macfm-swap"
                shutil.move(str(target), str(swap))
                shutil.move(str(item), str(target))
                shutil.move(str(swap), str(item))
        else:
            shutil.move(str(item), str(target))
    for folder in (legacy, support, library):
        try:
            folder.rmdir()               # only succeeds when empty
        except OSError:
            break


def _mtime(path: Path) -> float:
    return path.stat().st_mtime


DATA_DIR = app_data_dir()
