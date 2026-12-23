"""Favorites on the pages whose tables list wallpapers: the Rotator's and the
Tracker's do all of this alike.

`FavoritesModel` puts a heart on a row and leaves only the favorites when asked.
`FavoriteMarks` is one page's side of the service: its views, its filter button.
`FavoritesWatch` is the window's: it looks for the tray's changes and says, once,
what went wrong. None of them reads a file: the service answers from memory.
"""
from __future__ import annotations

import os
from typing import Callable, Iterable

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from .. import animations
from ..engines.favorites import mark_key
from ..ui.kit import FavoritesButton, MarkCell, TableModel, format as fmt, marks

# A burst of changes is counted once, and after the heart has played: counting
# 38 000 folders takes two of its frames.
SETTLE_MS = animations.MARK_ADD + 60
POLL_MS = 2000              # between two looks for what the tray changed


def _key(folder: str) -> tuple[str, str] | None:
    try:
        return mark_key(folder)
    except ValueError:
        return None


class FavoritesModel(TableModel):
    """Wallpapers whose names carry the favorite's mark.

    A row clicked keeps its place: until `release`, the filter and the sort go by
    the mark it had before (`_held`), while the heart shows the one it has.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.favorites = None               # the service, or a fixture's stand-in
        self.favorites_only = False
        self._held: dict[tuple[str, str], bool] = {}

    # -- what a page's model says of a row

    def folder_of(self, item) -> str:
        raise NotImplementedError

    def title_of(self, item) -> str:
        raise NotImplementedError

    def is_deleting(self, item) -> bool:
        raise NotImplementedError

    # -- the mark

    def mark_cell(self, item, text: str, *args, **kwargs) -> MarkCell:
        """A `Cell` of these arguments, with the row's heart."""
        folder = self.folder_of(item)
        mark = self.favorites.state(folder) if self.favorites is not None else "unknown"
        return MarkCell(text, *args, mark=mark, mark_tip=self._tip(item, folder, mark), **kwargs)

    def _tip(self, item, folder: str, mark: str) -> str:
        if self.is_deleting(item):
            return "Deleting it…"
        if mark == "unknown":
            return ("Not known: this wallpaper has no folder" if _key(folder) is None else
                    "Not known: the favorites cannot be read"
                    if self.favorites is not None and self.favorites.problem else "")
        steam = mark_key(folder)[0] == "steam"
        if mark in ("on", "off"):
            return f"{marks.tip(mark)} ({'saved in Steam' if steam else 'kept by the Toolkit'})"
        return "" if steam else "The last change was not saved. Click to try again"

    def mark_key(self, item) -> bool | None:
        if self.favorites is None:
            return None
        folder = self.folder_of(item)
        held = self._held.get(_key(folder)) if self._held else None
        return self.favorites.value(folder) if held is None else held

    def hold(self, folder: str, was: bool) -> None:
        self._held.setdefault(_key(folder), was)

    def release(self) -> None:
        self._held.clear()

    def sort(self, column: int, order=Qt.AscendingOrder) -> None:     # noqa: A003 - Qt's name
        self.release()
        super().sort(column, order)

    def sort_by_mark(self, order=Qt.AscendingOrder) -> None:
        self.release()
        super().sort_by_mark(order)

    # -- favorites only

    def among_favorites(self, matches: Callable | None) -> Callable | None:
        """The filter `matches`, for favorites alone while `favorites_only`."""
        if not self.favorites_only:
            return matches
        return lambda item: self.mark_key(item) is True and (matches is None or matches(item))

    def filter_outdated(self) -> bool:
        """Whether favorites only would show other rows now than it does."""
        keep = self._filter
        if not self.favorites_only or keep is None:
            return False
        return any(keep(item) != (self.row_of_item(i) >= 0) for i, item in enumerate(self.items()))

    # -- all of them

    def folders(self) -> list[str]:
        return [self.folder_of(item) for item in self.items()]

    def items_in(self, folder: str) -> Iterable[int]:
        """The indices of the items that share the mark of `folder`."""
        key = _key(folder)
        return (i for i, other in enumerate(self.folders()) if _key(other) == key)

    def count_favorites(self) -> int | None:
        """None while one of the marks is not known."""
        if self.favorites is None:
            return None
        count = 0
        for folder in self.folders():
            on = self.favorites.value(folder) if folder else False
            if on is None:
                return None
            count += on
        return count


class FavoriteMarks(QObject):
    """One page's favorites: the hearts in its views and the button that leaves
    only them. `service` None: every mark is unknown."""

    settled = Signal()      # marks changed a moment ago: the filter and the counts may be old

    def __init__(self, service, say: Callable[[str, str], None], page):
        super().__init__(page)
        self.service = service
        self.button = FavoritesButton(page)
        self._say, self._page = say, page
        self._views: list[tuple[FavoritesModel, object]] = []
        self._counts: dict[FavoritesModel, tuple[list, int | None]] = {}
        self._asked = False                 # Refresh was pressed: a failure is worth a toast
        self._settle = QTimer(self, singleShot=True, interval=SETTLE_MS)
        self._settle.timeout.connect(self._settled)
        if service is not None:
            service.changed.connect(self._changed)
            service.mark_changed.connect(self._mark_changed)
            service.read_failed.connect(self._read_failed)

    def attach(self, model: FavoritesModel, view) -> None:
        """A Table or a ThumbGrid that shows `model`."""
        model.favorites = self.service
        self._views.append((model, view))
        if hasattr(view, "mark_clicked"):
            view.mark_clicked.connect(lambda row: self._press(model, row))
        else:
            view.action_clicked.connect(
                lambda row, _column, key: key == marks.KEY and self._press(model, row))

    def use(self, stand_in) -> None:
        """A fixture's marks in place of the service's."""
        self.service = None
        self._counts.clear()
        for model, _ in self._views:
            model.favorites = stand_in

    def shown(self) -> None:
        """The page has come on screen."""
        if self.service is not None:
            self.service.poll()
            self._settle.start()

    def refresh(self) -> None:
        """Read Steam's list now."""
        if self.service is not None:
            self._asked = True
            self.service.refresh(force=True)

    def title(self, folder: str) -> str:
        """What the page calls the wallpaper in `folder`, or ""."""
        return next((model.title_of(model.items()[i]) for model, _ in self._views
                     for i in model.items_in(folder)), "")

    def show_only(self, on: bool) -> None:
        for model, _ in self._views:
            model.favorites_only = on

    def show_count(self, model: FavoritesModel) -> int | None:
        """Put the number of `model`'s favorites on the button, and return it."""
        items, count = self._counts.get(model, (None, None))
        if items is not model.items():
            count = model.count_favorites()
            self._counts[model] = model.items(), count
        self.button.set_note("" if count is None else fmt.count(count))
        problem = model.favorites is not None and model.favorites.problem
        self.button.setToolTip(
            "Show favorites only" if count is not None else
            "The favorites cannot be read" if problem else
            "Steam's list has not been read: only the favorites kept by the Toolkit")
        return count

    def _press(self, model: FavoritesModel, row: int) -> None:
        item = model.item_at(row)
        if item is not None and self.service is not None and not model.is_deleting(item):
            self.service.toggle(model.folder_of(item))

    def _mark_changed(self, folder: str, how: str) -> None:
        on = self.service.value(folder)
        for model, view in self._views:
            if on is not None:
                model.hold(folder, not on)
            if view.isVisible():
                for i in model.items_in(folder):
                    if model.row_of_item(i) >= 0:
                        view.play_mark(model.row_of_item(i), how)

    def _changed(self) -> None:
        for _, view in self._views:
            view.viewport().update()
        if not self._settle.isActive():
            self._settle.start()

    def _settled(self) -> None:
        self._counts.clear()
        if self._page.isVisible():          # otherwise when it is `shown`
            self.settled.emit()

    def _read_failed(self, reason: str) -> None:
        if self._asked:
            self._asked = False
            self._say("warn", f"Steam's favorites were not read: {_sentence(reason)}")


class FavoritesWatch(QObject):
    """The window's side of the service, one for all `pages` (each has a
    `favorites`, its FavoriteMarks)."""

    def __init__(self, window, service, pages):
        super().__init__(window)
        self._window, self._service, self._pages = window, service, pages
        self._problem = ""
        self._timer = QTimer(self, interval=POLL_MS)
        self._timer.timeout.connect(self.look)
        self._timer.start()
        service.changed.connect(self._changed)
        service.refused.connect(self._refused)
        service.read_failed.connect(self._read_failed)

    def look(self) -> None:
        if not self._window.isMinimized() and any(page.isVisible() for page in self._pages):
            self._service.poll()

    def _changed(self) -> None:
        problem, self._problem = self._problem, self._service.problem
        if self._problem and self._problem != problem:
            self._window.toasts.show_toast(
                f"The favorites cannot be read, so no mark is known. {_sentence(self._problem)}", "warn")

    def _refused(self, folder: str, reason: str) -> None:
        on = self._service.value(folder)
        # the page on screen first: the heart was most likely clicked there
        pages = sorted(self._pages, key=lambda page: not page.isVisible())
        title = (next(filter(None, (page.favorites.title(folder) for page in pages)), "")
                 or os.path.basename(folder))
        what = ("Steam refused the change." if mark_key(folder)[0] == "steam"
                else "The change was not saved.")
        self._window.toasts.show_toast(
            f"{what} “{title}” is {'still' if on else 'still not'} a favorite. {_sentence(reason)}",
            "warn", action="Try again", on_action=lambda: self._again(folder, on))

    def _again(self, folder: str, on: bool | None) -> None:
        if self._service.value(folder) == on:       # else it was changed since, from its heart
            self._service.toggle(folder)

    def _read_failed(self, reason: str) -> None:
        status = self._window.status
        if status.state() == "idle":                # not over a run, or how one ended
            status.set_idle(f"Steam's favorites were not read: {reason}")


def _sentence(reason: str) -> str:
    return reason if reason.endswith(".") else f"{reason}."


class FixtureFavorites:
    """The marks of made-up folders."""

    problem = ""

    def __init__(self, folders: Iterable[str]):
        self._on = {mark_key(folder) for folder in folders}

    def value(self, folder: str) -> bool:
        return mark_key(folder) in self._on

    def state(self, folder: str) -> str:
        return "on" if self.value(folder) else "off"
