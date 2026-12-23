"""Favorite marks for one process: changed at the click, saved by a worker.

The window and the tray have one each, over the file they share
(`engines/favorites.py`). A Workshop wallpaper's mark is changed in Steam, any
other one's in the file; Steam's whole list is read again here too. The file and
Steam are touched on the worker only: what is asked on the GUI thread is answered
from memory. The tray imports this, so it needs QtCore and nothing of the window.
Steam itself is asked by a short-lived process (`engines/steam_child.py`).
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable

from PySide6.QtCore import QObject, QTimer, Signal

from .engines.favorites import Favorites, FavoritesStore, copies_of_favorites, mark_key
from .engines.multipliers import identity
from .engines.steam_child import SteamChild
from .engines.steam_ugc import FavoriteRefused, read_favorites


@dataclass(frozen=True, eq=False)
class _Click:
    """Compared by identity: only the newest click on a wallpaper settles it."""

    key: tuple[str, str]
    folder: str
    on: bool


class FavoritesService(QObject):
    changed = Signal()                  # any mark may be another one now
    mark_changed = Signal(str, str)     # the folder clicked; add, remove or refused
    refused = Signal(str, str)          # the folder clicked, why
    read_failed = Signal(str)           # why Steam's list was not read
    read_done = Signal()                # it was read whole
    copies_marked = Signal(int)         # so many old copies of Steam's favorites got a heart

    # From the worker: the file as last read, the click it settles, what went wrong,
    # which read of Steam's list has ended (0: none).
    _arrived = Signal(object, object, str, int)
    _marked = Signal(int)
    copies_failed = Signal(str)         # why they did not
    _unmarked = Signal(str)

    LINGER = 1.5            # seconds the Steam connection outlives a click
    REFUSED_MS = 5000
    MAX_AGE = 24 * 3600     # Steam's list is read again when older
    RETRY_AFTER = 3600      # after a read that failed
    STOP_GRACE = 1.5        # seconds stop() gives the clicks not saved yet

    def __init__(self, parent: QObject | None = None, *, store: FavoritesStore | None = None,
                 connect: Callable[..., SteamChild] = SteamChild,
                 clock: Callable[[], float] = time.time):
        super().__init__(parent)
        self._store = store or FavoritesStore()
        self._connect, self._clock = connect, clock

        # The GUI thread's.
        self._seen: Favorites | None = None
        self._wanted: dict[tuple[str, str], _Click] = {}        # shown, not saved yet
        self._refused: dict[tuple[str, str], _Click] = {}
        self.reads_ended = 0            # the number of the last read whose end was told

        # Shared, under _wake.
        self._wake = threading.Condition()
        self._clicks: dict[tuple[str, str], _Click] = {}        # the newest for each, not begun
        self._look_asked = True
        self._read_asked: bool | None = None                    # True: forced
        self._reading = False
        self._read_forced = False                               # the read under way was
        self._read_number = 0                                   # of the last read begun
        self._stop_at: float | None = None
        self._copies: list[dict] | None = None                  # folders to look for copies in

        # The worker's.
        self._latest: Favorites | None = None
        self._stamp: tuple[int, int] | None = None
        self._ugc: SteamChild | None = None
        self._paging = False                                    # it is asked for a page now
        self._close_at = 0.0
        self._unanswered: set[tuple[str, str]] = set()          # Steam may have done these
        self._owed: dict[str, tuple[bool, bool]] = {}           # Steam did, the file has not: on, gone
        self._accepted = 0                                      # changes Steam has made for us
        self._failed_at: float | None = None
        self._copies_failed_at: float | None = None

        self._arrived.connect(self._receive)
        self._marked.connect(self.copies_marked)
        self._unmarked.connect(self.copies_failed)
        self._thread = threading.Thread(target=self._work, daemon=True, name="favorites")
        self._thread.start()

    # ----- the GUI thread ---------------------------------------------------

    @property
    def problem(self) -> str:
        """Why the file cannot be read, or ""."""
        return self._seen.problem if self._seen is not None else ""

    @property
    def loaded(self) -> bool:
        """Whether the file has been looked at yet: every mark is unknown before."""
        return self._seen is not None

    @property
    def read_at(self) -> float | None:
        """When Steam's list was last read whole, by this process or the other one."""
        return self._seen.read_at if self._seen is not None else None

    @property
    def copies_pending(self) -> bool:
        """Whether Steam's list names favorites and the copies made before have no hearts
        yet. That is done once, so neither an empty list, true or not, nor a click made
        after one must use it up."""
        seen = self._seen
        return seen is not None and not seen.problem and seen.named and not seen.imported

    def import_copies(self, folders: Iterable[dict]) -> None:
        """Give those copies their hearts, once; `folders` is each root's part of the index."""
        with self._wake:
            self._copies = list(folders)
            self._wake.notify()

    def value(self, folder: str) -> bool | None:
        if self._seen is None:
            return None
        try:
            key = mark_key(folder)
        except ValueError:
            return None
        click = self._wanted.get(key)
        return self._seen.at(key) if click is None else click.on

    def state(self, folder: str) -> str:
        on = self.value(folder)
        if on is None:
            return "unknown"
        key = mark_key(folder)
        # A local change takes milliseconds: a "saving" would only flash.
        prefix = ("refused-" if key in self._refused else
                  "saving-" if key in self._wanted and key[0] == "steam" else "")
        return prefix + ("on" if on else "off")

    def in_steam(self, folder: str) -> bool:
        """Whether its mark is Steam's; the file keeps those of items Steam no longer has."""
        table, item = mark_key(folder)
        return table == "steam" and not (self._seen is not None and item in self._seen.gone)

    def toggle(self, folder: str) -> None:
        on = self.value(folder)
        if on is None or self._stopped():
            return
        key = mark_key(folder)
        if key[0] == "steam" and self._seen.steam is None:
            return
        click = self._wanted[key] = _Click(key, folder, not on)
        self._refused.pop(key, None)
        with self._wake:
            self._clicks[key] = click
            self._wake.notify()
        self.mark_changed.emit(folder, "add" if click.on else "remove")
        self.changed.emit()

    def refresh(self, force: bool = False) -> int:
        """Read Steam's list if it is a day old, or in any case when forced. Returns the
        number of the read that answers: a forced one's end is told once `reads_ended`
        has come to it."""
        with self._wake:
            if self._reading:
                self._read_forced = self._read_forced or force
                return self._read_number
            self._read_asked = force or bool(self._read_asked)
            self._wake.notify()
            return self._read_number + 1

    def poll(self) -> None:
        """Take over what the other process changed."""
        with self._wake:
            self._look_asked = True
            self._wake.notify()

    def stop(self) -> None:
        """Save what was clicked, for as long as STOP_GRACE allows, and end the worker."""
        with self._wake:
            if self._stop_at is None:
                self._stop_at = time.monotonic() + self.STOP_GRACE
            self._wake.notify()
        self._thread.join(2)

    def _receive(self, seen: Favorites, click: _Click | None, reason: str, read: int) -> None:
        if self._stopped():
            return
        before, self._seen = self._seen, seen
        if click is None:
            if read:
                self.reads_ended = read
                if reason:
                    self.read_failed.emit(reason)
                else:
                    self.read_done.emit()
        elif self._wanted.get(click.key) is click:      # else a newer one is on its way
            del self._wanted[click.key]
            if reason:
                self._refused[click.key] = click
                QTimer.singleShot(self.REFUSED_MS, self, lambda: self._forget_refusal(click))
                self.refused.emit(click.folder, reason)
                self.mark_changed.emit(click.folder, "refused")
        if click is not None or seen is not before:
            self.changed.emit()

    def _forget_refusal(self, click: _Click) -> None:
        if self._refused.get(click.key) is click and not self._stopped():
            del self._refused[click.key]
            self.changed.emit()

    # ----- either thread ----------------------------------------------------

    def _stopped(self) -> bool:
        return self._stop_at is not None

    def _out_of_time(self) -> bool:
        return self._stop_at is not None and time.monotonic() > self._stop_at

    def _give_up(self) -> bool:
        """Whether to stop waiting for Steam: a click still has STOP_GRACE, a page has not."""
        return self._stopped() if self._paging else self._out_of_time()

    # ----- the worker -------------------------------------------------------

    def _work(self) -> None:
        try:
            while True:
                self._serve()
                idle = False
                with self._wake:
                    if self._stopped() and not self._clicks:
                        return
                    force, self._read_asked = self._read_asked, None
                    if force is None and not (self._clicks or self._look_asked
                                              or self._copies is not None):
                        idle = not self._wake.wait(
                            None if self._ugc is None else max(0.0, self._close_at - time.monotonic()))
                    copies, self._copies = self._copies, None
                if copies is not None:
                    self._import(copies)
                if force is not None:
                    self._read(force)
                elif idle:
                    self._disconnect()
        finally:
            self._disconnect()

    def _serve(self) -> None:
        """Every click that waits, then a look at the file if one was asked for."""
        while True:
            with self._wake:
                click = self._clicks.pop(next(iter(self._clicks))) if self._clicks else None
                look = click is None and self._look_asked
                if look:
                    self._look_asked = False
            if click is not None:
                self._save(click)
            elif not look:
                return
            elif self._look():
                self._tell()

    def _save(self, click: _Click) -> None:
        reason = ""
        try:
            if click.key[0] == "local":
                self._store.set_local(Path(click.folder).name, click.on)
            else:
                self._look()            # the other process may have changed it since
                if click.on != self._latest.at(click.key) or click.key in self._unanswered:
                    self._change_steam(click)
        except Exception as err:  # noqa: BLE001 — said on the mark; the worker goes on
            reason = str(err) or type(err).__name__
        self._look()
        self._tell(click, reason)

    def _change_steam(self, click: _Click) -> None:
        item, gone = click.key[1], False
        steam = self._steam()
        try:
            steam.set_favorite(item, click.on)
            self._accepted += 1
        except FavoriteRefused as err:
            if not err.gone:
                raise
            gone = True
        except Exception:
            self._unanswered.add(click.key)
            self._disconnect()          # it may be a connection to a Steam that has gone
            raise
        finally:
            self._close_at = time.monotonic() + self.LINGER
        self._unanswered.discard(click.key)
        self._owed[item] = click.on, gone

    def _look(self) -> bool:
        """Write what the file is owed and read it if it changed. True: `_latest` is new."""
        for item, (on, gone) in list(self._owed.items()):
            try:
                (self._store.set_gone if gone else self._store.set_steam)(item, on)
            except OSError:
                break                   # tried again at the next look
            del self._owed[item]
        stamp = self._store.stamp()     # before reading: a change meanwhile is seen next time
        if (self._latest is not None and stamp == self._stamp
                and not self._latest.problem and not self._owed):
            return False
        seen = self._store.snapshot()
        if self._owed:                  # `gone` is asked before Steam's list
            seen = replace(seen, gone=seen.gone | {i: on for i, (on, _) in self._owed.items()})
        self._stamp = stamp
        if seen == self._latest:
            return False
        self._latest = seen
        return True

    def _read(self, force: bool) -> None:
        if self._look():                # the other process may have read it just now
            self._tell()
        started = self._clock()
        fresh = (_within(self._latest.read_at, started, self.MAX_AGE)
                 or _within(self._failed_at, started, self.RETRY_AFTER))
        with self._wake:
            if fresh and not (force or self._read_asked):
                return
            self._read_forced = force or bool(self._read_asked)
            self._read_asked = None     # one forced meanwhile is this one
            self._reading = True
            self._read_number += 1
        reason = ""
        try:
            if self._latest.problem:
                raise OSError(self._latest.problem)     # there is nowhere to keep the list
            ids = read_favorites(connect=self._for_pages, between=self._serve_between,
                                 cancelled=self._stopped)
            self._store.replace_steam(ids, started, empty=self._read_forced)
            self._failed_at = None
        except Exception as err:  # noqa: BLE001 — the old list stays, and the pages say why
            self._failed_at = self._clock()
            reason = str(err) or type(err).__name__
        self._disconnect()
        with self._wake:
            self._reading = False
        self._look()
        self._tell(reason=reason, read=self._read_number)

    def _import(self, roots: list[dict]) -> None:
        if self._look():
            self._tell()
        seen = self._latest
        if (seen.problem or not seen.named or seen.imported
                or _within(self._copies_failed_at, self._clock(), self.RETRY_AFTER)):
            return
        names = {identity(name) for folders in roots
                 for name in copies_of_favorites(seen.steam, folders)}
        try:
            done = self._store.import_copies(names)
        except OSError as err:          # still pending, so asked for again, but not at once
            self._copies_failed_at = self._clock()
            if not self._stopped():
                self._unmarked.emit(str(err))
            return
        if self._look():
            self._tell()
        if done and names and not self._stopped():
            self._marked.emit(len(names))

    def _serve_between(self) -> int:
        before = self._accepted
        self._serve()
        return self._accepted - before

    def _steam(self) -> SteamChild:
        if self._ugc is None:
            self._ugc = self._connect(cancelled=self._give_up).connect()
        return self._ugc

    @contextmanager
    def _for_pages(self):
        """A read's connection is kept from group to group, and by the clicks between them."""
        self._paging = True
        try:
            yield self._steam()
        finally:
            self._paging = False

    def _disconnect(self) -> None:
        if self._ugc is not None:
            self._ugc.close()
            self._ugc = None

    def _tell(self, click: _Click | None = None, reason: str = "", read: int = 0) -> None:
        if self._stopped():
            return
        try:
            self._arrived.emit(self._latest, click, reason, read)
        except RuntimeError:
            pass                        # the window went while the worker was busy


def _within(at: float | None, now: float, seconds: float) -> bool:
    """Less than ``seconds`` ago. A time in the future means the clock was set back."""
    return at is not None and 0 <= now - at < seconds
