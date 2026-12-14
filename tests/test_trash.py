"""Behaviour of the Trash: where trashed items go on each platform."""
from pathlib import Path
from urllib.parse import quote

from core.trash import FreedesktopTrash, MacTrash, system_trash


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


def test_items_already_in_the_trash_are_recognised(tmp_path):
    src = make(tmp_path / "a" / "note.txt")
    trash = FreedesktopTrash(tmp_path / "Trash")
    trash.put([str(src)])

    assert trash.contains(str(trash.files_dir / "note.txt"))
    assert not trash.contains(str(tmp_path / "a"))
    assert not trash.contains(str(trash.files_dir))


def test_erasing_from_the_trash_removes_the_item_and_its_record(tmp_path):
    make(tmp_path / "a" / "note.txt")
    make(tmp_path / "a" / "proj" / "f.txt")
    trash = FreedesktopTrash(tmp_path / "Trash")
    trash.put([str(tmp_path / "a" / "note.txt"), str(tmp_path / "a" / "proj")])

    failed = trash.erase([str(trash.files_dir / "note.txt"), str(trash.files_dir / "proj")])

    assert failed == []
    assert list(trash.files_dir.iterdir()) == []
    assert list((trash.root / "info").iterdir()) == []


def test_mac_trash_erase_removes_the_item(tmp_path):
    trash = MacTrash(tmp_path / ".Trash")
    junk = make(trash.files_dir / "junk.txt")

    assert trash.contains(str(junk))
    assert trash.erase([str(junk)]) == []
    assert not junk.exists()


def test_names_that_are_not_utf8_can_be_trashed(tmp_path):
    import os
    raw = os.path.join(os.fsencode(tmp_path), b"caf\xe9.txt")
    with open(raw, "w") as f:
        f.write("x")
    trash = FreedesktopTrash(tmp_path / "Trash")

    assert trash.put([os.fsdecode(raw)]) == []

    assert not os.path.exists(raw)
    info = (trash.root / "info" / (os.fsdecode(b"caf\xe9.txt") + ".trashinfo")).read_bytes()
    assert b"caf%E9.txt\n" in info


def test_a_missing_item_is_skipped_and_the_rest_still_go(tmp_path):
    good = make(tmp_path / "a" / "good.txt")
    trash = FreedesktopTrash(tmp_path / "Trash")

    failed = trash.put([str(tmp_path / "a" / "gone.txt"), str(good)])

    assert failed == []
    assert (trash.files_dir / "good.txt").exists()
    assert sorted(p.name for p in (trash.root / "info").iterdir()) == ["good.txt.trashinfo"]


def test_an_item_that_cannot_be_moved_is_reported_and_leaves_no_debris(tmp_path):
    locked_dir = tmp_path / "locked"
    stuck = make(locked_dir / "stuck.txt", "keep me")
    good = make(tmp_path / "a" / "good.txt")
    trash = FreedesktopTrash(tmp_path / "Trash")
    locked_dir.chmod(0o555)          # can read the file, can't remove it
    try:
        failed = trash.put([str(stuck), str(good)])
    finally:
        locked_dir.chmod(0o755)

    assert [p for p, _ in failed] == [str(stuck)]
    assert stuck.read_text() == "keep me"
    assert sorted(p.name for p in trash.files_dir.iterdir()) == ["good.txt"]
    assert sorted(p.name for p in (trash.root / "info").iterdir()) == ["good.txt.trashinfo"]


def on_another_drive(monkeypatch):
    """Make every rename fail the way it does across filesystems."""
    import errno
    import os

    def rename(a, b, *args, **kwargs):
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    monkeypatch.setattr(os, "rename", rename)


def test_items_on_another_drive_are_copied_in_and_removed(tmp_path, monkeypatch):
    note = make(tmp_path / "usb" / "note.txt", "n")
    make(tmp_path / "usb" / "proj" / "f.txt", "f")
    trash = FreedesktopTrash(tmp_path / "Trash")
    on_another_drive(monkeypatch)

    failed = trash.put([str(note), str(tmp_path / "usb" / "proj")])

    assert failed == []
    assert list((tmp_path / "usb").iterdir()) == []
    assert (trash.files_dir / "note.txt").read_text() == "n"
    assert (trash.files_dir / "proj" / "f.txt").read_text() == "f"


def test_a_file_on_another_drive_that_cannot_be_removed_is_left_as_it_was(tmp_path, monkeypatch):
    locked_dir = tmp_path / "usb"
    stuck = make(locked_dir / "stuck.txt", "keep me")
    trash = FreedesktopTrash(tmp_path / "Trash")
    on_another_drive(monkeypatch)
    locked_dir.chmod(0o555)
    try:
        failed = trash.put([str(stuck)])
    finally:
        locked_dir.chmod(0o755)

    assert [p for p, _ in failed] == [str(stuck)]
    assert stuck.read_text() == "keep me"
    assert list(trash.files_dir.iterdir()) == []
    assert list((trash.root / "info").iterdir()) == []


def test_system_trash_follows_xdg_data_home_on_linux():
    home = Path("/home/u")
    assert system_trash("linux", {}, home).root == home / ".local/share/Trash"
    assert system_trash("linux", {"XDG_DATA_HOME": "/d"}, home).root == Path("/d/Trash")
    assert system_trash("linux", {"XDG_DATA_HOME": "rel"}, home).root == home / ".local/share/Trash"
    assert system_trash("darwin", {}, home).files_dir == home / ".Trash"
