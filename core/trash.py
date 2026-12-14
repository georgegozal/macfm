"""The system Trash: macOS ~/.Trash, or the freedesktop.org Trash on Linux.

Linux file managers (Dolphin, Files, Nemo, …) share one Trash at
~/.local/share/Trash: items in files/, and for each one an info/*.trashinfo
record of where it came from, which "Restore" relies on.
"""
import datetime
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import quote


class FreedesktopTrash:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files_dir = root / "files"
        self._info_dir = root / "info"

    def put(self, paths: list[str]) -> None:
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self._info_dir.mkdir(parents=True, exist_ok=True)
        for path in paths:
            src = Path(os.path.abspath(path))
            name, info = self._reserve_name(src.name)
            try:
                info.write_text(
                    "[Trash Info]\n"
                    f"Path={quote(str(src))}\n"
                    f"DeletionDate={datetime.datetime.now():%Y-%m-%dT%H:%M:%S}\n"
                )
                shutil.move(str(src), str(self.files_dir / name))
            except Exception:
                info.unlink(missing_ok=True)
                raise

    def _reserve_name(self, name: str) -> tuple[str, Path]:
        """Claim a free name by creating its .trashinfo exclusively (as the spec asks)."""
        stem, suffix = _split(name)
        candidate, i = name, 2
        while True:
            info = self._info_dir / f"{candidate}.trashinfo"
            if not _exists(self.files_dir / candidate):
                try:
                    info.touch(exist_ok=False)
                    return candidate, info
                except FileExistsError:
                    pass
            candidate = f"{stem} {i}{suffix}"
            i += 1


class MacTrash:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files_dir = root

    def put(self, paths: list[str]) -> None:
        for path in paths:
            src = Path(path)
            stem, suffix = _split(src.name)
            dst, i = self.files_dir / src.name, 1
            while _exists(dst):
                dst = self.files_dir / f"{stem} {i}{suffix}"
                i += 1
            shutil.move(str(src), str(dst))


def system_trash() -> "FreedesktopTrash | MacTrash":
    if sys.platform == "darwin":
        return MacTrash(Path.home() / ".Trash")
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return FreedesktopTrash(Path(data_home) / "Trash")


def _split(name: str) -> tuple[str, str]:
    p = Path(name)
    return (p.stem, p.suffix) if p.suffix and p.stem else (name, "")


def _exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()
