"""The system Trash: macOS ~/.Trash, or the freedesktop.org Trash on Linux.

Linux file managers (Dolphin, Files, Nemo, …) share one Trash at
~/.local/share/Trash: items in files/, and for each one an info/*.trashinfo
record of where it came from, which "Restore" relies on.
"""
import datetime
import errno
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import quote


class _Trash:
    files_dir: Path

    def contains(self, path: str) -> bool:
        """True for an item inside the Trash (not the Trash folder itself)."""
        p = Path(os.path.abspath(path))
        return p != self.files_dir and self.files_dir in p.parents

    def erase(self, paths: list[str]) -> list[tuple[str, str]]:
        """Delete items in the Trash for good. Returns (path, reason) failures."""
        failed = []
        for path in paths:
            p = Path(path)
            try:
                _remove(p)
                if p.parent == self.files_dir:
                    self._forget(p.name)
            except OSError as exc:
                failed.append((path, exc.strerror or str(exc)))
        return failed

    def _forget(self, name: str) -> None:
        """Drop any record kept about a top-level Trash item."""


class FreedesktopTrash(_Trash):
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files_dir = root / "files"
        self._info_dir = root / "info"

    def _forget(self, name: str) -> None:
        (self._info_dir / f"{name}.trashinfo").unlink(missing_ok=True)

    def put(self, paths: list[str]) -> list[tuple[str, str]]:
        """Move items to the Trash. Returns (path, reason) for those that failed."""
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self._info_dir.mkdir(parents=True, exist_ok=True)
        failed = []
        for path in paths:
            src = Path(os.path.abspath(path))
            if not _exists(src):
                continue                         # already gone
            name, info = self._reserve_name(src.name)
            try:
                info.write_bytes(
                    b"[Trash Info]\n"
                    b"Path=" + quote(os.fsencode(src)).encode("ascii") + b"\n"
                    b"DeletionDate="
                    + f"{datetime.datetime.now():%Y-%m-%dT%H:%M:%S}".encode("ascii") + b"\n"
                )
                _move_into_trash(src, self.files_dir / name)
            except _OriginalNotRemoved as exc:
                failed.append((path, str(exc)))  # full copy is safely in the Trash
            except OSError as exc:
                info.unlink(missing_ok=True)
                failed.append((path, _reason(exc)))
        return failed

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


class MacTrash(_Trash):
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files_dir = root

    def put(self, paths: list[str]) -> list[tuple[str, str]]:
        """Move items to the Trash. Returns (path, reason) for those that failed."""
        failed = []
        for path in paths:
            src = Path(path)
            if not _exists(src):
                continue
            stem, suffix = _split(src.name)
            dst, i = self.files_dir / src.name, 1
            while _exists(dst):
                dst = self.files_dir / f"{stem} {i}{suffix}"
                i += 1
            try:
                _move_into_trash(src, dst)
            except OSError as exc:
                failed.append((path, str(exc) if isinstance(exc, _OriginalNotRemoved) else _reason(exc)))
        return failed


def system_trash(platform: str = sys.platform,
                 env: "dict[str, str] | None" = None,
                 home: "Path | None" = None) -> "FreedesktopTrash | MacTrash":
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    if platform == "darwin":
        return MacTrash(home / ".Trash")
    xdg = env.get("XDG_DATA_HOME", "")
    # The XDG spec says to ignore relative paths.
    data_home = Path(xdg) if xdg and Path(xdg).is_absolute() else home / ".local" / "share"
    return FreedesktopTrash(data_home / "Trash")


def _split(name: str) -> tuple[str, str]:
    p = Path(name)
    return (p.stem, p.suffix) if p.suffix and p.stem else (name, "")


class _OriginalNotRemoved(OSError):
    """Copied into the Trash (another drive), but the original could not all be removed."""


def _move_into_trash(src: Path, dst: Path) -> None:
    """Move *src* to *dst*; if that fails, nothing is left half-done at *dst*."""
    try:
        os.rename(src, dst)
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
    # Another drive: copy, then remove the original.
    is_dir = src.is_dir() and not src.is_symlink()
    try:
        if is_dir:
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copy2(src, dst, follow_symlinks=False)
    except Exception as exc:
        _remove_quietly(dst)
        raise OSError(f"Could not copy to the Trash: {_reason(exc)}") from exc
    try:
        _remove(src)
    except OSError as exc:
        if not is_dir:
            _remove_quietly(dst)                 # original intact: undo the copy
            raise
        raise _OriginalNotRemoved(
            "Copied to the Trash, but part of the original could not be removed"
        ) from exc


def _remove_quietly(path: Path) -> None:
    try:
        if _exists(path):
            _remove(path)
    except OSError:
        pass


def _reason(exc: BaseException) -> str:
    if isinstance(exc, OSError) and exc.strerror:
        return exc.strerror
    return str(exc) or type(exc).__name__


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def _exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()
