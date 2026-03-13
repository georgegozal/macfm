"""Filesystem operations — copy, move, delete, rename, open."""
import os
import shutil
import subprocess
from pathlib import Path


def list_volumes() -> list[str]:
    """Return mounted volume paths visible in /Volumes."""
    vols = []
    volumes_dir = Path("/Volumes")
    if volumes_dir.exists():
        for v in sorted(volumes_dir.iterdir()):
            vols.append(str(v))
    return vols


def open_file(path: str) -> None:
    """Open file with the default macOS application."""
    subprocess.Popen(["open", path])


def reveal_in_finder(path: str) -> None:
    subprocess.Popen(["open", "-R", path])


def move_to_trash(paths: list[str]) -> None:
    """Move files/dirs to macOS Trash via osascript."""
    for path in paths:
        p = Path(path)
        if p.exists():
            trash = Path.home() / ".Trash" / p.name
            # avoid collision
            if trash.exists():
                stem, suffix = p.stem, p.suffix
                i = 1
                while trash.exists():
                    trash = Path.home() / ".Trash" / f"{stem} {i}{suffix}"
                    i += 1
            shutil.move(str(p), str(trash))


def rename(src: str, new_name: str) -> str:
    """Rename a file/dir in-place, return new path."""
    src_path = Path(src)
    dst_path = src_path.parent / new_name
    src_path.rename(dst_path)
    return str(dst_path)


def copy(src: str, dst_dir: str) -> str:
    """Copy src into dst_dir, return destination path."""
    src_path = Path(src)
    dst_path = Path(dst_dir) / src_path.name
    if src_path.is_dir():
        shutil.copytree(str(src_path), str(dst_path))
    else:
        shutil.copy2(str(src_path), str(dst_path))
    return str(dst_path)


def move(src: str, dst_dir: str) -> str:
    """Move src into dst_dir, return destination path."""
    src_path = Path(src)
    dst_path = Path(dst_dir) / src_path.name
    shutil.move(str(src_path), str(dst_path))
    return str(dst_path)


def make_dir(parent: str, name: str) -> str:
    """Create a new directory, return its path."""
    new_dir = Path(parent) / name
    new_dir.mkdir(parents=False, exist_ok=False)
    return str(new_dir)


def human_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"
