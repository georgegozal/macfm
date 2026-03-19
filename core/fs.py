"""Filesystem operations — copy, move, delete, rename, open."""
import os
import sys
import time
import shutil
import subprocess
import urllib.parse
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


def unique_copy_path(dst_path: Path) -> Path:
    """Return a non-colliding path by appending ' copy', ' copy 2', etc."""
    stem, suffix, parent = dst_path.stem, dst_path.suffix, dst_path.parent
    candidate = parent / f"{stem} copy{suffix}"
    i = 2
    while candidate.exists():
        candidate = parent / f"{stem} copy {i}{suffix}"
        i += 1
    return candidate


# Sentinel values returned by copy() to signal a conflict
CONFLICT_EXISTS = "__CONFLICT_EXISTS__"


def copy(src: str, dst_dir: str, on_conflict: str = "ask") -> str:
    """
    Copy src into dst_dir. Returns destination path on success.

    on_conflict:
        "ask"       → return CONFLICT_EXISTS so the caller can show a dialog
        "replace"   → overwrite silently
        "skip"      → do nothing, return ""
        "keep_both" → rename with ' copy' suffix
    """
    src_path = Path(src)
    dst_path = Path(dst_dir) / src_path.name

    if dst_path.exists() and dst_path.resolve() == src_path.resolve():
        # pasting into the same directory as the source
        if on_conflict in ("ask", "keep_both"):
            dst_path = unique_copy_path(dst_path)
        else:
            # "skip" or "replace" → no-op (can't overwrite a file with itself)
            return str(dst_path)
    elif dst_path.exists():
        if on_conflict == "ask":
            return CONFLICT_EXISTS
        elif on_conflict == "skip":
            return ""
        elif on_conflict == "keep_both":
            dst_path = unique_copy_path(dst_path)
        # "replace" → fall through, overwrite

    if src_path.is_dir():
        if dst_path.exists():
            shutil.rmtree(str(dst_path))
        shutil.copytree(str(src_path), str(dst_path))
    else:
        shutil.copy2(str(src_path), str(dst_path))
    return str(dst_path)


def move(src: str, dst_dir: str, on_conflict: str = "ask") -> str:
    """
    Move src into dst_dir. Returns destination path on success.

    on_conflict: "ask" | "replace" | "skip" | "keep_both"
    """
    src_path = Path(src)
    dst_path = Path(dst_dir) / src_path.name

    if dst_path.exists() and dst_path.resolve() == src_path.resolve():
        return ""   # moving to same location — no-op

    if dst_path.exists():
        if on_conflict == "ask":
            return CONFLICT_EXISTS
        elif on_conflict == "skip":
            return ""
        elif on_conflict == "keep_both":
            dst_path = unique_copy_path(dst_path)
        # "replace" → fall through

    shutil.move(str(src_path), str(dst_path))
    return str(dst_path)


def make_dir(parent: str, name: str) -> str:
    """Create a new directory, return its path."""
    new_dir = Path(parent) / name
    new_dir.mkdir(parents=False, exist_ok=False)
    return str(new_dir)


def make_file(parent: str, name: str) -> str:
    """Create an empty file, return its path."""
    new_file = Path(parent) / name
    new_file.touch()
    return str(new_file)


def open_in_terminal(path: str) -> None:
    """Open a Terminal window at the given directory."""
    dir_path = path if Path(path).is_dir() else str(Path(path).parent)
    script = f'tell application "Terminal" to do script "cd {dir_path!r}"'
    subprocess.Popen(["osascript", "-e", script])


def compress(paths: list[str], dst_dir: str) -> str:
    """Zip a list of files/dirs into dst_dir/<name>.zip. Returns zip path."""
    import zipfile, os
    if len(paths) == 1:
        arc_name = Path(paths[0]).name + ".zip"
    else:
        arc_name = Path(dst_dir).name + "_archive.zip"
    zip_path = Path(dst_dir) / arc_name
    with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
        for src in paths:
            p = Path(src)
            if p.is_dir():
                for f in p.rglob("*"):
                    zf.write(str(f), str(f.relative_to(p.parent)))
            else:
                zf.write(str(p), p.name)
    return str(zip_path)


def extract(archive: str, dst_dir: str) -> None:
    """Extract a zip archive into dst_dir."""
    import zipfile
    with zipfile.ZipFile(archive, "r") as zf:
        zf.extractall(dst_dir)


def get_open_with_apps(path: str) -> list[tuple[str, str]]:
    """Return [(app_name, app_path), ...] that can open this file on macOS."""
    try:
        result = subprocess.run(
            ["python3", "-c",
             f"""
import subprocess, json
r = subprocess.run(
    ['mdls', '-name', 'kMDItemContentType', '-raw', {path!r}],
    capture_output=True, text=True
)
print(r.stdout.strip())
"""],
            capture_output=True, text=True, timeout=3
        )
    except Exception:
        pass

    # Use lsregister dump filtered by extension — simpler approach
    ext = Path(path).suffix.lower()
    common = {
        ".txt": [("TextEdit", "/System/Applications/TextEdit.app"),
                 ("VS Code", "/Applications/Visual Studio Code.app")],
        ".py":  [("VS Code", "/Applications/Visual Studio Code.app"),
                 ("TextEdit", "/System/Applications/TextEdit.app")],
        ".pdf": [("Preview", "/System/Applications/Preview.app")],
        ".png": [("Preview", "/System/Applications/Preview.app"),
                 ("Photos", "/System/Applications/Photos.app")],
        ".jpg": [("Preview", "/System/Applications/Preview.app"),
                 ("Photos", "/System/Applications/Photos.app")],
        ".jpeg": [("Preview", "/System/Applications/Preview.app"),
                  ("Photos", "/System/Applications/Photos.app")],
    }
    apps = common.get(ext, [])
    # always add Finder
    apps = [(n, p) for n, p in apps if Path(p).exists()]
    return apps


def human_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def mount_smb(host: str, share: str, username: str, password: str) -> str:
    """Mount an SMB share via Finder/osascript. Returns the new /Volumes path.

    Raises RuntimeError with a human-readable message on failure.
    Only supported on macOS.
    """
    if sys.platform != "darwin":
        raise RuntimeError("SMB mounting is only supported on macOS.")

    if password:
        creds = f"{urllib.parse.quote(username)}:{urllib.parse.quote(password)}@"
    elif username:
        creds = f"{urllib.parse.quote(username)}@"
    else:
        creds = ""

    smb_url = f"smb://{creds}{host}/{share}"

    # Snapshot /Volumes so we can detect the new entry after mounting
    volumes = Path("/Volumes")
    before = set(volumes.iterdir()) if volumes.exists() else set()

    result = subprocess.run(
        ["osascript", "-e",
         f'tell application "Finder" to mount volume "{smb_url}"'],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0 or "error" in result.stderr.lower():
        msg = result.stderr.strip() or result.stdout.strip() or "Unknown error"
        raise RuntimeError(f"Could not mount {host}/{share}: {msg}")

    # Poll /Volumes for up to 15 s waiting for the new mount to appear
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        time.sleep(0.5)
        after = set(volumes.iterdir()) if volumes.exists() else set()
        new = after - before
        if new:
            return str(sorted(new)[0])

    raise RuntimeError(
        f"Share appeared to mount but could not be found under /Volumes after 15 s."
    )
