"""The favorites store: local and Workshop marks, Steam's cached list, one file for two processes."""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp(prefix="favorites_test_"))
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir()

from app.engines.favorites import (                                       # noqa: E402
    NOT_CARRIED, OLD_MARK, CarriedMarks, FavoritesStore, copies_of_favorites)
from app.engines.library_index import FolderInfo                          # noqa: E402

WORKSHOP = "X:/steam/steamapps/workshop/content/431960/123"
COPY = "X:/reserve/123"


def store(tag):
    return FavoritesStore(TMP / tag / "favorites.sqlite")


def test_missing_file_is_empty():
    s = store("missing")
    seen = s.snapshot()
    assert seen.steam is None and seen.read_at is None and seen.problem == ""
    assert seen.value(WORKSHOP) is None and seen.value("X:/reserve/a") is False
    assert not seen.imported and not s.path.exists()
    assert FavoritesStore().path == TMP / "data" / "favorites.sqlite"


def test_local_follows_moves_and_protected():
    s = store("local")
    empty = s.stamp()
    s.set_local("[protected] A", True)
    assert s.stamp() != empty
    seen = s.snapshot()
    assert seen.is_local("a") and seen.value("Y:/myprojects/a") is True
    assert seen.value(Path("X:/reserve/[Protected] A")) is True
    s.set_local("a", False)
    assert not s.snapshot().is_local("[protected] A")


def test_copy_and_workshop_are_separate():
    s = store("separate")
    s.replace_steam(["123"], time.time())
    assert s.snapshot().value(WORKSHOP) is True and s.snapshot().value(COPY) is False
    s.set_steam("123", False)
    s.carry_many({COPY: True})
    assert s.snapshot().value(WORKSHOP) is False and s.snapshot().value(COPY) is True
    s.carry_many({COPY: False})
    assert s.snapshot().value(COPY) is False


def test_a_jobs_marks():
    s = store("job")
    current = TMP / "job" / "myprojects"
    for name in ("[protected] 1", "2", "[protected]"):
        (current / name).mkdir(parents=True)
    old = ("1", "2", "3")
    s.carry_many({name: True for name in old})
    marks = CarriedMarks(str(current), s)
    kept = [marks.add(f"X:/reserve/{name}", on)
            for name, on in (("1", False), ("2", False), ("3", False), ("4 (2)", True), ("5", None))]
    assert s.snapshot().local == set(old), "nothing is written before write()"
    marks.write()
    # an old mark goes, unless a wallpaper in use has it
    assert s.snapshot().local == {"1", "2", "4 (2)"}
    assert [k.note for k in kept] == ["", "", "", "", NOT_CARRIED]
    assert kept[0] == "X:/reserve/1"
    for unknown in ("", None, str(current / "gone")):   # nobody can say what is in use
        marks = CarriedMarks(unknown, s)
        assert marks.add("X:/reserve/1", False).note == ""
        marks.write()
        assert s.snapshot().is_local("1")


def test_a_jobs_marks_wait_for_a_lock_once():
    s = store("locked")
    current = TMP / "locked" / "myprojects"
    current.mkdir(parents=True)
    s.carry_many({"1": True, "2": True})
    s.wait = 0.3
    marks = CarriedMarks(str(current), s)
    kept = [marks.add(name, on) for name, on in (("1", False), ("2", True), ("3", False), ("4", True))]
    held = sqlite3.connect(s.path, isolation_level=None)
    held.execute("BEGIN IMMEDIATE")
    began = time.monotonic()
    for _ in range(5):
        marks.write(wait=False)
    assert time.monotonic() - began < 0.2, "waited for the lock"
    assert not any(k.note for k in kept), "it may still be written"
    marks.write()
    assert 0.25 < time.monotonic() - began < 0.8, "one wait"
    # only what is wrong in the file is said: 2 is a favorite there already, 3 is none
    assert [k.note for k in kept] == [OLD_MARK, "", "", NOT_CARRIED]
    held.close()
    marks = CarriedMarks(str(current), s)
    marks.add("4", True)
    held = sqlite3.connect(s.path, isolation_level=None)
    held.execute("BEGIN IMMEDIATE")
    marks.write(wait=False)
    held.close()
    assert not s.snapshot().is_local("4")
    marks.add("5", True)
    marks.write(wait=False)                     # what was owed goes with the next
    assert s.snapshot().local == {"1", "2", "4", "5"}


def test_never_read_is_not_empty():
    s = store("never")
    s.set_steam("123", True)
    assert s.snapshot().steam is None and s.snapshot().value(WORKSHOP) is None
    before = time.time()
    time.sleep(0.05)
    started = time.time()
    s.replace_steam([], started)
    seen = s.snapshot()
    assert seen.steam == frozenset() and seen.value(WORKSHOP) is False
    assert before < seen.read_at == started


def test_an_empty_list_replaces_none_unasked():
    s = store("emptied")
    s.replace_steam(["1"], time.time())
    before = s.snapshot()
    try:
        s.replace_steam([], time.time())
        raise AssertionError("an empty list was taken")
    except OSError as err:
        assert "no favorites" in str(err)
    assert s.snapshot() == before
    s.replace_steam([], time.time(), empty=True)
    assert s.snapshot().steam == frozenset()


def test_click_during_read_wins():
    s = store("click")
    s.set_steam("1", True)                      # before the read: the list already knows
    time.sleep(0.05)
    started = time.time()
    s.set_steam("2", True)
    s.set_steam("3", False)
    s.replace_steam(["3", "4"], started)
    assert s.snapshot().steam == {"2", "4"}
    time.sleep(0.05)
    s.replace_steam(["3"], time.time())          # a later read is newer than those clicks
    assert s.snapshot().steam == {"3"}


def test_gone_wins_over_list():
    s = store("gone")
    s.set_gone("123", True)
    assert s.snapshot().value(WORKSHOP) is True  # known even though the list was never read
    s.replace_steam(["123"], time.time())
    s.set_gone("123", False)
    assert s.snapshot().gone == {"123": False} and s.snapshot().value(WORKSHOP) is False


def test_older_read_does_not_replace_a_newer_one():
    s = store("older")
    older = time.time()
    time.sleep(0.05)
    newer = time.time()
    s.replace_steam(["new"], newer)
    s.set_steam("click", True)
    before = s.snapshot()
    s.replace_steam(["old"], older)
    conn = sqlite3.connect(s.path)
    clicks = conn.execute("SELECT id FROM clicks").fetchall()
    conn.close()
    assert s.snapshot() == before and before.steam == {"new", "click"} and clicks == [("click",)]
    s.replace_steam(["future"], time.time() + 1000)     # the clock was set back since
    s.replace_steam(["now"], time.time())
    assert "now" in s.snapshot().steam and "future" not in s.snapshot().steam


def test_accepted_click_ends_gone():
    s = store("back")
    s.set_gone("123", True)
    s.set_steam("123", False)
    assert s.snapshot().gone == {} and s.snapshot().value(WORKSHOP) is not True
    s.replace_steam([], time.time())
    assert s.snapshot().value(WORKSHOP) is False


def test_unreadable_file_is_kept():
    garbage, newer = store("garbage"), store("newer")
    garbage.path.parent.mkdir()
    garbage.path.write_bytes(b"not a database " * 100)
    newer.set_local("a", True)
    conn = sqlite3.connect(newer.path)
    conn.execute("PRAGMA user_version = 2")
    conn.close()
    for s in (garbage, newer):
        before = s.path.read_bytes()
        seen = s.snapshot()
        assert seen.problem and seen.steam is None and not seen.local
        assert seen.value(COPY) is None and seen.value(WORKSHOP) is None
        assert seen.is_local("a") is False
        for write in (lambda: s.set_local("b", True), lambda: s.set_steam("1", True),
                      lambda: s.set_gone("1", True), lambda: s.replace_steam(["1"], 0),
                      lambda: s.carry_many({COPY: True}), lambda: s.import_copies(["b"])):
            try:
                write()
                raise AssertionError("an unreadable file was accepted")
            except OSError as err:
                assert "favorites.sqlite" in str(err)
        assert s.path.read_bytes() == before


def test_two_processes_keep_both():
    s = store("two")
    go = TMP / "go"
    code = ("import sys, time; from pathlib import Path\n"
            "from app.engines.favorites import FavoritesStore\n"
            "s, go, tag = FavoritesStore(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]\n"
            "Path(str(go) + tag).touch()\n"
            "while not go.exists(): time.sleep(0.001)\n"
            "for i in range(50): s.set_local(tag + str(i), True)")
    runs = [subprocess.Popen([sys.executable, "-c", code, str(s.path), str(go), tag], cwd=ROOT)
            for tag in ("window", "tray")]
    deadline = time.time() + 60
    while not all(Path(str(go) + tag).exists() for tag in ("window", "tray")):
        assert time.time() < deadline
        time.sleep(0.01)
    go.touch()
    assert [run.wait(60) for run in runs] == [0, 0]
    assert len(s.snapshot().local) == 100


def test_import_once():
    s = store("import")
    assert not s.snapshot().imported
    assert s.import_copies(iter(["A", "b"])) is True
    assert s.snapshot().imported and s.snapshot().local == {"a", "b"}
    s.set_local("a", False)
    assert s.import_copies(["a", "c"]) is False
    assert s.snapshot().local == {"b"}


def test_copies_of_favorites():
    folders = {name: FolderInfo(name, workshop_id=item) for name, item in (
        ("101", ""), ("[Protected] 102", ""), ("renamed", "103"), ("104", "999"),
        ("other", "999"), ("plain", ""), ("[protected]", ""))}
    found = copies_of_favorites(frozenset(("101", "102", "103", "104", "105")), folders)
    # by name, [protected] or not; by project.json; a name counts beside another item's id
    assert sorted(found) == ["101", "104", "[Protected] 102", "renamed"]
    assert copies_of_favorites(frozenset(), folders) == []


for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
shutil.rmtree(TMP)                              # also fails on a connection left open
print("PASS favorites store: local and Workshop marks, clicks during a read, unreadable files")
