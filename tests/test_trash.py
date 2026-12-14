"""Behaviour of the Trash: where trashed items go on each platform."""
from pathlib import Path
from urllib.parse import quote

from core.trash import FreedesktopTrash, MacTrash


def make(path: Path, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_freedesktop_trash_moves_the_file_and_records_where_it_came_from(tmp_path):
    src = make(tmp_path / "home" / "Downloads" / "report final.pdf", "pdf")
    trash = FreedesktopTrash(tmp_path / "home" / ".local" / "share" / "Trash")

    trash.put([str(src)])

    assert not src.exists()
    assert (trash.files_dir / "report final.pdf").read_text() == "pdf"
    info = (trash.root / "info" / "report final.pdf.trashinfo").read_text()
    assert info.startswith("[Trash Info]\n")
    assert f"Path={quote(str(src))}\n" in info
    assert "DeletionDate=" in info


def test_freedesktop_trash_keeps_both_items_with_the_same_name(tmp_path):
    first = make(tmp_path / "a" / "note.txt", "first")
    second = make(tmp_path / "b" / "note.txt", "second")
    trash = FreedesktopTrash(tmp_path / "Trash")

    trash.put([str(first)])
    trash.put([str(second)])

    assert (trash.files_dir / "note.txt").read_text() == "first"
    assert (trash.files_dir / "note 2.txt").read_text() == "second"
    info = (trash.root / "info" / "note 2.txt.trashinfo").read_text()
    assert f"Path={quote(str(second))}\n" in info


def test_freedesktop_trash_takes_a_whole_folder(tmp_path):
    make(tmp_path / "proj" / "sub" / "f.txt", "deep")
    trash = FreedesktopTrash(tmp_path / "Trash")

    trash.put([str(tmp_path / "proj")])

    assert not (tmp_path / "proj").exists()
    assert (trash.files_dir / "proj" / "sub" / "f.txt").read_text() == "deep"
    assert (trash.root / "info" / "proj.trashinfo").exists()


def test_a_failed_trash_leaves_no_record_behind(tmp_path):
    trash = FreedesktopTrash(tmp_path / "Trash")

    try:
        trash.put([str(tmp_path / "missing.txt")])
    except OSError:
        pass

    assert list((trash.root / "info").iterdir()) == []


def test_mac_trash_moves_into_the_trash_folder(tmp_path):
    first = make(tmp_path / "a" / "note.txt", "first")
    second = make(tmp_path / "b" / "note.txt", "second")
    trash = MacTrash(tmp_path / ".Trash")
    trash.root.mkdir()

    trash.put([str(first)])
    trash.put([str(second)])

    assert (trash.files_dir / "note.txt").read_text() == "first"
    assert (trash.files_dir / "note 1.txt").read_text() == "second"
