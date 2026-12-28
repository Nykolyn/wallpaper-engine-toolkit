"""What the Rotator's page says of the cycle: `CycleCard`, how far it is, the words
for a wallpaper's state and for what the next run does to it, and the two questions
before a reset: `ResetQuestion` for a group or all, `RowResetPopup` for one.

Nothing here reads a file or counts a folder: it is all worked out from the
`Tally` that `Rotator.preview()` took and the `Split` made from it.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QLineF, QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from .. import animations, theme
from ..engines.rotator.config import Config
from ..engines.rotator.core import Split, Tally, batch_span, split_batch, state_of
from ..ui.kit import (
    Callout, Cell, CellButton, Checkbox, ConfirmDialog, Elided, GhostButton, GlassPanel, Glyph,
    PopupBox, ProgressRing, Rule, SecondaryButton, StateCell, Table, format as fmt, label,
    state_pixmap,
)
from ..ui.kit.base import declare, paint as paint_casters, set_tone

STATES = ("not", "partly", "used")
WORDS = {"not": "not shown", "partly": "partly", "used": "used up"}
EMPTY = {"not": "Every folder here has been shown.", "partly": "No folder here is partly shown.",
         "used": "No folder here is used up."}
RESET = "reset"                 # the key of a row's button
COUNTING, NOT_KNOWN = "Counting", "Not known"

LOST = ("The run this cycle was counted from is no longer in the history. A new cycle puts it "
        "right; Multipliers and favorites stay.")
HISTORY_UNREAD = ("The run history could not be read, so nothing is known about this cycle. "
                  "Nothing was changed: history.json is as it was.")
MULTIPLIERS_UNREAD = ("The Multipliers could not be read, so nothing is known about this cycle. "
                      "Nothing was changed: multipliers.json is as it was.")
WHOLE_LIBRARY = "Every run shows the whole library and begins a new cycle."
FULL = "The shares fill the whole batch: the rest gets no place, and this cycle may never end."
NO_END = "no end in sight: see the shares"


# ---- a wallpaper's state ------------------------------------------------------------------

def state_cell(multiplier: int, remaining: int, waits: str = "") -> StateCell:
    """Remaining in a row, with the button that resets it. `waits` is why it is off."""
    state = state_of(multiplier, remaining)
    button = None if state == "not" else CellButton(
        RESET, "refresh", waits or "Reset this wallpaper (Ctrl+R)", enabled=not waits)
    return StateCell(state, 1 - remaining / multiplier, WORDS[state].capitalize(),
                     f"{fmt.count(remaining)} left", button)


def unknown_cell(words: str) -> StateCell:
    return StateCell("unknown", 0, words, fmt.DASH)


PROTECTED_CELL = Cell(fmt.DASH, "text.lo")      # [protected]: no part of the cycle


# ---- the next run ---------------------------------------------------------------------------

def batch_size(split: Split) -> str:
    """How many the next run brings: `200`, or `90–95` where that depends on the draw."""
    return batch_span(split.batch, split.batch_most, fmt.count)


def _wallpapers(split: Split) -> str:
    return f"{batch_size(split)} wallpaper{'' if split.batch_most == 1 else 's'}"


def badge(split: Split, tally: Tally) -> str:
    """What the next run is to its cycle; "" for one in the middle of it."""
    if not tally.total:
        return ""
    if split.new_cycle:
        return "First of a new cycle"
    if not tally.shown:
        return "First of the cycle"
    return "Last of the cycle" if split.last else ""


def _begins(tally: Tally, number: int) -> str:
    """`stuck` wallpapers do not hold a cycle open (Tally.finished)."""
    stuck = tally.unseen and tally.stuck
    which = "Every wallpaper that could be moved" if stuck else "Every wallpaper"
    return (f"{which} has been shown: run {number} begins a new cycle by itself."
            + (f" {fmt.count(stuck)} could not be moved." if stuck else ""))


def next_note(split: Split, tally: Tally, number: int, count: int) -> tuple[str, str, bool]:
    """What there is to say of run `number`, with `count` Folders per run: a tone
    ("neutral" for no news), the words, and whether to offer a new cycle instead."""
    if split.full and not split.last:       # whatever the shares are, this run ends it
        return "warn", FULL, False
    if tally.total and split.batch == tally.total:
        return "neutral", WHOLE_LIBRARY, False
    if split.new_cycle:
        return "info", _begins(tally, number), False
    # a batch that only may be short can bring them all the same
    fewer = f", not {fmt.count(count)}" if split.batch_most < count else ""
    if split.last:
        what = ""
        if split.short:
            more = ", and favorites" if split.batch_most > tally.available else ""
            what = f"{fewer}: the {fmt.count(tally.available)} left{more}"
        return "info", f"Run {number} ends this cycle with {_wallpapers(split)}{what}.", True
    if split.short and tally.total:
        lead = "A short batch" if fewer else "The batch may be short"
        return "info", f"{lead}: {_wallpapers(split)}{fewer}.", True
    return "", "", False


def question_note(split: Split, tally: Tally, number: int, count: int) -> tuple[str, str]:
    """`next_note` as "Start run N?" says it: with what a new cycle drops."""
    tone, words, _ = next_note(split, tally, number, count)
    if split.new_cycle:
        if split.full:
            words = f"{_begins(tally, number)} {words}"
        if tally.left:
            words += (f" The {fmt.counted(tally.left, 'appearance')} that large Multipliers had "
                      f"left {'is' if tally.left == 1 else 'are'} dropped.")
    return tone, words


# ---- the card -------------------------------------------------------------------------------------

def _times() -> QLabel:
    """The × of those with a Multiplier."""
    sign = label("×", "type.runCount", "accent")
    sign.setAlignment(Qt.AlignCenter)
    return sign


class _Mark(QWidget):
    """A state's mark: over its column, and in the words of a wallpaper's reset."""

    def __init__(self, state: str, size: int = theme.CYCLE_MARK):
        super().__init__()
        self._state, self._share = state, 0.5
        self.setFixedSize(size, size)

    def show_state(self, state: str, share: float) -> None:
        self._state, self._share = state, share
        self.update()

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        # drawn for this size, not shrunk to it
        mark = state_pixmap(self._state, self._share,
                            self.devicePixelRatioF() * self.width() / theme.STATE_MARK)
        painter.drawPixmap(QRectF(self.rect()), mark, QRectF(mark.rect()))


class _Number(QLabel):
    """A number at the right of its column, or a bar that shimmers in its place."""

    def __init__(self, type_token: str = "type.value"):
        super().__init__()
        self.setFont(theme.font(type_token))
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setProperty("tone", "body")
        self._bar = 0

    def put(self, text: str, quiet: bool = False) -> None:
        self._bar = 0
        animations.loop("shimmer").unsubscribe(self)
        self.setText(text)
        set_tone(self, "lo" if quiet else "body")

    def wait(self, width: int) -> None:
        self.setText("")
        self._bar = width
        animations.loop("shimmer").subscribe(self)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        if not self._bar:
            super().paintEvent(event)
            return
        height = theme.CYCLE_SKELETON[2]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color("surface.raised", animations.loop("shimmer").value()))
        painter.drawRoundedRect(QRectF(self.width() - self._bar, (self.height() - height) / 2,
                                       self._bar, height), height / 2, height / 2)


class CycleCard(GlassPanel):
    """"This cycle": the ring and how many were shown, then each kind by state.

    One of `show_cycle`, `show_counting` and `show_problem` says what is known;
    `set_waiting` that a run is under way, over any of them."""

    reset_wanted = Signal()
    new_cycle_wanted = Signal()
    again_wanted = Signal()             # "Try again"
    folder_wanted = Signal()            # "Open its folder"

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent, padding="sm")
        self._why, self._can_reset, self._waits, self._before = "", False, "", 0
        self._shown = ""                # what is under the figure, when no run is under way
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SP_8)

        head = QHBoxLayout()
        head.setSpacing(theme.SP_8)
        self.title = label("This cycle", "type.h3", "hi")
        self.why = label("", "type.monoSm", "lo")
        self.reset = SecondaryButton("Reset…", size="sm")
        self.reset.clicked.connect(self.reset_wanted)
        head.addWidget(self.title, 1)
        head.addWidget(self.why)
        head.addWidget(self.reset)
        column.addLayout(head)

        hero = QHBoxLayout()
        hero.setSpacing(theme.CYCLE_HERO_GAP)
        self.ring = ProgressRing(58)
        hero.addWidget(self.ring)
        words = QVBoxLayout()
        words.setSpacing(theme.SP_2)
        figure = QHBoxLayout()
        figure.setSpacing(theme.SP_6)
        self.count = label("", "type.count", "hi")
        self.of = label("", "type.runCount", "lo")
        figure.addWidget(self.count, 0, Qt.AlignBaseline)
        figure.addWidget(self.of, 0, Qt.AlignBaseline)
        figure.addStretch(1)
        words.addLayout(figure)
        self.sentence = label("", "type.bodySm", "mid")
        self.line = label("", "type.monoSm", "lo")
        words.addWidget(self.sentence)
        words.addWidget(self.line)
        hero.addLayout(words, 1)
        column.addLayout(hero)

        self.kinds = QWidget()
        column.addWidget(self.kinds)
        self._build_kinds()

        self.problem = Callout(tone="danger")
        self.problem.link_clicked.connect(self._followed)
        self.problem.hide()
        column.addWidget(self.problem)

    def _build_kinds(self) -> None:
        grid = QGridLayout(self.kinds)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(theme.SP_8)
        grid.setVerticalSpacing(theme.CYCLE_ROW_GAP)
        grid.setColumnStretch(0, 1)
        grid.addWidget(Rule(), 0, 0, 1, 4)
        for c, state in enumerate(STATES, 1):
            head = QHBoxLayout()
            head.setSpacing(theme.SP_4)
            head.addStretch(1)
            head.addWidget(_Mark(state))
            head.addWidget(label(WORDS[state].upper(), "type.monoXs", "lo"))
            grid.addLayout(head, 1, c)
        self._cells: dict[tuple[bool, str], _Number] = {}
        for row, has, name, sign, tip in (
                (2, False, "Ordinary", QWidget(), "Multiplier 1"),
                (3, True, "With a Multiplier", _times(), "Multiplier above 1")):
            grid.addWidget(self._kind(name, sign, tip), row, 0)
            for c, state in enumerate(STATES, 1):
                number = self._cells[has, state] = _Number()
                number.setAccessibleDescription(f"{name}, {WORDS[state]}")
                grid.addWidget(number, row, c)
        self.appearances = _Number("type.monoXs")
        grid.addWidget(self.appearances, 4, 0, 1, 4)
        grid.addWidget(Rule(), 5, 0, 1, 4)
        grid.addWidget(self._kind("Favorites", Glyph("heartFull", "favorite.light", theme.SPLIT_SIGN),
                                  "Counted in the rows above as well"), 6, 0)
        self.favorites = _Number()
        grid.addWidget(self.favorites, 6, 1, 1, 3)

    @staticmethod
    def _kind(name: str, sign: QWidget, tip: str) -> QWidget:
        widget = QWidget()
        row = QHBoxLayout(widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.SP_4)
        sign.setFixedSize(theme.SPLIT_SIGN, theme.SPLIT_SIGN)
        row.addWidget(sign)
        row.addWidget(label(name, "type.bodySm"), 1)
        widget.setToolTip(tip)
        return widget

    # -- what is known

    def show_cycle(self, tally: Tally, split: Split, runs: int, count: int) -> None:
        """`runs` the cycle has had, `count` Folders per run."""
        shown, total = tally.shown, tally.total
        if split.new_cycle and not tally.unseen:
            self.ring.set_done()
        else:
            self.ring.set_value(shown, total)
        self.count.setText(fmt.count(shown))
        self.of.setText(f"/ {fmt.count(total)}")
        for (has, state), number in self._cells.items():
            n = tally.count(multiplied=has, state=state)
            if state == "partly" and not has:       # there is no such thing
                number.put(fmt.DASH, quiet=True)
            else:
                number.put(fmt.count(n), quiet=not n)
        self.appearances.put(f"{fmt.count(tally.left)} of {fmt.count(tally.appearances)} "
                             "appearances left", quiet=True)
        favorites = tally.count(favorite=True)
        self.favorites.put(f"{fmt.count(favorites - tally.count(favorite=True, state='not'))} of "
                           f"{fmt.count(favorites)} shown")
        self._know("shown this cycle", self._runs_left(tally, split, count),
                   why=fmt.counted(runs, "run") if shown else "nothing to reset",
                   can_reset=bool(shown))

    @staticmethod
    def _runs_left(tally: Tally, split: Split, count: int) -> str:
        if not tally.total:
            return "no wallpapers in the reserve"
        if split.new_cycle:
            return "the next run begins a new cycle"
        more = "more run" if tally.shown else "run"
        if split.last:
            return f"1 {more}"
        if split.runs_left is None:
            return NO_END
        return f"at least {fmt.counted(split.runs_left, more)} of {fmt.count(count)}"

    def show_counting(self, runs: int = 0) -> None:
        """The history's `runs` are being gone through."""
        self.ring.set_indeterminate()
        self._dash()
        width, favorites, _ = theme.CYCLE_SKELETON
        for number in self._cells.values():
            number.wait(width)
        self.appearances.put("")
        self.favorites.wait(favorites)
        self._know(f"Counting {fmt.counted(runs, 'run')}…" if runs else "Counting…",
                   "numbers come in a moment", why="counting")

    def show_problem(self, words: str, lost: bool = False, detail: str = "") -> None:
        """No numbers. `lost`: the cycle's first run is gone, which a new cycle
        puts right. Without `words` something else on the page says why."""
        self.ring.set_fraction(0)
        self.ring.set_label(fmt.DASH)
        self._dash()
        self.problem.set_tone("warn" if lost else "danger")
        self.problem.set_body(words, (("new", "Start a new cycle…"),) if lost else
                              (("again", "Try again"), ("folder", "Open its folder")), below=True)
        self.problem.setToolTip(detail)
        self._know("not counted", f"no run{'' if lost else ' and no reset'} until it is",
                   problem=bool(words), kinds=False)

    def set_waiting(self, words: str = "", before: int = 0) -> None:
        """`words` say what a reset waits for, "" that nothing is under way.
        `before` is the run the numbers were taken before."""
        self._waits, self._before = words, before
        self._render()

    def _dash(self) -> None:
        self.count.setText(fmt.DASH)
        self.of.setText(f"/ {fmt.DASH}")

    def _know(self, sentence: str, line: str, *, why: str = "", can_reset: bool = False,
              problem: bool = False, kinds: bool = True) -> None:
        if kinds:
            self.ring.set_label(None)
        self._shown, self._why, self._can_reset = sentence, why, can_reset
        self.line.setText(line)
        self.kinds.setVisible(kinds)
        self.problem.setVisible(problem)
        self._render()

    def _render(self) -> None:
        self.why.setText(self._waits or self._why)
        self.reset.setEnabled(self._can_reset and not self._waits)
        self.reset.setAccessibleDescription(self.why.text())
        before = self._before and self._shown == "shown this cycle"
        self.sentence.setText(f"shown before run {self._before}" if before else self._shown)

    def _followed(self, key: str) -> None:
        {"new": self.new_cycle_wanted, "again": self.again_wanted,
         "folder": self.folder_wanted}[key].emit()

    def texts(self) -> dict:
        kinds = not self.kinds.isHidden()
        return {"why": self.why.text(), "reset": self.reset.isEnabled(), "ring": self.ring.label(),
                "count": f"{self.count.text()} {self.of.text()}", "sentence": self.sentence.text(),
                "line": self.line.text(),
                **{name: tuple(self._cells[has, state].text() for state in STATES) if kinds else ()
                   for name, has in (("ordinary", False), ("multiplied", True))},
                "appearances": self.appearances.text() if kinds else "",
                "favorites": self.favorites.text() if kinds else "",
                "problem": self.problem.body() if not self.problem.isHidden() else ""}


# ---- before a group, or all, are reset ---------------------------------------------------------

GO_BACK = "wallpapers go back to their Multiplier and count as not shown."
ONE_GOES_BACK = "1 wallpaper goes back to its Multiplier and counts as not shown."
STAYS = ("No folder moves. Multipliers, favorites and the runs in the history stay. This cannot "
         "be undone.")
# (ordinary, with a Multiplier) → the question
TITLES = {(True, True): "Start a new cycle?", (True, False): "Reset ordinary wallpapers?",
          (False, True): "Reset wallpapers with a Multiplier?",
          (False, False): "Reset which wallpapers?"}


def _next_batch(split: Split) -> str:
    return batch_size(split) + (", new cycle" if split.new_cycle else ", the last" if split.last
                                else "")


def _compared(tally: Tally, split: Split) -> tuple[str, str, str]:
    """A column of Now and After."""
    runs = ("none" if split.new_cycle else "not known" if split.runs_left is None
            else fmt.count(split.runs_left))
    return fmt.count(tally.shown), runs, _next_batch(split)


def _reset_note(split: Split, after: Tally, then: Split, count: int, changed: int,
                everything: bool) -> str:
    """What to know before `changed` wallpapers are reset, which makes the next batch
    `then`, not `split`, of `count` Folders per run."""
    lead = ""
    if everything:
        if split.new_cycle:
            lead = "The next run would do this by itself.\n"
    elif changed and (then.short or split.new_cycle or split.last):
        if then.short:
            may = "would be" if then.batch_most < count else "may be"
            lead = f"The next batch {may} short: {batch_size(then)}. "
        rest = " and what was not shown" if after.unseen > changed else ""
        lead += ("Everything else stays as it is, so the cycle goes on with only what was "
                 f"reset{rest}. Tick both for a new cycle.\n")
    return lead + STAYS


class _StateBar(QWidget):
    """How many of a group are in each state: solid used up, hatched partly shown,
    hollow not shown."""

    def __init__(self):
        super().__init__()
        self._parts: list[tuple[str, int]] = []
        self.setFixedSize(*theme.RESET_BAR)

    def show_counts(self, used: int, partly: int, unseen: int) -> None:
        self._parts = [(state, n) for state, n in (("used", used), ("partly", partly),
                                                   ("not", unseen)) if n]
        self.update()

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        least, gap, ends = theme.RESET_BAR_PART
        room = self.width() - gap * (len(self._parts) - 1) - least * len(self._parts)
        total = sum(n for _, n in self._parts)
        outline = QPainterPath()
        outline.addRoundedRect(QRectF(self.rect()), ends, ends)
        painter.setClipPath(outline)
        left = 0.0
        for i, (state, n) in enumerate(self._parts):
            box = QRectF(left, 0, least + room * n / total, self.height())
            left = box.right() + gap
            if state == "used":
                painter.fillRect(box, theme.color("accent"))
                continue
            colour = theme.color("accent" if state == "partly" else "text.lo")
            if state == "partly":
                step, stroke = theme.RESET_HATCH
                painter.save()
                painter.setClipRect(box, Qt.IntersectClip)
                painter.setPen(QPen(colour, stroke))
                x = box.left() - box.height()
                while x < box.right():
                    painter.drawLine(QLineF(x, box.bottom(), x + box.height(), box.top()))
                    x += step
                painter.restore()
            # its edge, round where the bar ends
            edge = QPainterPath()
            line = box.adjusted(0.5, 0.5, -0.5, -0.5)
            edge.addRoundedRect(line, ends - 0.5, ends - 0.5)
            square = QPainterPath()
            if i:
                square.addRect(line.adjusted(0, 0, -min(ends, line.width() / 2), 0))
            if i < len(self._parts) - 1:
                square.addRect(line.adjusted(min(ends, line.width() / 2), 0, 0, 0))
            painter.setPen(QPen(colour, 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(edge.united(square))


class _Group(QWidget):
    """One of the two groups: a box to tick, by a click anywhere on it, its bar by state,
    how many the reset changes and what that is."""

    def __init__(self, name: str, sign: QWidget | None = None):
        super().__init__()
        self.setAttribute(Qt.WA_Hover)
        grid = QGridLayout(self)
        vertical, horizontal = theme.RESET_GROUP_PAD
        grid.setContentsMargins(horizontal, vertical, horizontal, vertical)
        grid.setVerticalSpacing(theme.RESET_GROUP_GAP[0])
        grid.setHorizontalSpacing(theme.RESET_GROUP_GAP[1])
        grid.setColumnStretch(1, 1)
        self.box = Checkbox("")
        self.box.setFixedWidth(theme.CHECK_BOX)         # no room for words of its own
        self.box.setAccessibleName(name)
        title = QHBoxLayout()
        title.setSpacing(theme.SP_4)
        if sign is not None:
            title.addWidget(sign)
        title.addWidget(label(name, "type.body", "body"), 1)
        self.bar = _StateBar()
        self.count = label("", "type.folder", "hi")
        self.count.setFixedWidth(theme.RESET_COUNT)
        self.count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.words = label("", "type.bodySm", "mid")
        grid.addWidget(self.box, 0, 0)
        grid.addLayout(title, 0, 1)
        grid.addWidget(self.bar, 0, 2)
        grid.addWidget(self.count, 0, 3)
        grid.addWidget(self.words, 1, 1, 1, 3)

    def show_group(self, count: int, words: str) -> None:
        self.count.setText(fmt.count(count))
        self.words.setText(words)
        self.box.setAccessibleDescription(words)
        self.box.setEnabled(bool(count))
        if not count:
            self.box.setChecked(False)

    def mouseReleaseEvent(self, event) -> None:     # noqa: N802 - Qt's name
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.box.click()

    def event(self, event) -> bool:
        if event.type() in (QEvent.HoverEnter, QEvent.HoverLeave) and self.parentWidget():
            self.parentWidget().update()
        return super().event(event)


class _Groups(QFrame):
    """The two groups in one box, which draws their ground: its corners are round."""

    def __init__(self, groups: tuple[_Group, ...]):
        super().__init__()
        declare(self)               # the ticks' focus rings go over that ground
        self._groups = groups
        column = QVBoxLayout(self)
        column.setContentsMargins(1, 1, 1, 1)
        column.setSpacing(1)
        for group in groups:
            group.box.toggled.connect(lambda _on: self.update())
            column.addWidget(group)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        box, radius = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.DIALOG_WELL_RADIUS
        outline = QPainterPath()
        outline.addRoundedRect(box, radius, radius)
        painter.save()
        painter.setClipPath(outline)
        for i, group in enumerate(self._groups):
            row = QRectF(group.geometry())
            if group.box.isChecked():
                painter.fillRect(row, theme.color("accent.soft"))
            elif group.underMouse() and group.box.isEnabled():
                painter.fillRect(row, theme.color("surface.rowHover"))
            if i:
                painter.fillRect(QRectF(row.left(), row.top() - 1, row.width(), 1),
                                 theme.color("border.hairline"))
        painter.restore()
        painter.setPen(QPen(theme.color("border.hairline"), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(outline)
        paint_casters(painter, self, event.rect())


class ResetQuestion(ConfirmDialog):
    """Before ordinary wallpapers, those with a Multiplier, or all of them are reset:
    two groups to tick, and the cycle now and after. `show_cycle` fills it in, also
    while it is open. `ask()` gives the groups, (ordinary, with a Multiplier); both are
    a new cycle, and a group with nothing to reset does not keep it from being one.

    `lost`: the cycle cannot be counted. Nothing to tick or to compare; all go back."""

    def __init__(self, parent: QWidget | None = None, *, lost: bool = False):
        super().__init__(TITLES[True, True], f"All {GO_BACK}", parent, destructive=True,
                         icon="refresh", tone="danger", confirm_text="Reset all wallpapers")
        self.panel.setFixedWidth(theme.DIALOG_WIDE)
        self.lost = lost
        self.total = 0                  # how many the ticked groups change
        self._numbers: tuple[Tally, Split, Config] | None = None
        self._waits = ""
        self._groups = () if lost else (_Group("Ordinary"), _Group("With a Multiplier", _times()))
        self.boxes = [group.box for group in self._groups]
        self._columns: tuple[list[QLabel], list[QLabel]] = ([], [])
        if not lost:
            self.body_column.addWidget(_Groups(self._groups))
            self.body_column.addWidget(self._build_comparison())
            for box in self.boxes:
                box.toggled.connect(lambda _on: self._say())
            self._confirm.setEnabled(False)
        line = QWidget()
        row = QHBoxLayout(line)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.SP_8)
        row.addWidget(Glyph("info", "text.lo", theme.CALLOUT_ICON), 0, Qt.AlignTop)
        self._stays = label(STAYS, "type.bodySm", "mid")
        self._stays.setWordWrap(True)
        row.addWidget(self._stays, 1)
        self.body_column.addWidget(line)

    def _build_comparison(self) -> QWidget:
        widget = QWidget()
        grid = QGridLayout(widget)
        side = theme.RESET_GROUP_PAD[1]
        grid.setContentsMargins(side, 0, side, 0)
        grid.setHorizontalSpacing(theme.SP_16)
        grid.setVerticalSpacing(theme.SP_4)
        grid.setColumnStretch(0, 1)
        for c, title in enumerate(("Now", "After"), 1):
            grid.addWidget(label(title.upper(), "type.tableHead", "lo"), 0, c, Qt.AlignRight)
            grid.setColumnMinimumWidth(c, theme.RESET_BAR[0])
        for i, name in enumerate(("Shown in this cycle", "Runs left, at least", "Next batch")):
            grid.addWidget(Rule(), 2 * i + 1, 0, 1, 3)
            grid.addWidget(label(name, "type.step", "body"), 2 * i + 2, 0)
            for c, (type_token, tone) in enumerate((("type.value", "mid"), ("type.folder", "hi"))):
                number = label("", type_token, tone)
                number.setAccessibleDescription(f"{name}, {('now', 'after')[c]}")
                grid.addWidget(number, 2 * i + 2, c + 1, Qt.AlignRight)
                self._columns[c].append(number)
        return widget

    # -- what is asked

    def show_cycle(self, p: dict | None, config: Config, waits: str = "") -> None:
        """`p` as the page has it (`tally`, `split`), None while that is not known; `waits`
        is why nothing can be reset now. The numbers shown last are not to be reset by."""
        self._waits = waits or ("not counted" if p is None and not self.lost else "")
        if p is not None and not self.lost:
            first, tally = self._numbers is None, p["tally"]
            self._numbers = tally, p["split"], config
            for has, group in enumerate(self._groups):
                used, partly, unseen = (tally.count(multiplied=bool(has), state=state)
                                        for state in ("used", "partly", "not"))
                group.bar.show_counts(used, partly, unseen)
                back = fmt.counted(tally.appearances - tally.left, "appearance")
                group.show_group(used + partly, (
                    "None was shown" if not used + partly
                    else f"{fmt.count(partly)} partly shown and {fmt.count(used)} used up: {back} "
                         f"{'comes' if tally.appearances - tally.left == 1 else 'come'} back" if has
                    else f"{fmt.count(used)} used up: Remaining 0 goes back to 1"))
                if first:
                    group.box.setChecked(bool(used + partly))
        self._say()

    def chosen(self) -> tuple[bool, bool]:
        """The groups to reset."""
        if self.lost:
            return True, True
        if not any(box.isChecked() for box in self.boxes):
            return False, False
        ordinary, multiplied = (box.isChecked() or not box.isEnabled() for box in self.boxes)
        return ordinary, multiplied

    def _say(self) -> None:
        self.footer.summary.set_text(self._waits)
        if self._numbers is None:
            self._confirm.setEnabled(self.lost and not self._waits)
            return
        tally, split, config = self._numbers
        ordinary, multiplied = self.chosen()
        self.total = total = tally.resettable(ordinary=ordinary, multiplied=multiplied)
        after = tally.after_reset(ordinary=ordinary, multiplied=multiplied)
        then = split_batch(config, after)
        self.set_title(TITLES[ordinary, multiplied])
        self.set_body(ONE_GOES_BACK if total == 1 else f"{fmt.count(total)} {GO_BACK}" if total
                      else "Tick a group. Both together are a new cycle.")
        for column, texts in zip(self._columns, (
                _compared(tally, split), _compared(after, then) if total else (fmt.DASH,) * 3)):
            for number, text in zip(column, texts):
                number.setText(text)
        self._stays.setText(_reset_note(split, after, then, config.count, total,
                                        ordinary and multiplied))
        self._confirm.setText(f"Reset {fmt.counted(total, 'wallpaper')}" if total else "Reset")
        self._confirm.setEnabled(bool(total) and not self._waits)
        if self.isVisible():
            self.place()

    def result_value(self) -> tuple[bool, bool]:
        return self.chosen() if super().result_value() else (False, False)

    def texts(self) -> dict:
        return {"title": self.title(), "body": self.body(), "note": self._stays.text(),
                "groups": [(g.box.isChecked(), g.box.isEnabled(), g.count.text(), g.words.text())
                           for g in self._groups],
                "now": tuple(n.text() for n in self._columns[0]),
                "after": tuple(n.text() for n in self._columns[1]),
                "confirm": self._confirm.text(), "enabled": self._confirm.isEnabled()}


# ---- before one wallpaper is reset --------------------------------------------------------------

AGAIN = "The next run may draw it again."


def one_note(split: Split, after: Tally, config: Config) -> tuple[str, bool]:
    """What the reset of one wallpaper makes of the next run, `split` without it, and
    whether to offer a new cycle instead."""
    then = split_batch(config, after)
    others = after.available - 1
    if then.short:
        parts = ["this one"]
        if others:
            parts.append(f"the {fmt.counted(others, 'other')} with Remaining")
        if then.batch_most > after.available:
            parts.append("favorites")
        what = (" and ".join(parts) if len(parts) < 3 else f"{', '.join(parts[:2])}, and {parts[2]}")
        return f"The next batch would be {batch_size(then)}: {what}.", True
    if split.new_cycle:
        return (f"The cycle goes on instead of a new one: the next batch would be {batch_size(then)}, "
                f"from the {fmt.count(after.available)} with Remaining."), True
    return AGAIN, False


class RowResetPopup(PopupBox):
    """Before one wallpaper is reset: what it has left and will have, beside its row.
    Tab stays inside, Escape closes it, and the table has the focus again."""

    confirmed = Signal(str)             # the wallpaper it was asked for
    new_cycle_wanted = Signal()

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self._name = ""
        self._table: Table | None = None
        self._row = 0
        m = self._window_margins()
        self.setFixedWidth(theme.ROW_RESET_WIDTH + m.left() + m.right())
        column = QVBoxLayout(self)
        vertical, horizontal = theme.ROW_RESET_PAD
        column.setContentsMargins(m.left() + horizontal, m.top() + vertical,
                                  m.right() + horizontal, m.bottom() + vertical)
        column.setSpacing(theme.SP_6)
        self._title = Elided("", "type.h3", "hi")
        column.addWidget(self._title)
        change = QHBoxLayout()
        change.setSpacing(theme.SP_6)
        self._mark = _Mark("used", theme.STATE_MARK)
        self._now, self._then = (label("", "type.value", "hi") for _ in range(2))
        for widget in (self._mark, self._now, label("→", "type.value", "lo"),
                       _Mark("not", theme.STATE_MARK), self._then):
            change.addWidget(widget)
        change.addStretch(1)
        column.addLayout(change)
        self._note = label("", "type.bodySm", "mid")
        self._note.setWordWrap(True)
        column.addWidget(self._note)
        row = QHBoxLayout()
        row.setContentsMargins(0, theme.SP_4, 0, 0)
        row.setSpacing(theme.SP_8)
        self.new_cycle = GhostButton("New cycle…")
        self.cancel = GhostButton("Cancel")
        self.ok = SecondaryButton("Reset")
        row.addWidget(self.new_cycle)
        row.addStretch(1)
        row.addWidget(self.cancel)
        row.addWidget(self.ok)
        column.addLayout(row)
        self.cancel.clicked.connect(self.hide)
        self.new_cycle.clicked.connect(lambda: (self.hide(), self.new_cycle_wanted.emit()))
        self.ok.clicked.connect(lambda: (self.hide(), self.confirmed.emit(self._name)))

    def show_reset(self, name: str, title: str, multiplier: int, remaining: int, note: str,
                   offer: bool) -> None:
        """What is asked, also while it is open."""
        self._name = name
        self._title.set_text(f"Reset {title}?")
        self.setAccessibleName(f"Reset {title}?")
        self._mark.show_state(state_of(multiplier, remaining), 1 - remaining / multiplier)
        self._now.setText(f"{fmt.count(remaining)} left")
        self._then.setText(f"{fmt.count(multiplier)} left, not shown")
        self._note.setText(note)
        self.new_cycle.setVisible(offer)
        self.ok.setAccessibleDescription(f"{self._now.text()} → {self._then.text()}. {note}")

    def open_for(self, table: Table, row: int) -> None:
        """Beside `row`, which is in view; again when it moved or the words changed."""
        self._table, self._row = table, row
        self.place()
        if not self.isVisible():
            self.show()
            self.ok.setFocus(Qt.TabFocusReason)     # with its ring, whatever opened it

    def place(self) -> None:
        """Under the row's button, or over it where the window ends first."""
        self.adjustSize()
        table, m = self._table, self._window_margins()
        button = table.state_button_box(self._row)
        button.moveTopLeft(table.viewport().mapToGlobal(button.topLeft()))
        window = table.window().frameGeometry()
        screen = QGuiApplication.screenAt(button.center()) or table.screen()
        room = window.intersected(screen.availableGeometry()).adjusted(
            theme.SP_12, theme.SP_12, -theme.SP_12, -theme.SP_12)
        box = self.box().toRect()
        left = min(button.right() + theme.SP_8, room.right()) - box.width()
        top, lowest = button.bottom() + theme.SP_6, room.bottom() - box.height()
        if top > lowest:
            top = min(button.top() - theme.SP_6 - box.height(), lowest)
        self.move(QPoint(max(left, room.left()) - m.left(), max(top, room.top()) - m.top()))

    def texts(self) -> dict:
        return {"title": self._title.text(), "change": f"{self._now.text()} → {self._then.text()}",
                "note": self._note.text(), "new_cycle": not self.new_cycle.isHidden()}

    def mousePressEvent(self, event) -> None:   # noqa: N802 - Qt's name
        if not self.box().contains(event.position()):
            self.hide()
        event.accept()

    def keyPressEvent(self, event) -> None:     # noqa: N802 - Qt's name
        if event.key() == Qt.Key_Escape:
            self.hide()
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            button = self.focusWidget()
            if isinstance(button, QAbstractButton) and not event.isAutoRepeat():
                button.click()
        else:
            super().keyPressEvent(event)

    def hideEvent(self, event) -> None:         # noqa: N802 - Qt's name
        super().hideEvent(event)
        if self._table is not None:
            self._table.setFocus(Qt.PopupFocusReason)
