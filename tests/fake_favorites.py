"""A FavoritesService in memory, for the pages' tests: no thread, no file, no Steam.

`calls` records what a page asks for. `answer`, `refuse` and `elsewhere` are what
the real one says later: a change saved, one Steam would not make, and marks
changed by the other process.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from app.engines.favorites import mark_key


class FakeFavorites(QObject):
    changed = Signal()
    mark_changed = Signal(str, str)
    refused = Signal(str, str)
    read_failed = Signal(str)
    read_done = Signal()
    copies_marked = Signal(int)
    copies_failed = Signal(str)

    def __init__(self, parent=None, *, on=()):
        super().__init__(parent)
        self.on = {mark_key(folder) for folder in on}
        self.loaded = True              # False: before the first look at the file
        self.unread = False             # Steam's list was never read
        self.problem = ""
        self.failed: set = set()
        self.gone: set[str] = set()     # ids Steam no longer has
        self.copies_pending = False     # True: the old copies have no hearts yet
        self.reads_ended = 0
        self.reads_asked = 0
        self.calls: list[tuple] = []

    def value(self, folder):
        try:
            key = mark_key(folder)
        except ValueError:
            return None
        if self.problem or not self.loaded or (self.unread and key[0] == "steam"):
            return None
        return key in self.on

    def state(self, folder):
        on = self.value(folder)
        if on is None:
            return "unknown"
        return ("refused-" if mark_key(folder) in self.failed else "") + ("on" if on else "off")

    def in_steam(self, folder):
        table, item = mark_key(folder)
        return table == "steam" and item not in self.gone

    def count(self, folders):
        return sum(self.value(folder) is True for folder in folders)

    def toggle(self, folder):
        self.calls.append(("toggle", folder))
        on = self.value(folder)
        if on is None:
            return
        self.failed.discard(mark_key(folder))
        self.on ^= {mark_key(folder)}
        self.mark_changed.emit(folder, "remove" if on else "add")
        self.changed.emit()

    def refuse(self, folder, reason):
        """The change just clicked goes back."""
        self.on ^= {mark_key(folder)}
        self.failed.add(mark_key(folder))
        self.refused.emit(folder, reason)
        self.mark_changed.emit(folder, "refused")
        self.changed.emit()

    def elsewhere(self, *folders):
        """The other process changed these."""
        self.on ^= {mark_key(folder) for folder in folders}
        self.changed.emit()

    def refresh(self, force=False):
        self.calls.append(("refresh", force))
        self.reads_asked += 1
        return self.reads_asked

    def end_read(self, reason="", number=None):
        """The read asked for last ends, or an earlier `number`."""
        self.reads_ended = self.reads_asked if number is None else number
        if reason:
            self.read_failed.emit(reason)
        else:
            self.read_done.emit()

    def import_copies(self, folders):
        self.calls.append(("import", [sorted(f) for f in folders]))

    def poll(self):
        self.calls.append(("poll",))

    def stop(self):
        self.calls.append(("stop",))
