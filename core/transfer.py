"""Clipboard transfers: copy / cut / paste with conflict resolution.

No Qt here. The UI supplies a *resolver* that is asked what to do when the
destination already holds an item with the same name.
"""
import os
import shutil
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Conflict:
    """*destination* already exists; the resolver picks what to do."""
    source: str
    destination: str


class Choice(Enum):
    """What to do with one conflict."""
    SKIP = "skip"
    REPLACE = "replace"
    KEEP_BOTH = "keep_both"


# Answers a conflict with (choice, apply_to_all): apply_to_all reuses the
# choice for every later conflict in the same paste.
Resolver = Callable[[Conflict], tuple[Choice, bool]]


class _Mode(Enum):
    COPY = "copy"
    CUT = "cut"


@dataclass
class TransferResult:
    done: list[str] = field(default_factory=list)       # destination paths written
    skipped: list[str] = field(default_factory=list)    # source paths left alone
    failed: list[tuple[str, str]] = field(default_factory=list)  # (source, reason)
    already_there: list[str] = field(default_factory=list)  # cut into its own folder


class Clipboard:
    def __init__(self) -> None:
        self._paths: list[str] = []
        self._mode = _Mode.COPY

    def copy(self, paths: list[str]) -> None:
        self._paths, self._mode = list(paths), _Mode.COPY

    def cut(self, paths: list[str]) -> None:
        self._paths, self._mode = list(paths), _Mode.CUT

    def is_empty(self) -> bool:
        return not self._paths

    def paste(self, dest_dir: str, resolver: Resolver) -> TransferResult:
        """Copy or move every clipboard item into *dest_dir*.

        *resolver* is called when an item with the same name already exists.
        Failures don't stop the batch. After a cut, only items that were not
        moved (failures, same-folder no-ops) stay on the clipboard.
        """
        result = TransferResult()
        remembered: Choice | None = None
        unmoved: list[str] = []
        dest = Path(dest_dir)

        for src in self._paths:
            source = Path(src)
            dst = dest / source.name
            try:
                _check_pasteable(source, dest)
                if source.parent.resolve() == dest.resolve():
                    if self._mode is _Mode.CUT:
                        unmoved.append(src)          # already here: nothing to do
                        result.already_there.append(src)
                        continue
                    choice = Choice.KEEP_BOTH               # Finder: duplicate as "name copy"
                elif _exists(dst):
                    choice = remembered
                    if choice is None:
                        choice, apply_to_all = resolver(Conflict(src, str(dst)))
                        if apply_to_all:
                            remembered = choice
                else:
                    choice = None

                if choice is Choice.SKIP:
                    result.skipped.append(src)
                    continue
                if choice is Choice.KEEP_BOTH:
                    dst = unique_copy_path(dst, is_dir=source.is_dir())
                if choice is Choice.REPLACE:
                    _replace(source, dst, self._mode)
                else:
                    _transfer(source, dst, self._mode)
            except Exception as exc:
                result.failed.append((src, _reason(exc)))
                unmoved.append(src)
                continue
            result.done.append(str(dst))

        if self._mode is _Mode.CUT:
            self._paths = unmoved
        return result


class TransferError(Exception):
    """A paste the rules refuse; the message is shown to the user."""


def _check_pasteable(source: Path, dest: Path) -> None:
    if not _exists(source):
        raise TransferError("No longer exists")
    if source.is_dir() and not source.is_symlink():
        src_real, dest_real = source.resolve(), dest.resolve()
        if dest_real == src_real or src_real in dest_real.parents:
            raise TransferError("Cannot paste a folder into itself")


def _exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def _transfer(src: Path, dst: Path, mode: _Mode) -> None:
    if mode is _Mode.CUT:
        shutil.move(str(src), str(dst))
    elif src.is_dir() and not src.is_symlink():
        shutil.copytree(str(src), str(dst), symlinks=True)
    else:
        shutil.copy2(str(src), str(dst), follow_symlinks=False)


def _replace(src: Path, dst: Path, mode: _Mode) -> None:
    """Swap *dst* for *src*; the original is removed only once the new one is in place."""
    token = uuid.uuid4().hex[:8]
    incoming = dst.parent / f".{dst.name}.macfm-incoming-{token}"
    outgoing = dst.parent / f".{dst.name}.macfm-outgoing-{token}"
    try:
        _transfer(src, incoming, mode)
    except Exception:
        _remove(incoming)
        raise
    try:
        os.rename(dst, outgoing)
    except Exception:
        _undo_incoming(src, incoming, mode)
        raise
    try:
        os.rename(incoming, dst)
    except Exception:
        os.rename(outgoing, dst)
        _undo_incoming(src, incoming, mode)
        raise
    _remove(outgoing)


def _undo_incoming(src: Path, incoming: Path, mode: _Mode) -> None:
    """Put a half-finished replace back: a cut item returns to where it came from."""
    if mode is _Mode.CUT:
        shutil.move(str(incoming), str(src))
    else:
        _remove(incoming)


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)
    elif _exists(path):
        path.unlink()


def _reason(exc: Exception) -> str:
    if isinstance(exc, shutil.Error):              # copytree: list of per-file errors
        errors = exc.args[0] if exc.args and isinstance(exc.args[0], list) else []
        return f"{len(errors)} item(s) inside could not be copied" if errors else str(exc)
    if isinstance(exc, OSError) and exc.strerror:
        return exc.strerror
    return str(exc) or type(exc).__name__


def unique_copy_path(dst: Path, is_dir: bool) -> Path:
    """'name copy.ext', then 'name copy 2.ext', … (folders keep their full name)."""
    if is_dir:
        stem, suffix = dst.name, ""
    else:
        stem, suffix = dst.stem, dst.suffix
    candidate = dst.parent / f"{stem} copy{suffix}"
    i = 2
    while _exists(candidate):
        candidate = dst.parent / f"{stem} copy {i}{suffix}"
        i += 1
    return candidate
