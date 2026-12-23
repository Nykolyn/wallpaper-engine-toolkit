"""Favorites on the pages whose tables list wallpapers, which do all of this alike.

`FavoritesModel` puts a heart on a row and leaves only the favorites when asked.
`FavoriteMarks` is one page's side of the service: its views, its filter button.
`FavoritesWatch` is the window's: it looks for the tray's changes and says, once,
what went wrong. None of them reads a file: the service answers from memory.
"""
from __future__ import annotations

import os
from collections import Counter
from functools import cached_property
from typing import Callable, Iterable

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal

from .. import animations
from ..engines.favorites import NOT_CARRIED, OLD_MARK, mark_key
from ..ui.kit import FavoritesButton, MarkCell, TableModel, format as fmt, marks

# A burst of changes is counted once, and after the heart has played: counting
# 38 000 folders takes two of its frames.
SETTLE_MS = animations.MARK_ADD + 60
READING = "Reading Steam's favorites…"
POLL_MS = 2000              # between two looks for what the tray changed


def carried_words(notes: Iterable[str], log: str) -> str:
    """What a job's summary says of its copies' `notes` (engines.favorites.Kept), or ""."""
    count = Counter(notes)
    said = [f"{fmt.count(count[note])} {words}" for note, words in (
        (NOT_CARRIED, "without their favorite"), (OLD_MARK, "may show an old favorite mark")) if count[note]]
    return f" {', '.join(said)}; see the {log} log." if said else ""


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
        self._look: tuple[list, set[int], bool] | None = None       # see `look`

    # -- what a page's model says of a row

    def folder_of(self, item) -> str:
        return item.folder

    def title_of(self, item) -> str:
        return item.title

    def is_deleting(self, item) -> bool:
        return False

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
                    "" if self.favorites is None else
                    "Not known: the favorites cannot be read" if self.favorites.problem else
                    "" if self.favorites.loaded else "Not known yet: the favorites are being read")
        if mark in ("on", "off"):
            where = "saved in Steam" if self.favorites.in_steam(folder) else "kept by the Toolkit"
            return f"{marks.tip(mark)} ({where})"
        return "" if mark_key(folder)[0] == "steam" else "The last change was not saved. Click to try again"

    def mark_key(self, item) -> bool | None:
        if self.favorites is None:
            return None
        folder = self.folder_of(item)
        held = self._held.get(_key(folder)) if self._held else None
        return self.favorites.value(folder) if held is None else held

    def hold(self, folder: str, was: bool) -> None:
        self._held.setdefault(_key(folder), was)

    def let_go(self, folder: str) -> None:
        self._held.pop(_key(folder), None)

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
        """Whether favorites only would show other rows now than it does. Only the
        rows whose mark differs from their being shown are asked about: after one's
        own clicks those are the rows clicked."""
        keep = self._filter
        if not self.favorites_only or keep is None:
            return False
        items = self.items()
        shown = {i for i in self._display if i >= 0}
        return any(keep(items[i]) != (i in shown) for i in shown ^ self.look()[0])

    # -- all of them

    def folders(self) -> list[str]:
        return [self.folder_of(item) for item in self.items()]

    def items_in(self, folder: str) -> Iterable[int]:
        """The indices of the items that share the mark of `folder`."""
        key = _key(folder)
        return (i for i, other in enumerate(self.folders()) if _key(other) == key)

    def look(self) -> tuple[set[int], bool]:
        """The indices of the favorites, and whether every mark is known. Read once,
        until `look_again` or other rows: 38 000 take 15 ms."""
        if self._look is None or self._look[0] is not self.items():
            on, known = set(), self.favorites is not None
            for i, folder in enumerate(self.folders() if known else ()):
                value = self.favorites.value(folder) if folder else False
                if value:
                    on.add(i)
                elif value is None:
                    known = False
            self._look = self.items(), on, known
        return self._look[1:]

    def look_again(self) -> None:
        self._look = None


class FavoriteMarks(QObject):
    """One page's favorites: the hearts in its views, and for a page that uses it the
    button that leaves only them. `service` None: every mark is unknown."""

    settled = Signal()      # marks changed a moment ago: the filter and the counts may be old
    asked = Signal()        # Refresh was pressed, and Steam's list is read

    def __init__(self, service, page):
        super().__init__(page)
        self.service = service
        self._page = page
        self._waiting: Callable[[], None] | None = None     # a job, for Steam's list,
        self._answer = 0                                    # and the read that brings it
        self._views: list[tuple[FavoritesModel, object]] = []
        self._settle = QTimer(self, singleShot=True, interval=SETTLE_MS)
        self._settle.timeout.connect(self._settled)
        if service is not None:
            service.changed.connect(self._changed)
            service.mark_changed.connect(self._mark_changed)
            service.read_done.connect(self._go_on)
            service.read_failed.connect(self._go_on)

    @cached_property
    def button(self) -> FavoritesButton:
        return FavoritesButton(self._page)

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
        for model, _ in self._views:
            model.favorites = stand_in
            model.look_again()

    def shown(self) -> None:
        """The page has come on screen."""
        if self.service is not None:
            self.service.poll()
            self._settle.start()

    def refresh(self) -> None:
        """Read Steam's list now."""
        if self.service is not None:
            self.asked.emit()
            self.service.refresh(force=True)

    # -- a job that takes the marks along

    def when_known(self, folders: Iterable[str], start: Callable[[dict], None]) -> None:
        """Call `start` with the mark of each folder: now, or if one needs Steam's list and
        that was never read, once it has been. One still None then is not known."""
        def go() -> None:
            start({folder: self.service.value(folder) if self.service is not None else None
                   for folder in folders})
        if (self.service is None or self.service.problem
                or all(self.service.value(folder) is not None for folder in folders)):
            go()
        else:
            self._waiting = go
            self._answer = self.service.refresh(force=True)     # unforced, it may end without a word

    def stop_waiting(self) -> bool:
        """Forget the job `when_known` has not started yet; False if there is none."""
        waiting, self._waiting = self._waiting, None
        return waiting is not None

    def _go_on(self, *_) -> None:
        if self.service.reads_ended < self._answer:
            return                      # an earlier read's end, told late
        waiting, self._waiting = self._waiting, None
        if waiting is not None:
            waiting()

    def written(self) -> None:
        """A job has written marks: show them everywhere."""
        if self.service is not None:
            self.service.poll()

    def title(self, folder: str) -> str:
        """What the page calls the wallpaper in `folder`, or ""."""
        return next((model.title_of(model.items()[i]) for model, _ in self._views
                     for i in model.items_in(folder)), "")

    def show_only(self, on: bool) -> None:
        for model, _ in self._views:
            model.favorites_only = on

    def show_count(self, model: FavoritesModel) -> int | None:
        """Put the number of `model`'s favorites on the button, and return it."""
        on, known = model.look()
        self.button.set_note(fmt.count(len(on)) if known else "")
        self.button.setToolTip("Show favorites only" if known else self._why_not_known(model))
        return len(on) if known else None

    def explain_empty(self, model: FavoritesModel, filtering: bool, nothing_matches: str) -> None:
        """Give `model` the words for a list its filter leaves empty."""
        words = (nothing_matches if filtering else "" if not model.favorites_only else
                 self._why_not_known(model) if not model.look()[1] else
                 "No favorites yet. Click the heart beside a name to add one." if model.items()
                 else "")
        if words != model.empty_text:
            model.empty_text = words
            self._repaint()

    @staticmethod
    def _why_not_known(model: FavoritesModel) -> str:
        if model.favorites is not None and model.favorites.problem:
            return "The favorites cannot be read"
        if model.favorites is None or not model.favorites.loaded:
            return "The favorites are being read"
        return "Steam's list has not been read: only the favorites kept by the Toolkit"

    def _press(self, model: FavoritesModel, row: int) -> None:
        item = model.item_at(row)
        if item is not None and self.service is not None and not model.is_deleting(item):
            self.service.toggle(model.folder_of(item))

    def _mark_changed(self, folder: str, how: str) -> None:
        on = self.service.value(folder)
        seen = {model for model, view in self._views if view.isVisible()}
        for model in {model for model, _ in self._views}:
            if model not in seen:
                model.let_go(folder)            # nobody saw the click: no row to keep in its place
            elif how != "refused" and on is not None:
                model.hold(folder, not on)
        for model, view in self._views:
            if view.isVisible():
                for i in model.items_in(folder):
                    if model.row_of_item(i) >= 0:
                        view.play_mark(model.row_of_item(i), how)

    def _repaint(self) -> None:
        for _, view in self._views:
            view.viewport().update()

    def _changed(self) -> None:
        self._repaint()
        if not self._settle.isActive():
            self._settle.start()

    def _settled(self) -> None:
        for model, _ in self._views:
            model.look_again()
        if self._page.isVisible():          # otherwise when it is `shown`
            self.settled.emit()


class FavoritesWatch(QObject):
    """The window's side of the service, one for all `pages` (each has a
    `favorites`, its FavoriteMarks)."""

    def __init__(self, window, service, pages):
        super().__init__(window)
        self._window, self._service, self._pages = window, service, pages
        self._problem = ""
        self._asked = False                 # Refresh was pressed: a failure is worth a toast
        self._unread: tuple | None = None   # the line says "not read": how old the list was then
        self._timer = QTimer(self, interval=POLL_MS)
        self._timer.timeout.connect(service.poll)
        service.changed.connect(self._changed)
        service.refused.connect(self._refused)
        service.read_failed.connect(self._read_failed)
        service.read_done.connect(self._read_done)
        service.copies_marked.connect(self._copies_marked)
        service.copies_failed.connect(self._copies_failed)
        for page in pages:
            page.favorites.asked.connect(self._refresh_asked)
        for widget in (window, *pages):
            widget.installEventFilter(self)

    def eventFilter(self, _watched, event) -> bool:      # noqa: N802 - Qt's name
        if event.type() in (QEvent.Show, QEvent.Hide, QEvent.WindowStateChange):
            QTimer.singleShot(0, self, self._follow)     # once it has happened
        return False

    def _follow(self) -> None:
        """Look for the other process's changes while there is a heart to see."""
        seen = not self._window.isMinimized() and any(page.isVisible() for page in self._pages)
        if not seen:
            self._timer.stop()
        elif not self._timer.isActive():
            self._service.poll()
            self._timer.start()

    def _changed(self) -> None:
        if self._unread is not None and self._unread != (self._service.read_at,):
            self._set_note("")              # the other process has read it since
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
        steam = mark_key(folder)[0] == "steam"
        if on is None:
            what = "Steam refused the change of" if steam else "The change was not saved:"
            self._window.toasts.show_toast(f"{what} “{title}”. {_sentence(reason)}", "warn")
            return
        what = "Steam refused the change." if steam else "The change was not saved."
        self._window.toasts.show_toast(
            f"{what} “{title}” is {'still' if on else 'still not'} a favorite. {_sentence(reason)}",
            "warn", action="Try again", on_action=lambda: self._again(folder, on))

    def _again(self, folder: str, on: bool) -> None:
        if self._service.value(folder) == on:       # else it was changed since, from its heart
            self._service.toggle(folder)

    def _copies_failed(self, reason: str) -> None:
        self._set_note(f"The old copies got no hearts: {reason}")

    def _copies_marked(self, count: int) -> None:
        self._set_note("")
        are = "is" if count == 1 else "are"
        self._window.toasts.show_toast(
            f"{fmt.counted(count, 'copy', 'copies')} of your Steam favorites {are} marked", "ok")

    def _refresh_asked(self) -> None:
        self._asked = True

    def _read_done(self) -> None:
        self._asked = False
        self._set_note("")

    def _read_failed(self, reason: str) -> None:
        words = f"Steam's favorites were not read: {reason}"
        if self._asked:
            self._asked = False
            self._window.toasts.show_toast(_sentence(words), "warn")
        else:
            self._set_note(words)
            self._unread = self._service.read_at,

    def _set_note(self, words: str) -> None:
        self._unread = None
        self._window.status_binding.set_note(words)


def _sentence(reason: str) -> str:
    return reason if reason.endswith(".") else f"{reason}."


class FixtureFavorites:
    """The marks of made-up folders."""

    problem, loaded = "", True

    def __init__(self, folders: Iterable[str]):
        self._on = {mark_key(folder) for folder in folders}

    def value(self, folder: str) -> bool:
        return mark_key(folder) in self._on

    def state(self, folder: str) -> str:
        return "on" if self.value(folder) else "off"

    def in_steam(self, folder: str) -> bool:
        return mark_key(folder)[0] == "steam"
