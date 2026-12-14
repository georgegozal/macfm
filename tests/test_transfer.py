"""Behaviour of the clipboard: copy / cut / paste with conflict handling."""
from pathlib import Path

import pytest

from core.transfer import Choice, Clipboard


def make(path: Path, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def never_asked(conflict):
    raise AssertionError(f"resolver should not be called for {conflict}")


def test_copy_paste_puts_a_copy_in_the_destination(tmp_path):
    src = make(tmp_path / "a" / "note.txt", "hello")
    dest = tmp_path / "b"
    dest.mkdir()

    cb = Clipboard()
    cb.copy([str(src)])
    result = cb.paste(str(dest), never_asked)

    assert (dest / "note.txt").read_text() == "hello"
    assert src.exists()
    assert result.failed == []


def test_copy_paste_copies_a_whole_folder(tmp_path):
    make(tmp_path / "a" / "proj" / "sub" / "f.txt", "deep")
    dest = tmp_path / "b"
    dest.mkdir()

    cb = Clipboard()
    cb.copy([str(tmp_path / "a" / "proj")])
    cb.paste(str(dest), never_asked)

    assert (dest / "proj" / "sub" / "f.txt").read_text() == "deep"


def test_cut_paste_moves_and_empties_the_clipboard(tmp_path):
    src = make(tmp_path / "a" / "note.txt", "hello")
    dest = tmp_path / "b"
    dest.mkdir()

    cb = Clipboard()
    cb.cut([str(src)])
    cb.paste(str(dest), never_asked)

    assert (dest / "note.txt").read_text() == "hello"
    assert not src.exists()
    assert cb.is_empty()


def answer(choice, apply_to_all=False):
    calls = []

    def resolver(conflict):
        calls.append(conflict)
        return choice, apply_to_all

    resolver.calls = calls
    return resolver


def test_skip_leaves_the_existing_file_untouched(tmp_path):
    src = make(tmp_path / "a" / "note.txt", "new")
    existing = make(tmp_path / "b" / "note.txt", "old")

    cb = Clipboard()
    cb.copy([str(src)])
    result = cb.paste(str(tmp_path / "b"), answer(Choice.SKIP))

    assert existing.read_text() == "old"
    assert result.skipped == [str(src)]


def test_keep_both_adds_a_copy_suffix(tmp_path):
    src = make(tmp_path / "a" / "note.txt", "new")
    make(tmp_path / "b" / "note.txt", "old")
    make(tmp_path / "b" / "note copy.txt", "older")

    cb = Clipboard()
    cb.copy([str(src)])
    cb.paste(str(tmp_path / "b"), answer(Choice.KEEP_BOTH))

    assert (tmp_path / "b" / "note.txt").read_text() == "old"
    assert (tmp_path / "b" / "note copy 2.txt").read_text() == "new"


def test_keep_both_on_a_folder_keeps_the_whole_name(tmp_path):
    make(tmp_path / "a" / "lib.v2" / "f.txt", "new")
    make(tmp_path / "b" / "lib.v2" / "f.txt", "old")

    cb = Clipboard()
    cb.copy([str(tmp_path / "a" / "lib.v2")])
    cb.paste(str(tmp_path / "b"), answer(Choice.KEEP_BOTH))

    assert (tmp_path / "b" / "lib.v2 copy" / "f.txt").read_text() == "new"


def test_apply_to_all_asks_only_once(tmp_path):
    for n in ("1.txt", "2.txt", "3.txt"):
        make(tmp_path / "a" / n, "new")
        make(tmp_path / "b" / n, "old")

    resolver = answer(Choice.SKIP, apply_to_all=True)
    cb = Clipboard()
    cb.copy([str(tmp_path / "a" / n) for n in ("1.txt", "2.txt", "3.txt")])
    result = cb.paste(str(tmp_path / "b"), resolver)

    assert len(resolver.calls) == 1
    assert len(result.skipped) == 3


def test_replace_overwrites_a_file(tmp_path):
    src = make(tmp_path / "a" / "note.txt", "new")
    make(tmp_path / "b" / "note.txt", "old")

    cb = Clipboard()
    cb.copy([str(src)])
    cb.paste(str(tmp_path / "b"), answer(Choice.REPLACE))

    assert (tmp_path / "b" / "note.txt").read_text() == "new"


def test_replace_on_move_swaps_the_folder_instead_of_nesting_it(tmp_path):
    make(tmp_path / "a" / "proj" / "new.txt", "new")
    make(tmp_path / "b" / "proj" / "old.txt", "old")

    cb = Clipboard()
    cb.cut([str(tmp_path / "a" / "proj")])
    cb.paste(str(tmp_path / "b"), answer(Choice.REPLACE))

    assert sorted(p.name for p in (tmp_path / "b" / "proj").iterdir()) == ["new.txt"]
    assert not (tmp_path / "a" / "proj").exists()


def test_replace_on_copy_swaps_the_whole_folder(tmp_path):
    make(tmp_path / "a" / "proj" / "new.txt", "new")
    make(tmp_path / "b" / "proj" / "old.txt", "old")

    cb = Clipboard()
    cb.copy([str(tmp_path / "a" / "proj")])
    cb.paste(str(tmp_path / "b"), answer(Choice.REPLACE))

    assert sorted(p.name for p in (tmp_path / "b" / "proj").iterdir()) == ["new.txt"]


def test_failed_replace_keeps_the_original_and_leaves_no_debris(tmp_path):
    make(tmp_path / "a" / "proj" / "ok.txt", "new")
    unreadable = make(tmp_path / "a" / "proj" / "secret.txt", "new")
    unreadable.chmod(0)
    make(tmp_path / "b" / "proj" / "old.txt", "old")

    try:
        cb = Clipboard()
        cb.copy([str(tmp_path / "a" / "proj")])
        result = cb.paste(str(tmp_path / "b"), answer(Choice.REPLACE))
    finally:
        unreadable.chmod(0o644)

    assert (tmp_path / "b" / "proj" / "old.txt").read_text() == "old"
    assert [p.name for p in (tmp_path / "b").iterdir()] == ["proj"]
    assert [src for src, _ in result.failed] == [str(tmp_path / "a" / "proj")]


def test_copy_into_its_own_folder_makes_a_copy_without_asking(tmp_path):
    src = make(tmp_path / "a" / "note.txt", "hello")

    cb = Clipboard()
    cb.copy([str(src)])
    cb.paste(str(tmp_path / "a"), never_asked)
    cb.paste(str(tmp_path / "a"), never_asked)

    assert (tmp_path / "a" / "note copy.txt").read_text() == "hello"
    assert (tmp_path / "a" / "note copy 2.txt").read_text() == "hello"


def test_cut_into_its_own_folder_does_nothing_and_keeps_the_clipboard(tmp_path):
    src = make(tmp_path / "a" / "note.txt", "hello")

    cb = Clipboard()
    cb.cut([str(src)])
    result = cb.paste(str(tmp_path / "a"), never_asked)

    assert [p.name for p in (tmp_path / "a").iterdir()] == ["note.txt"]
    assert result.done == [] and result.failed == []
    assert result.already_there == [str(src)]
    assert not cb.is_empty()


@pytest.mark.parametrize("mode", ["copy", "cut"])
def test_folder_cannot_be_pasted_into_itself(tmp_path, mode):
    make(tmp_path / "proj" / "sub" / "f.txt")

    cb = Clipboard()
    getattr(cb, mode)([str(tmp_path / "proj")])
    result = cb.paste(str(tmp_path / "proj" / "sub"), never_asked)

    assert result.failed == [(str(tmp_path / "proj"), "Cannot paste a folder into itself")]
    assert sorted(p.name for p in (tmp_path / "proj" / "sub").iterdir()) == ["f.txt"]


def test_failures_do_not_stop_the_rest_of_the_batch(tmp_path):
    good = make(tmp_path / "a" / "good.txt")
    gone = tmp_path / "a" / "gone.txt"
    dest = tmp_path / "b"
    dest.mkdir()

    cb = Clipboard()
    cb.copy([str(gone), str(good)])
    result = cb.paste(str(dest), never_asked)

    assert result.done == [str(dest / "good.txt")]
    assert [src for src, _ in result.failed] == [str(gone)]


def test_cut_keeps_only_the_items_that_failed_on_the_clipboard(tmp_path):
    good = make(tmp_path / "a" / "good.txt")
    gone = tmp_path / "a" / "gone.txt"
    dest = tmp_path / "b"
    dest.mkdir()

    cb = Clipboard()
    cb.cut([str(gone), str(good)])
    cb.paste(str(dest), never_asked)
    retry = cb.paste(str(dest), never_asked)

    assert [src for src, _ in retry.failed] == [str(gone)]
    assert retry.done == []


@pytest.mark.parametrize("mode", ["copy", "cut"])
def test_replace_a_folder_with_an_item_from_inside_it(tmp_path, mode):
    make(tmp_path / "proj" / "proj" / "inner.txt", "inner")
    make(tmp_path / "proj" / "outer.txt", "outer")

    cb = Clipboard()
    getattr(cb, mode)([str(tmp_path / "proj" / "proj")])
    result = cb.paste(str(tmp_path), answer(Choice.REPLACE))

    assert result.failed == []
    assert sorted(p.name for p in (tmp_path / "proj").iterdir()) == ["inner.txt"]


def test_keep_both_names_by_the_pasted_item_not_the_existing_one(tmp_path):
    src = make(tmp_path / "a" / "data.json", "file")
    (tmp_path / "b" / "data.json").mkdir(parents=True)

    cb = Clipboard()
    cb.copy([str(src)])
    cb.paste(str(tmp_path / "b"), answer(Choice.KEEP_BOTH))

    assert (tmp_path / "b" / "data copy.json").read_text() == "file"


def fail_first_rename(monkeypatch, *, of=None, onto=None):
    """Make the OS refuse one rename, as with a busy or locked item."""
    import os
    real_rename = os.rename
    state = {"armed": True}

    def rename(a, b, *args, **kwargs):
        if state["armed"] and (
            (of is not None and Path(a) == of) or (onto is not None and Path(b) == onto)
        ):
            state["armed"] = False
            raise OSError(16, "Device or resource busy")
        return real_rename(a, b, *args, **kwargs)

    monkeypatch.setattr(os, "rename", rename)


@pytest.mark.parametrize("mode", ["copy", "cut"])
@pytest.mark.parametrize("stuck", ["existing item can't be moved aside", "new item can't take its place"])
def test_replace_that_fails_mid_swap_leaves_everything_as_it_was(tmp_path, monkeypatch, mode, stuck):
    src = make(tmp_path / "a" / "f.txt", "new")
    existing = make(tmp_path / "b" / "f.txt", "old")
    if stuck == "existing item can't be moved aside":
        fail_first_rename(monkeypatch, of=existing)
    else:
        fail_first_rename(monkeypatch, onto=existing)

    cb = Clipboard()
    getattr(cb, mode)([str(src)])
    result = cb.paste(str(tmp_path / "b"), answer(Choice.REPLACE))

    assert src.read_text() == "new"
    assert existing.read_text() == "old"
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == ["f.txt"]
    assert sorted(p.name for p in (tmp_path / "b").iterdir()) == ["f.txt"]
    assert [s for s, _ in result.failed] == [str(src)]
    assert not cb.is_empty()
