"""The favorites service: clicks, Steam's list and other processes' changes. Fake Steam, real store."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp(prefix="favorites_service_test_"))
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir()
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import app.favorites_service as module                                   # noqa: E402

HEAVY = [m for m in sys.modules if m.startswith(("app.ui", "app.pages", "PySide6.QtGui",
                                                 "PySide6.QtWidgets"))]

from PySide6.QtCore import QCoreApplication                              # noqa: E402

from app.engines.favorites import FavoritesStore                         # noqa: E402
from app.engines.library_index import FolderInfo                         # noqa: E402
from app.engines.steam_ugc import PAGE_SIZE, FavoriteRefused, UgcError   # noqa: E402

qt = QCoreApplication([])
FavoritesService = module.FavoritesService
WORKSHOP = "X:/steam/steamapps/workshop/content/431960/"
ONE = WORKSHOP + "1"


def wait_for(condition, seconds=10.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        qt.processEvents()
        time.sleep(0.002)


class Steam:
    """The account, and the connections to it: one at a time, as the real ones are."""

    def __init__(self, favorites=()):
        self.favorites = set(favorites)
        self.log: list = []              # ("page", n) and (id, on), in the order they came
        self.connects = 0
        self.open = False
        self.go = threading.Event()      # cleared: Steam does not answer
        self.go.set()
        self.waiting = threading.Event()
        self.error: Exception | None = None      # the answer to every change
        self.down = ""                   # why there is no connection
        self.on_page = lambda page: None

    def __call__(self, *, cancelled):
        return Connection(self, cancelled)

    def writes(self):
        return [entry for entry in self.log if entry[0] != "page"]


class Connection:
    def __init__(self, steam, cancelled):
        self.steam, self.cancelled = steam, cancelled

    def connect(self):
        while self.steam.open:
            self._pause()
        if self.cancelled():
            raise InterruptedError("stopped")
        self.steam.connects += 1
        if self.steam.down:
            raise UgcError(self.steam.down)
        self.steam.open = True
        return self

    __enter__ = connect

    def close(self):
        self.steam.open = False

    def __exit__(self, *_exc):
        self.close()

    def _pause(self):
        if self.cancelled():
            raise InterruptedError("stopped")
        time.sleep(0.002)

    def _answer(self):
        while not self.steam.go.is_set():
            self.steam.waiting.set()
            self._pause()
        self.steam.waiting.clear()

    def set_favorite(self, item, on):
        self.steam.log.append((item, on))
        self._answer()
        if self.steam.error is not None:
            raise self.steam.error
        (self.steam.favorites.add if on else self.steam.favorites.discard)(item)

    def favorites_page(self, page):
        self.steam.log.append(("page", page))
        self.steam.on_page(page)
        self._answer()
        ids = sorted(self.steam.favorites, key=int)
        return ids[(page - 1) * PAGE_SIZE:page * PAGE_SIZE], len(ids)


class Case:
    """A service on a store of its own, with everything it said."""

    def __init__(self, tag, steam=None, listed=(), known=True):
        self.steam = steam or Steam(listed)
        self.store = FavoritesStore(TMP / tag / "favorites.sqlite")
        if known:
            self.store.replace_steam(listed, time.time())
        self.ahead = 0.0
        self.said: list = []
        self.reads: list = []
        self.shown: list = []           # the value of folder 1 each time a page would repaint
        self.service = s = FavoritesService(store=self.store, connect=self.steam,
                                            clock=lambda: time.time() + self.ahead)
        s.mark_changed.connect(lambda folder, how: self.said.append((folder, how)))
        s.refused.connect(lambda folder, reason: self.said.append(("refused", folder, reason)))
        s.read_failed.connect(lambda reason: self.said.append(("read failed", reason)))
        s.read_done.connect(lambda: self.reads.append(s.value(ONE)))
        s.changed.connect(lambda: self.shown.append(s.value(ONE)))

    def __enter__(self):
        assert self.service.problem == "" and self.service.state(ONE) == "unknown" and self.service.value("X:/a") is None
        wait_for(lambda: self.shown)
        self.shown.clear()
        return self

    def __exit__(self, *_exc):
        self.steam.go.set()
        self.service.stop()
        assert not self.service._thread.is_alive()

    def settle(self):
        """Until the worker has done all it was asked and what it said has arrived."""
        look = self.service._look
        for _ in range(2):              # the second look starts after the first one was told
            looked = threading.Event()
            with patch.object(self.service, "_look", lambda: (looked.set(), look())[1]):
                self.service.poll()
                wait_for(looked.is_set)
        wait_for(lambda: not self.service._wanted)
        qt.processEvents()


def test_the_tray_stays_light():
    assert HEAVY == []


def test_value_changes_at_once():
    with Case("once") as c:
        c.steam.go.clear()
        assert c.service.state(ONE) == "off"
        c.service.toggle(ONE)
        assert c.service.value(ONE) is True and c.service.state(ONE) == "saving-on"
        assert c.said == [(ONE, "add")] and c.shown == [True]
        c.steam.go.set()
        wait_for(lambda: c.service.state(ONE) == "on")
        assert c.steam.favorites == {"1"} and c.store.snapshot().value(ONE) is True
        c.service.toggle(ONE)
        assert c.service.state(ONE) == "saving-off" and c.said[-1] == (ONE, "remove")
        wait_for(lambda: c.service.state(ONE) == "off")
        assert c.steam.connects == 1, "the connection is kept a moment"
        with patch.object(FavoritesService, "LINGER", 0.05):
            c.service.toggle(ONE)
            wait_for(lambda: c.service.state(ONE) == "on")
            wait_for(lambda: not c.steam.open)


def test_refusal_goes_back_and_says_why():
    with Case("refused", listed=["1"]) as c, patch.object(FavoritesService, "REFUSED_MS", 60):
        c.steam.error = FavoriteRefused("1", 10)
        c.service.toggle(ONE)
        assert c.service.value(ONE) is False
        wait_for(lambda: c.service.state(ONE) == "refused-on")
        assert c.service.value(ONE) is True
        wait_for(lambda: c.service.state(ONE) == "on")
        assert c.said == [(ONE, "remove"), ("refused", ONE, str(c.steam.error)), (ONE, "refused")]
        assert c.shown[-1] is True and c.store.snapshot().value(ONE) is True
        c.steam.error, c.steam.down = None, "Steam is not running"
        wait_for(lambda: not c.steam.open)
        c.service.toggle(ONE)
        wait_for(lambda: c.said[-1] == (ONE, "refused"))
        assert c.said[-2] == ("refused", ONE, "Steam is not running")


def test_fast_clicks_last_wins():
    for clicks, writes in ((5, [("1", True)]), (4, [("1", True), ("1", False)])):
        with Case(f"fast{clicks}") as c:
            c.steam.go.clear()
            c.service.toggle(ONE)
            wait_for(c.steam.waiting.is_set)
            for _ in range(clicks - 1):
                c.service.toggle(ONE)
            wanted = clicks % 2 == 1
            assert c.service.value(ONE) is wanted
            c.shown.clear()
            c.steam.go.set()
            wait_for(lambda: not c.service.state(ONE).startswith("saving"))
            assert c.service.value(ONE) is wanted and set(c.shown) == {wanted}
            assert c.store.snapshot().value(ONE) is wanted
            assert ("1" in c.steam.favorites) is wanted
            assert c.steam.writes() == writes, "nothing is sent that Steam already has"


def test_a_newer_click_outlives_an_older_refusal():
    with Case("older") as c:
        c.steam.go.clear()
        c.steam.error = FavoriteRefused("1", 10)
        c.service.toggle(ONE)
        wait_for(c.steam.waiting.is_set)
        c.service.toggle(ONE)
        c.steam.go.set()
        wait_for(lambda: c.service.state(ONE) == "off")
        assert c.said == [(ONE, "add"), (ONE, "remove")] and c.steam.writes() == [("1", True)]


def test_no_answer_may_have_been_a_yes():
    with Case("noanswer") as c:
        c.steam.go.clear()
        c.steam.error = UgcError("Steam did not answer in time")
        c.service.toggle(ONE)
        wait_for(c.steam.waiting.is_set)
        c.service.toggle(ONE)
        c.steam.go.set()
        wait_for(lambda: not c.service.state(ONE).startswith("saving"))
        assert c.steam.writes() == [("1", True), ("1", False)]


def test_click_during_a_read():
    many = [str(n) for n in range(100, 1300)]           # 24 pages: three groups
    with Case("during", listed=many, known=False) as c:
        c.service.toggle(ONE)
        assert c.said == [] and c.service.state(ONE) == "unknown", "ignored: the list was never read"
        c.store.replace_steam(many, time.time())
        c.service.poll()
        wait_for(lambda: c.service.state(ONE) == "off")
        c.steam.go.clear()
        c.service.refresh(force=True)
        wait_for(c.steam.waiting.is_set)
        c.service.refresh(force=True)                   # one is running: does nothing
        c.service.toggle(ONE)
        c.service.toggle("X:/reserve/a")
        c.steam.go.set()
        wait_for(lambda: c.service.state(ONE) == "on" and not c.service._reading)
        c.settle()
        pages = [("page", n) for n in range(26)]
        assert c.steam.log == [*pages[1:11], ("1", True), *pages[10:21], *pages[20:26]]
        assert c.steam.connects == 1 and not c.steam.open, "one process for the whole read and its clicks"
        assert c.said == [(ONE, "add"), ("X:/reserve/a", "add")]
        assert c.store.snapshot().steam == {*many, "1"} and c.service.value(ONE) is True
        assert c.service.value("X:/reserve/a") is True


def test_removals_during_a_read():
    many = [str(n) for n in range(1, 1201)]
    with Case("removals", listed=many) as c:
        c.steam.go.clear()
        c.service.refresh(force=True)
        wait_for(c.steam.waiting.is_set)
        for item in ("1", "2", "1200"):                 # two on a page already read, one not
            c.service.toggle(WORKSHOP + item)
        c.steam.go.set()
        wait_for(lambda: not c.service._wanted and not c.service._reading)
        c.settle()
        assert c.steam.log.count(("page", 1)) == 1 and len(c.said) == 3
        assert c.store.snapshot().steam == c.steam.favorites == set(many) - {"1", "2", "1200"}


def test_click_against_an_old_cache():
    many = [str(n) for n in range(100, 1300)]
    with Case("oldcache", listed=many) as c:
        c.steam.go.clear()
        c.service.refresh(force=True)
        wait_for(c.steam.waiting.is_set)
        c.steam.favorites.add("1")                      # by the other process, not seen here yet
        FavoritesStore(c.store.path).set_steam("1", True)
        c.service.toggle(ONE)
        c.service.toggle(ONE)
        c.steam.go.set()
        wait_for(lambda: c.service.state(ONE) == "off" and not c.service._reading)
        c.settle()
        assert c.steam.writes() == [("1", False)] and "1" not in c.steam.favorites
        assert c.service.value(ONE) is False and c.store.snapshot().value(ONE) is False


def test_a_read_while_a_click_holds_the_connection():
    with Case("held", listed=["2"]) as c:
        c.service.toggle(ONE)
        wait_for(lambda: c.service.state(ONE) == "on")
        assert c.steam.open
        c.service.refresh(force=True)
        wait_for(lambda: ("page", 1) in c.steam.log and not c.service._reading)
        c.settle()
        assert not c.steam.open and c.steam.connects == 1 and c.said == [(ONE, "add")]
        assert c.store.snapshot().steam == {"1", "2"}


def test_click_as_a_read_ends():
    with Case("ends", listed=["2"]) as c:
        c.steam.go.clear()
        c.service.refresh(force=True)
        wait_for(c.steam.waiting.is_set)
        c.service.toggle(ONE)
        c.steam.go.set()
        wait_for(lambda: c.service.state(ONE) == "on")
        assert set(c.shown) == {True} and c.store.snapshot().steam == {"1", "2"}


def test_local_click_never_connects():
    with Case("local", known=False) as c:
        c.service.toggle("X:/reserve/[protected] A")
        assert c.service.state("X:/reserve/[protected] A") == "on"
        assert c.service.state("X:/myprojects/a") == "on", "one identity, one favorite"
        assert c.said == [("X:/reserve/[protected] A", "add")]
        c.settle()
        assert c.store.snapshot().is_local("a") and c.steam.connects == 0
        with patch.object(c.store, "set_local", side_effect=OSError("disk full")):
            c.service.toggle("X:/myprojects/a")
            assert c.service.state("X:/myprojects/a") == "off"
            wait_for(lambda: c.service.state("X:/myprojects/a") == "refused-on")
        assert c.said[-2:] == [("refused", "X:/myprojects/a", "disk full"),
                               ("X:/myprojects/a", "refused")]
        assert c.service.state("") == "unknown"
        c.service.toggle("")


def test_gone_is_kept_locally():
    with Case("gone") as c:
        c.steam.error = FavoriteRefused("1", 9)
        c.service.toggle(ONE)
        wait_for(lambda: c.service.state(ONE) == "on")
        assert c.store.snapshot().gone == {"1": True} and c.said == [(ONE, "add")]


def test_steam_said_yes_but_the_file_did_not():
    with Case("owed") as c:
        with patch.object(c.store, "set_steam", side_effect=OSError("busy")):
            c.service.toggle(ONE)
            wait_for(lambda: c.service.state(ONE) == "on")
            c.settle()
            assert c.service.state(ONE) == "on" and c.said == [(ONE, "add")]
        assert c.store.snapshot().value(ONE) is False
        c.settle()
        assert c.service.state(ONE) == "on" and c.store.snapshot().value(ONE) is True


def test_other_process_change_is_seen():
    with Case("other", listed=["2"]) as c:
        other = FavoritesStore(c.store.path)
        c.settle()
        assert c.shown == [], "nothing changed, nothing to paint"
        other.set_steam("1", True)
        other.set_local("a", True)
        c.service.poll()
        wait_for(lambda: c.service.value(ONE) is True)
        assert c.service.value("X:/reserve/a") is True and c.said == []

        c.steam.go.clear()
        c.service.toggle(ONE)
        wait_for(c.steam.waiting.is_set)
        c.shown.clear()
        other.set_steam("1", False)
        other.set_steam("1", True)
        c.service.poll()
        c.steam.go.set()
        wait_for(lambda: c.service.state(ONE) == "off")
        assert set(c.shown) == {False} and c.store.snapshot().value(ONE) is False


def test_an_unreadable_file_is_unknown_until_it_reads():
    with Case("unreadable", listed=["1"]) as c:
        assert c.service.problem == ""
        kept = c.store.path.read_bytes()
        c.store.path.write_bytes(b"not a database at all" * 100)
        c.service.poll()
        wait_for(lambda: c.service.state(ONE) == "unknown")
        c.service.toggle("X:/reserve/a")
        assert c.said == [] and "favorites.sqlite" in c.service.problem and c.shown
        c.service.refresh()
        wait_for(lambda: c.said)
        assert c.said == [("read failed", c.service.problem)] and c.steam.connects == 0
        c.store.path.write_bytes(kept)
        c.service.poll()
        wait_for(lambda: c.service.state(ONE) == "on")
        assert c.service.problem == ""


def test_failed_read_keeps_the_list():
    with Case("failed", listed=["1"]) as c:
        c.service.refresh()
        c.settle()
        assert c.steam.connects == 0 and c.reads == [], "read less than a day ago"
        c.steam.down = "Steam is not running"
        c.ahead = 25 * 3600
        c.service.refresh()
        wait_for(lambda: c.said)
        c.service.refresh()
        c.settle()
        assert c.said == [("read failed", "Steam is not running")] and c.steam.connects == 1
        assert c.reads == []
        assert c.service.value(ONE) is True and c.store.snapshot().steam == {"1"}
        c.service.refresh(force=True)
        wait_for(lambda: len(c.said) == 2)
        c.ahead += 3601
        c.steam.down, c.steam.favorites = "", {"3"}
        c.service.refresh()
        wait_for(lambda: c.service.value(ONE) is False)
        assert c.store.snapshot().steam == {"3"} and len(c.said) == 2
        assert c.reads == [False], "said once, with the new list in place"


def test_an_empty_answer_is_taken_only_when_asked_for():
    for joined in (False, True):
        with Case(f"empty{joined}", listed=["1"]) as c:
            c.steam.favorites.clear()
            c.ahead = 25 * 3600
            c.service.refresh()
            wait_for(lambda: c.said)
            assert c.said[0][0] == "read failed" and "no favorites" in c.said[0][1] and c.reads == []
            assert c.service.value(ONE) is True and c.store.snapshot().steam == {"1"}
            c.service.refresh()
            c.settle()
            assert c.steam.connects == 1, "a failed read: not at once again"
            if joined:                              # Refresh, pressed while an unforced read runs
                c.ahead += 3601
                c.steam.go.clear()
                c.service.refresh()
                wait_for(c.steam.waiting.is_set)
            c.service.refresh(force=True)
            c.steam.go.set()
            wait_for(lambda: c.reads)
            assert c.store.snapshot().steam == frozenset() and c.service.value(ONE) is False and len(c.said) == 1


def test_an_account_without_favorites_is_read_too():
    with Case("none", known=False) as c:
        c.service.refresh()
        wait_for(lambda: c.reads)
        assert c.store.snapshot().steam == frozenset() and c.service.state(ONE) == "off" and c.said == []

        # but it is no list to mark the old copies by, once and for ever
        assert not c.service.copies_pending
        c.service.import_copies([{"1": FolderInfo("1")}])
        c.service.toggle("X:/reserve/z")            # served after it
        wait_for(lambda: c.store.snapshot().is_local("z"))
        assert not c.store.snapshot().imported
        c.steam.favorites.add("1")
        c.service.refresh(force=True)
        wait_for(lambda: c.service.copies_pending)
        c.service.import_copies([{"1": FolderInfo("1")}])
        wait_for(lambda: not c.service.copies_pending)
        assert c.store.snapshot().is_local("1")


def test_a_click_after_an_empty_answer_is_no_list_either():
    with Case("clicked", known=False) as c:
        marked: list = []
        c.service.copies_marked.connect(marked.append)
        roots = [{"1": FolderInfo("1"), "2": FolderInfo("2")}]
        c.service.refresh()
        wait_for(lambda: c.reads)
        c.service.toggle(ONE)
        wait_for(lambda: c.service.state(ONE) == "on")
        assert c.store.snapshot().steam == {"1"} and not c.service.copies_pending
        c.service.import_copies(roots)
        c.service.toggle("X:/reserve/z")            # served after it
        wait_for(lambda: c.store.snapshot().is_local("z"))
        assert not c.store.snapshot().imported and not c.store.snapshot().is_local("1")
        c.steam.favorites.add("2")                  # Steam names all of them this time
        c.service.refresh(force=True)
        wait_for(lambda: c.service.copies_pending)
        c.service.import_copies(roots)
        c.service.import_copies(roots)
        wait_for(lambda: marked)
        c.settle()
        assert marked == [2] and c.store.snapshot().local == {"1", "2", "z"} and not c.service.copies_pending


def test_a_forced_read_is_not_lost_in_one_that_will_not_be_made():
    """A page may wait for the end of the read it forced."""
    with Case("forced", listed=["1"]) as c:
        look, asked = c.service._look, []
        def slow():
            if c.service._read_asked is None and not asked and threading.current_thread() is c.service._thread:
                asked.append(True)
                c.service.refresh(force=True)       # between the ask below and its "read a moment ago"
            return look()
        with patch.object(c.service, "_look", slow):
            c.service.refresh()
            wait_for(lambda: c.reads)
        assert asked and c.steam.connects == 1


def test_a_read_says_which_request_it_answers():
    with Case("numbers", listed=["1"]) as c:
        c.steam.go.clear()
        first = c.service.refresh(force=True)
        wait_for(c.steam.waiting.is_set)
        assert c.service.refresh(force=True) == first, "it joins the read under way"
        c.steam.go.set()
        wait_for(lambda: not c.service._reading)
        second = c.service.refresh(force=True)      # the first one's end has not been told yet
        ended = []
        c.service.read_done.connect(lambda: ended.append(c.service.reads_ended))
        wait_for(lambda: len(ended) == 2)
        assert ended == [first, second] and second == first + 1


def test_in_steam():
    with Case("insteam") as c:
        assert c.service.in_steam(ONE) and not c.service.in_steam("X:/reserve/1")
        c.steam.error = FavoriteRefused("1", 9)
        c.service.toggle(ONE)
        wait_for(lambda: not c.service.in_steam(ONE))
        assert c.service.value(ONE) is True


def test_the_list_is_dated_before_its_first_page():
    with Case("dated", listed=["1"]) as c:
        asked = []
        c.steam.on_page = lambda page: (time.sleep(0.02), asked.append(time.time()))
        c.service.refresh(force=True)
        wait_for(lambda: asked and not c.service._reading)
        assert c.store.snapshot().read_at <= asked[0] - 0.02


def test_stop_leaves_no_thread():
    before = threading.active_count()
    with Case("stopread", listed=["1"]) as c:
        c.steam.go.clear()
        c.service.refresh(force=True)
        wait_for(c.steam.waiting.is_set)
        c.shown.clear()
        began = time.monotonic()
        c.service.stop()
        assert time.monotonic() - began < 2.2 and not c.service._thread.is_alive()
        c.service.stop()                                # twice is harmless
        c.service.toggle(ONE)
        c.service.poll()
        qt.processEvents()
        assert c.said == [] and c.shown == [] and not c.steam.open
    with Case("stopclick") as c:
        c.steam.go.clear()                              # Steam never answers this click
        c.service.toggle(ONE)
        wait_for(c.steam.waiting.is_set)
        c.said.clear()
        c.shown.clear()
        began = time.monotonic()
        c.service.stop()
        assert time.monotonic() - began < 2.2 and not c.service._thread.is_alive()
        qt.processEvents()
        assert c.said == [] and c.shown == [] and not c.steam.open
    assert threading.active_count() == before


def test_stop_saves_what_was_clicked():
    with Case("stopsaves") as c:
        c.service.toggle(ONE)
        c.service.toggle("X:/reserve/a")
        c.service.stop()
        seen = c.store.snapshot()
        assert seen.value(ONE) is True and seen.is_local("a") and c.steam.favorites == {"1"}


def test_copies_are_marked_once():
    with Case("copies", listed=("1", "2", "3")) as c:
        marked: list = []
        c.service.copies_marked.connect(marked.append)
        roots = [{n: FolderInfo(n) for n in ("1", "[protected] 2", "a")},
                 {"2": FolderInfo("2"), "b": FolderInfo("b", workshop_id="3")}]
        assert c.service.copies_pending
        c.service.import_copies(roots)
        c.service.import_copies(roots)          # asked twice before the first is done
        wait_for(lambda: marked)
        assert marked == [3], "1, 2 and b; 2 is one mark in both folders"
        assert not c.service.copies_pending and c.service.value("X:/reserve/b") is True
        c.service.toggle("X:/reserve/b")
        c.service.import_copies(roots)
        wait_for(lambda: not c.store.snapshot().is_local("b"))
        c.service.stop()
        qt.processEvents()
        assert marked == [3] and not c.store.snapshot().is_local("b")


def test_no_copies_is_done_too():
    with Case("nocopies", listed=("1",)) as c:
        marked: list = []
        c.service.copies_marked.connect(marked.append)
        c.service.import_copies([{"a": FolderInfo("a")}])
        wait_for(lambda: not c.service.copies_pending)
        assert marked == [] and c.store.snapshot().imported


def test_copies_wait_for_a_whole_read():
    steam = Steam(("1",))
    steam.down = "Steam is not running"
    with Case("unread", steam=steam, known=False) as c:
        assert not c.service.copies_pending
        c.service.refresh(force=True)
        wait_for(lambda: ("read failed", "Steam is not running") in c.said)
        assert not c.service.copies_pending
        c.service.import_copies([{"1": FolderInfo("1")}])
        c.service.toggle("X:/reserve/z")        # served after it
        wait_for(lambda: c.store.snapshot().is_local("z"))
        assert not c.store.snapshot().imported and not c.store.snapshot().is_local("1")
        steam.down = ""
        c.service.refresh(force=True)
        wait_for(lambda: c.service.copies_pending)


def test_a_failed_mark_of_copies_waits_and_says_so():
    with Case("copiesfail", listed=("1",)) as c:
        marked, failed, tried = [], [], []
        c.service.copies_marked.connect(marked.append)
        c.service.copies_failed.connect(failed.append)
        real = c.store.import_copies

        def broken(names):
            tried.append(1)
            raise OSError("favorites.sqlite could not be used: locked")
        c.store.import_copies = broken
        roots = [{"1": FolderInfo("1")}]

        def ask(name):
            c.service.import_copies(roots)
            c.service.toggle("X:/reserve/" + name)      # served after it
            wait_for(lambda: c.store.snapshot().is_local(name))
            qt.processEvents()

        ask("a")
        wait_for(lambda: failed)
        ask("b")
        assert len(tried) == 1 and failed == ["favorites.sqlite could not be used: locked"]
        c.store.import_copies = real
        c.ahead = module.FavoritesService.RETRY_AFTER + 1
        ask("c")
        wait_for(lambda: marked)
        assert marked == [1]


if __name__ == "__main__":
    try:
        for name, test in list(globals().items()):
            if name.startswith("test_"):
                test()
                print("PASS", name)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
