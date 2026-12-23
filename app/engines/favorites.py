"""Which wallpapers are favorites, in one file the window and the tray share.

A folder in Steam's Workshop folder has Steam's favorite, cached here; every
other folder has a local value of its own, keyed by folder identity. A Workshop
folder and its copy usually have the same name, so the two never share a table.
"""
from __future__ import annotations

import os
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

from ..settings import app_data_dir
from .multipliers import identity
from .wallpaper_delete import workshop_id

if TYPE_CHECKING:                               # the index brings Qt, which this does without
    from .library_index import FolderInfo

DB_NAME = "favorites.sqlite"
SCHEMA_VERSION = 1
NOT_CARRIED = "its favorite was not carried over"
OLD_MARK = "it may show an old favorite mark, left under its name"

_SCHEMA = (
    "CREATE TABLE local (name TEXT PRIMARY KEY)",
    "CREATE TABLE steam (id TEXT PRIMARY KEY)",
    "CREATE TABLE gone (id TEXT PRIMARY KEY, favorite INTEGER NOT NULL)",
    "CREATE TABLE clicks (id TEXT PRIMARY KEY, favorite INTEGER NOT NULL, at REAL NOT NULL)",
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)",
)


@lru_cache(maxsize=1 << 17)              # a page asks for 38 000 folders at a time
def mark_key(folder: str | os.PathLike) -> tuple[str, str]:
    """The table and the key a folder's mark is kept under. ValueError: no wallpaper's folder."""
    item = workshop_id(folder)
    return ("steam", item) if item else ("local", identity(Path(folder).name))


@dataclass(frozen=True)
class Favorites:
    """The file as it was read."""

    local: frozenset[str] = frozenset()
    steam: frozenset[str] | None = None          # None: Steam's list was never read whole
    gone: dict[str, bool] = field(default_factory=dict)  # items Steam no longer has
    read_at: float | None = None
    problem: str = ""
    imported: bool = False      # the copies made before there were marks have theirs
    named: bool = False         # Steam's list itself named something, not only our later clicks

    def value(self, folder: str | os.PathLike) -> bool | None:
        return self.at(mark_key(folder))

    def at(self, key: tuple[str, str]) -> bool | None:
        if self.problem:
            return None                          # "not known" must not pass for "not a favorite"
        table, item = key
        if table == "local":
            return item in self.local
        if item in self.gone:
            return self.gone[item]
        return None if self.steam is None else item in self.steam

    def is_local(self, name: str) -> bool:
        return identity(name) in self.local


def copies_of_favorites(steam: frozenset[str], folders: dict[str, FolderInfo]) -> list[str]:
    """The names in `folders` that are, or whose project.json names, an item in `steam`."""
    found = []
    for name, info in folders.items():
        try:
            if identity(name) in steam or info.workshop_id in steam:
                found.append(name)
        except ValueError:
            pass                                # no wallpaper's folder
    return found


class Kept(str):
    """Where a copy of a wallpaper is now; `note` says what is wrong with its favorite."""

    note = ""


class FavoritesStore:
    wait = 10.0         # seconds another process may keep the file

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path is not None else app_data_dir() / DB_NAME

    @contextmanager
    def _transaction(self, begin: str = "BEGIN IMMEDIATE", wait: bool = True):
        """One transaction on a connection of its own, closed afterwards: an open
        handle would block the update backup. Every failure is an OSError."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.path, timeout=self.wait if wait else 0, isolation_level=None)
            try:
                conn.execute(begin)
                version = conn.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    # a new file: the write lock first, so two processes do not both create it
                    conn.execute("COMMIT")
                    conn.execute("BEGIN IMMEDIATE")
                    version = conn.execute("PRAGMA user_version").fetchone()[0]
                if version > SCHEMA_VERSION:
                    raise sqlite3.DatabaseError("it was made by a newer version of the toolkit")
                if version == 0:
                    for table in _SCHEMA:
                        conn.execute(table)
                    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                yield conn
                conn.execute("COMMIT")
            finally:
                conn.close()                     # rolls back what was not committed
        except sqlite3.Error as err:
            raise OSError(f"{self.path.name} could not be used: {err}") from err

    def snapshot(self, wait: bool = True) -> Favorites:
        if not self.path.exists():
            return Favorites()
        try:
            # deferred: a reader takes no write lock, and sees all tables at one moment
            with self._transaction("BEGIN", wait) as conn:
                read_at = _meta(conn, "read_at")
                return Favorites(
                    local=frozenset(r[0] for r in conn.execute("SELECT name FROM local")),
                    steam=None if read_at is None else
                    frozenset(r[0] for r in conn.execute("SELECT id FROM steam")),
                    gone={i: bool(on) for i, on in conn.execute("SELECT id, favorite FROM gone")},
                    read_at=None if read_at is None else float(read_at),
                    imported=_meta(conn, "imported") is not None,
                    named=bool(conn.execute("SELECT EXISTS(SELECT 1 FROM steam WHERE id NOT IN "
                                            "(SELECT id FROM clicks))").fetchone()[0]))
        except (OSError, ValueError) as err:
            return Favorites(problem=str(err))

    def stamp(self) -> tuple[int, int]:
        """Changes when the file does, so the other process's writes are noticed."""
        try:
            stat = self.path.stat()
        except OSError:
            return 0, 0
        return stat.st_mtime_ns, stat.st_size

    def set_local(self, name: str, on: bool) -> None:
        key = identity(name)
        with self._transaction() as conn:
            _mark(conn, "local", key, on)

    def set_steam(self, item_id: str, on: bool) -> None:
        with self._transaction() as conn:
            _mark(conn, "steam", item_id, on)
            conn.execute("DELETE FROM gone WHERE id = ?", (item_id,))  # Steam has it again
            conn.execute("INSERT OR REPLACE INTO clicks VALUES (?, ?, ?)",
                         (item_id, on, time.time()))

    def set_gone(self, item_id: str, on: bool) -> None:
        with self._transaction() as conn:
            conn.execute("INSERT OR REPLACE INTO gone VALUES (?, ?)", (item_id, on))

    def replace_steam(self, ids: Iterable[str], started: float, empty: bool = False) -> None:
        """A whole read of Steam's list, begun at ``started``: clicks made since then win.
        No ids at all replace a list that has some only if ``empty`` may be the truth."""
        ids = list(ids)
        with self._transaction() as conn:
            read_at = _meta(conn, "read_at")
            # a newer read is already stored; one dated in the future means the clock was set back
            if read_at is not None and started < float(read_at) <= time.time():
                return
            if not (ids or empty):
                known = conn.execute("SELECT count(*) FROM steam").fetchone()[0]
                if read_at is not None and known:
                    raise OSError(f"Steam named no favorites, but {known} were known. "
                                  "Refresh reads them again and takes its answer")
            conn.execute("DELETE FROM clicks WHERE at < ?", (started,))
            conn.execute("DELETE FROM steam")
            conn.executemany("INSERT OR IGNORE INTO steam VALUES (?)", ((i,) for i in ids))
            for item_id, on in conn.execute("SELECT id, favorite FROM clicks").fetchall():
                _mark(conn, "steam", item_id, on)
            conn.execute("INSERT OR REPLACE INTO meta VALUES ('read_at', ?)", (repr(started),))

    def carry_many(self, marks: dict[str | os.PathLike, bool], wait: bool = True) -> None:
        """Give each new copy its original's value, replacing an old one under its name:
        all of them or none."""
        keys = {identity(Path(target).name): on for target, on in marks.items()}
        with self._transaction(wait=wait) as conn:
            for key, on in keys.items():
                _mark(conn, "local", key, on)

    def import_copies(self, names: Iterable[str]) -> bool:
        """Once only, so a heart removed later does not return; False: it was done before."""
        keys = [(identity(name),) for name in names]
        with self._transaction() as conn:
            if _meta(conn, "imported") is not None:
                return False
            conn.executemany("INSERT OR IGNORE INTO local VALUES (?)", keys)
            conn.execute("INSERT INTO meta VALUES ('imported', '1')")
        return True


class CarriedMarks:
    """The favorites one job gives the copies it makes: each its original's.

    The copies are safe before a mark is written, and nothing here raises. A mark that
    cannot be written stays owed to the next `write`, so a file another process holds
    costs the job one wait, at its end.
    """

    def __init__(self, current: str | None, store: FavoritesStore | None = None):
        self._store = store or FavoritesStore()
        self._current = current
        self._owed: dict[Kept, bool] = {}

    def add(self, target: str | os.PathLike, on: bool | None) -> Kept:
        """The copy at ``target`` and its original's mark; None: that was not known."""
        kept = Kept(target)
        if on is None:
            kept.note = NOT_CARRIED
        elif on or self._may_clear(kept):
            self._owed[kept] = on
        return kept

    def write(self, wait: bool = True) -> None:
        """Write what is owed; ``wait`` for a file in use, and note what was not written."""
        if not self._owed:
            return
        try:
            self._store.carry_many(self._owed, wait)
        except Exception:  # noqa: BLE001 — said in the notes
            if wait:
                self._note()
        else:
            self._owed.clear()

    def _note(self) -> None:
        seen = self._store.snapshot(wait=False)
        for kept, on in self._owed.items():
            if seen.problem or seen.is_local(Path(kept).name) != on:
                kept.note = NOT_CARRIED if on else OLD_MARK

    def _may_clear(self, target: Kept) -> bool:
        """An old mark under this name goes, unless it is that of a wallpaper in use."""
        return self._in_use is not None and identity(Path(target).name) not in self._in_use

    @cached_property
    def _in_use(self) -> set[str] | None:
        """The wallpapers in the current folder; None when that cannot be told."""
        if not self._current or not self._current.strip():
            return None
        found = set()
        try:
            for name in os.listdir(self._current):
                try:
                    found.add(identity(name))
                except ValueError:
                    pass                        # no wallpaper's folder
        except OSError:
            return None
        return found


def _mark(conn: sqlite3.Connection, table: str, key: str, on: bool) -> None:
    conn.execute(f"INSERT OR IGNORE INTO {table} VALUES (?)" if on
                 else f"DELETE FROM {table} WHERE {'name' if table == 'local' else 'id'} = ?",
                 (key,))


def _meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return None if row is None else row[0]
