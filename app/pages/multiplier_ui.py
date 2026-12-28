"""Quota cells and off-thread persistence shared by Tracker and Rotator."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..engines.multipliers import CycleLost, MultiplierStore
from ..engines.rotator.config import read_runs
from ..ui.kit.tables import Cell, SelectCell

VALUES = tuple(range(1, 101)) + (200, 500, 1000)


def multiplier_cell(usage, name: str, *, enabled: bool = True) -> SelectCell | Cell:
    return SelectCell(usage.multiplier(name), VALUES, enabled) if usage is not None else Cell("—", "text.lo")


class MultiplierEdits(QObject):
    """One page's side of the store. What it knows is worked out on a thread, from
    all runs of the cycle, and told by `updated`: a QuotaUsage, or None while
    nothing is known of the cycle. `lost` then says that its first run is gone and
    the Multipliers themselves are still good. The very object told before means
    that only `pending` changed.

    Only the newest request's answer is taken: another was worked out from an older
    file or history. What it knew is not lost either, for once nothing is under way
    everything is read again."""

    changed = Signal(str, int)
    updated = Signal(object)
    was_reset = Signal()                # after `updated` with what it left

    def __init__(self, store, offload, say, parent=None):
        super().__init__(parent)
        self.store = store
        self._offload, self._say = offload, say
        self.runs = []
        self.usage = None
        self.pending: set[str] = set()
        self.resetting = False
        self.ready = False
        self.lost = False
        self.tell_lost = True           # off while the history itself cannot be read
        self._newest = self._out = 0    # the last request's number, how many are under way
        self._overtaken = False
        self._own_runs = False          # `refresh` was given them, and reads no file
        self._problem = ""

    @staticmethod
    def _saved_runs() -> list:
        try:
            return read_runs()
        except FileNotFoundError:
            return []

    @staticmethod
    def _use(store, runs):
        """The usage, or the CycleLost that says there is none."""
        try:
            return store.usage(runs)
        except CycleLost as err:
            return err

    def _take(self, usage) -> None:
        self.lost = isinstance(usage, CycleLost)
        self.usage = None if self.lost else usage
        if self.lost and self.tell_lost:
            self._failed("The cycle cannot be counted: its first run is no longer in the history. "
                         "Start a new cycle on the Rotator page.", "warn")
        else:
            self._problem = ""
        self.updated.emit(self.usage)

    def _failed(self, problem: str, tone: str = "danger") -> None:
        if problem != self._problem:
            self._say(tone, problem)
        self._problem = problem

    def _ask(self, work, then) -> None:
        """`then(result, newest)` once `work` is done."""
        self._newest += 1
        self._out += 1
        number = self._newest

        def done(result) -> None:
            self._out -= 1
            newest = number == self._newest
            self._overtaken |= not newest
            then(result, newest)
            if self._overtaken and not self._out:
                self.refresh(self.runs if self._own_runs else None)

        self._offload.run(work, done)

    def refresh(self, runs=None) -> None:
        self._own_runs = runs is not None
        if runs is not None:
            self.runs = list(runs)
        if not self._out:
            self._overtaken = False     # this one sees all that was written

        def read():
            found = list(runs) if runs is not None else self._saved_runs()
            store = self.store or MultiplierStore()
            store.reload()
            return store, found, self._use(store, found)

        def done(result, newest):
            if not newest:
                return
            if isinstance(result, Exception):
                self.ready = self.lost = False
                self.usage = None
                self.updated.emit(None)
                self._failed(f"Multipliers could not be read: {result}")
                return
            self.store, self.runs, usage = result
            self.ready = True
            self._take(usage)

        self._ask(read, done)

    def set(self, name: str, value: int) -> None:
        if name in self.pending or not self.ready:
            return
        self.pending.add(name)
        self.updated.emit(self.usage)
        store, runs = self.store, self.runs

        def write():
            store.set_multiplier(name, value)
            return self._use(store, runs)

        def done(result, newest):
            self.pending.discard(name)
            saved = isinstance(result, CycleLost) or not isinstance(result, Exception)
            if saved and newest:
                self._take(result)
            else:
                self.updated.emit(self.usage)
            if saved:
                self.changed.emit(name, value)
            else:
                self._say("danger", f"Multiplier for {name} could not be saved: {result}")

        self._ask(write, done)

    def reset(self, words: str, names: list[str] | None = None, *, ordinary: bool = False,
              multiplied: bool = False) -> None:
        """Give `names`, or every wallpaper of the kinds given, their whole Multiplier back
        in this cycle; both kinds are a new one. `words` say so once it is saved."""
        if self.resetting:
            return
        self.resetting = True

        def write():
            store, runs = self.store or MultiplierStore(), self._saved_runs()
            if self.runs and not runs:      # counted from nothing, all of them would be new
                raise OSError("history.json is missing")
            if ordinary and multiplied:
                store.new_cycle(runs)
                return store, runs, True, self._use(store, runs)
            wanted = names
            if wanted is None:
                store.reload()
                wanted = store.usage(runs).resettable(ordinary=ordinary, multiplied=multiplied)
            return store, runs, store.reset(runs, wanted) > 0, self._use(store, runs)

        def done(result, newest):
            self.resetting = False
            if isinstance(result, Exception):
                self.updated.emit(self.usage)
                self._say("danger", f"The reset could not be saved: {result}")
                return
            self.store, self.runs, changed, usage = result
            self.ready = True
            if newest:
                self._take(usage)
            else:
                self.updated.emit(self.usage)
            if changed:
                self._say("ok", words)
            self.was_reset.emit()

        self._ask(write, done)


class FixtureQuota:
    def __init__(self, values: dict[str, int], used: dict[str, int]):
        self.values, self.counts = values, used

    def multiplier(self, name: str) -> int:
        return self.values.get(name, 1)

    def remaining(self, name: str) -> int:
        return max(self.multiplier(name) - self.counts.get(name, 0), 0)

    def shown(self, name: str) -> bool:
        return self.counts.get(name, 0) > 0
