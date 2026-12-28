"""The split of a rotation's batch: how much of it is kept for favorites and for
wallpapers with a Multiplier.

`BatchSplit` is a bar that is the whole batch, eaten from both ends, over a row
for each share: a field, `% | number`, and what it comes to (`= 20`), with why
when that is less than was asked for.

It keeps nothing of its own: `share_changed(which, value, unit)` says what the
user asked for, and the owner answers with `set_split(split, config)`. It comes
with every key and every step of a drag, so an owner that saves waits a little,
and for as long as an edge is held (`dragging()`).

The bar's edges stand where the shares were asked for, the coloured parts end
where the wallpapers do. A change glides there over `motion.slow`. An edge that is
held stays under the pointer, also where there is nothing to be had, and eases
back from there when it is let go.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QFontMetricsF, QPainter, QPainterPath, QPen, QValidator
from PySide6.QtWidgets import (
    QAbstractSpinBox, QHBoxLayout, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from ... import animations, theme
from ...engines.rotator.core import Split, share_size
from . import format as fmt
from . import icons
from .base import Elided, Glyph, Interactive, label, set_tone
from .inputs import SpinBox
from .panels import Overline
from .selection import SegmentedControl

FAVORITE, MULTIPLIER = SHARES = ("favorite", "multiplier")
NAMES = {FAVORITE: "Favorites", MULTIPLIER: "With a Multiplier"}
UNITS = ("percent", "number")
TIMES = "×"


class _Edge(Interactive, QSlider):
    """One edge of the bar for the keyboard and a screen reader. It draws
    nothing and takes no clicks: the bar does both."""

    def __init__(self, which: str, bar: _Bar):
        QSlider.__init__(self, Qt.Horizontal, bar)
        self._which, self._bar = which, bar
        self.setFocusPolicy(Qt.TabFocus)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def state_changed(self) -> None:
        self._bar.update()

    def keyPressEvent(self, event) -> None:     # noqa: N802 - Qt's name
        # Left and Right move the edge the way they point, the others the share.
        out = 1 if self._which == FAVORITE else -1
        steps = {Qt.Key_Right: out, Qt.Key_Left: -out, Qt.Key_Up: 1, Qt.Key_Down: -1,
                 Qt.Key_PageUp: 10, Qt.Key_PageDown: -10,
                 Qt.Key_Home: -math.inf, Qt.Key_End: math.inf}
        if event.key() in steps:
            self._bar.stepped.emit(self._which, steps[event.key()])
        else:
            event.ignore()

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        pass


class _Bar(QWidget):
    """The batch as one bar. Works in shares of it, 0 to 1 from the left."""

    pulled = Signal(str, float)     # an edge and where the pointer has it
    stepped = Signal(str, float)    # an edge moved by a key, ± how much

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedHeight(theme.SPLIT_BAR)
        self.setCursor(Qt.SizeHorCursor)
        self.setToolTip("Drag an edge to change a share")
        self.held: str | None = None
        self._pointer = 0.0             # where the held edge is, and how far off its
        self._offset = 0.0              # middle it was taken
        self._last_x = 0.0
        self._words = ("", "")
        # the two edges, then where the favorites end and the Multiplier's begin
        self._from = self._at = self._to = None
        self._glide = QVariantAnimation(self)
        self._glide.setDuration(animations.SLOW)
        self._glide.setEasingCurve(animations.ease())
        self._glide.setStartValue(0.0)
        self._glide.setEndValue(1.0)
        self._glide.valueChanged.connect(self._step)
        self.edge = {which: _Edge(which, self) for which in SHARES}

    # -- where things are

    def edges(self) -> tuple[float, float]:
        """Where the edges belong."""
        return self._to[:2]

    def drawn(self) -> tuple[float, float]:
        """Where they are drawn now."""
        return self._at[:2]

    def gliding(self) -> bool:
        return self._glide.state() == QVariantAnimation.Running

    def x_of(self, share: float) -> float:
        inset = theme.SPLIT_GRIP_HELD / 2       # so an edge at an end is drawn whole
        return inset + share * (self.width() - 2 * inset)

    def _share_at(self, x: float) -> float:
        inset = theme.SPLIT_GRIP_HELD / 2
        return max(0.0, min(1.0, (x - inset) / max(1.0, self.width() - 2 * inset)))

    # -- what it shows

    def go(self, to: tuple[float, float, float, float], words: tuple[str, str]) -> None:
        """Ease to `to` from where it is drawn. `words` are the middle's, and
        shorter ones for when those do not fit."""
        self._words = words
        if to != self._to:
            first, self._to = self._to is None, to
            self._settle(glide=not first)
        self.update()

    def _settle(self, glide: bool = True) -> None:
        """Bring the drawn edges to where they belong, a held one to the pointer."""
        self._glide.stop()
        if self.held is not None:
            left, right, *parts = self._to
            self._at = ((self._pointer, right, *parts) if self.held == FAVORITE else
                        (left, self._pointer, *parts))
        elif glide and self._at != self._to and animations.ENABLED and self.isVisible():
            self._from = self._at
            self._glide.start()
        else:
            self._at = self._to
        self.update()

    def _step(self, t) -> None:
        self._at = (self._to if t >= 1 else
                    tuple(a + (b - a) * t for a, b in zip(self._from, self._to)))
        self.update()

    def words(self) -> str:
        """The middle's words as they fit once the bar is where it belongs."""
        return self._fitting(self.x_of(self._to[3]) - self.x_of(self._to[2]))

    def _fitting(self, width: float) -> str:
        metrics = QFontMetricsF(theme.font("type.monoSm"))
        return next((words for words in self._words
                     if metrics.horizontalAdvance(words) + 2 * theme.SP_10 <= width), "")

    # -- the pointer

    def mousePressEvent(self, event) -> None:   # noqa: N802 - Qt's name
        if event.button() != Qt.LeftButton or self._to is None:
            return
        x = self._last_x = event.position().x()
        left, right = (self.x_of(share) for share in self._at[:2])
        if left == right:       # at the very end only the favorites' can move
            which = FAVORITE if x < left or self._at[1] == 1 else MULTIPLIER
        else:
            which = FAVORITE if abs(x - left) < abs(x - right) else MULTIPLIER
        middle = left if which == FAVORITE else right
        # Before it is held: a field left empty turns into 0 now, which is no drag.
        self.edge[which].setFocus(Qt.MouseFocusReason)
        self.held = which
        if abs(x - middle) <= theme.SPLIT_GRIP_HELD / 2:
            self._offset = x - middle       # taken by the edge itself: a click changes nothing
            self._pointer = self._share_at(middle)
            self._settle()
        else:
            self._offset = 0.0
            self._pull(x)

    def mouseMoveEvent(self, event) -> None:    # noqa: N802 - Qt's name
        x = event.position().x()
        if self.held is not None and x != self._last_x:
            self._last_x = x
            self._pull(x)

    def mouseReleaseEvent(self, event) -> None:     # noqa: N802 - Qt's name
        if event.button() == Qt.LeftButton and self.held is not None:
            self.held = None
            self._settle()

    def hideEvent(self, event) -> None:         # noqa: N802 - Qt's name
        super().hideEvent(event)
        self.held = None
        self._settle(glide=False)

    def _pull(self, x: float) -> None:
        self._pointer = self._share_at(x - self._offset)
        self.pulled.emit(self.held, self._pointer)
        self._settle()

    # -- painting

    def resizeEvent(self, event) -> None:       # noqa: N802 - Qt's name
        super().resizeEvent(event)
        for edge in self.edge.values():
            edge.setGeometry(self.rect())

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        if self._at is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        inset = (theme.SPLIT_BAR - theme.SPLIT_TRACK) / 2
        track = QRectF(self.rect()).adjusted(0, inset, 0, -inset)
        left, right = self.x_of(self._at[2]), self.x_of(self._at[3])
        outline = QPainterPath()
        outline.addRoundedRect(track, theme.R_SM, theme.R_SM)
        painter.save()
        painter.setClipPath(outline)
        painter.fillRect(track, theme.color("surface.raised"))
        if self._at[2] > 0:
            part = QRectF(0, track.top(), left, track.height())
            painter.fillRect(part, theme.color("favorite.light"))
            size = theme.SPLIT_GLYPH
            if part.width() >= size + theme.SP_4:
                heart = icons.pixmap("heartFull", "text.onAccent", size, self.devicePixelRatioF())
                painter.drawPixmap(part.center() - QPointF(size / 2, size / 2), heart)
        if self._at[3] < 1:
            part = QRectF(right, track.top(), track.right() - right, track.height())
            painter.fillRect(part, theme.color("accent.hover"))
            if part.width() >= theme.SPLIT_GLYPH:
                painter.setFont(theme.font("type.ring"))
                painter.setPen(theme.color("text.onAccent"))
                painter.drawText(part, Qt.AlignCenter, TIMES)
        painter.restore()
        painter.setFont(theme.font("type.monoSm"))
        painter.setPen(theme.color("text.hi"))
        middle = QRectF(left, track.top(), right - left, track.height())
        painter.drawText(middle, Qt.AlignCenter, self._fitting(middle.width()))
        for which, share in zip(SHARES, self._at):
            self._paint_edge(painter, which, self.x_of(share))

    def _paint_edge(self, painter: QPainter, which: str, x: float) -> None:
        focused = self.edge[which].focus_visible()
        width = theme.SPLIT_GRIP_HELD if focused or which == self.held else theme.SPLIT_GRIP
        box = QRectF(x - width / 2, 0, width, self.height())
        if focused:
            box.adjust(0, theme.FOCUS_RING, 0, -theme.FOCUS_RING)
            theme.paint_focus_ring(painter, box, width / 2)
        painter.setPen(QPen(theme.color("bg.solid"), 1))
        painter.setBrush(theme.color("text.hi"))
        radius = (width - 1) / 2
        painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


class _Field(SpinBox):
    """A share's number, without arrows. Only digits; more than the limit becomes
    the limit; left empty, it becomes 0."""

    def __init__(self):
        super().__init__(maximum=100)
        self.setProperty("bare", True)          # the stylesheet hides the arrows
        self.setAlignment(Qt.AlignCenter)
        self.setCorrectionMode(QAbstractSpinBox.CorrectToNearestValue)

    def validate(self, text: str, pos: int):
        digits = self._digits(text)
        if digits and not (digits.isascii() and digits.isdigit()):
            return QValidator.Invalid, text, pos
        if digits and int(digits) > self.maximum():
            text = str(self.maximum())
            return QValidator.Acceptable, text, len(text)
        return super().validate(text, pos)

    def wheelEvent(self, event) -> None:        # noqa: N802 - Qt's name
        event.ignore()          # scrolling the panel past it must not change and save a share


class _Share(QWidget):
    """One share: its name, the field, the unit and what it comes to."""

    def __init__(self, which: str):
        super().__init__()
        name = NAMES[which]
        self.setFixedHeight(theme.CONTROL_HEIGHT)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.SP_6)
        if which == FAVORITE:
            sign = Glyph("heartFull", "favorite.light", theme.SPLIT_SIGN)
        else:
            sign = label(TIMES, "type.runCount", "accent")
            sign.setFixedSize(theme.SPLIT_SIGN, theme.SPLIT_SIGN)
            sign.setAlignment(Qt.AlignCenter)
        row.addWidget(sign)
        words = QVBoxLayout()
        words.setSpacing(0)
        self.caption = Elided("", "type.monoXs", "lo")
        words.addStretch(1)
        words.addWidget(Elided(name, "type.bodySm"))
        words.addWidget(self.caption)
        words.addStretch(1)
        row.addLayout(words, 1)
        self.field = _Field()
        self.field.setAccessibleName(f"{name}: how many")
        row.addWidget(self.field)
        self.unit = SegmentedControl(("%", "number"), pad=theme.SPLIT_SEGMENT_PAD)
        self.unit.setFixedHeight(theme.CONTROL_HEIGHT)
        self.unit.setAccessibleName(f"{name}: unit")
        self.unit.setToolTip("A percentage of the batch, or a number of wallpapers")
        row.addWidget(self.unit)
        self.outcome = label("", "type.ring", "hi")
        self.outcome.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.outcome)

    def make_room(self, number: str) -> None:
        """For numbers as long as `number`; both rows alike, so their columns meet."""
        width = math.ceil(QFontMetricsF(theme.font("type.value")).horizontalAdvance(number))
        self.field.setFixedWidth(max(theme.SPLIT_FIELD, width + theme.SP_10))
        width = math.ceil(QFontMetricsF(self.outcome.font()).horizontalAdvance(f"= {number}"))
        self.outcome.setFixedWidth(max(theme.SPLIT_OUTCOME, width))

    def show_share(self, value: int, unit: str, batch: int) -> None:
        # A number saved for a larger batch stays what it is.
        top = 100 if unit == "percent" else max(batch, value)
        with QSignalBlocker(self.field), QSignalBlocker(self.unit):
            if self.field.maximum() != top:
                self.field.setMaximum(top)
            if self.field.value() != value:     # else what is being typed stays as typed
                self.field.setValue(value)
            self.unit.set_current_index(UNITS.index(unit))

    def show_outcome(self, outcome: str, caption: str, warns: bool) -> None:
        self.outcome.setText(outcome)
        set_tone(self.outcome, "warn" if warns else "hi")
        self.caption.set_text(caption)
        self.caption.setVisible(bool(caption))
        self.caption.set_tone("warn" if warns else "lo")
        self.field.setAccessibleDescription(f"{outcome} {caption}".strip())


class BatchSplit(QWidget):
    """See the module."""

    share_changed = Signal(str, int, str)       # "favorite" or "multiplier", value, unit

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPLIT_GAP)
        self._title = Overline("Split of the batch")
        column.addWidget(self._title)
        self.bar = _Bar()
        self.bar.pulled.connect(self._pulled)
        self.bar.stepped.connect(self._stepped)
        for which, edge in self.bar.edge.items():
            edge.valueChanged.connect(lambda value, w=which: self._told(w, value))
        column.addWidget(self.bar)
        self._asked: dict[str, tuple[int, str]] = {}
        self._split: Split | None = None
        self._size = 1              # Folders per run, which the shares are of
        self._rows = {which: _Share(which) for which in SHARES}
        for which, row in self._rows.items():
            column.addWidget(row)
            row.field.valueChanged.connect(lambda value, w=which: self._ask(w, value))
            row.unit.changed.connect(lambda index, w=which: self._turn(w, UNITS[index]))

    # -- what it shows

    def set_split(self, split: Split, config, *, counted: bool = True,
                  problem: bool = False) -> None:
        """Show `split` and the shares of `config` (the Rotator's Config) it was
        made from. Not `counted`: nobody has looked at the folders yet, so nothing
        is said of what there is. `problem`: the favorites cannot be read."""
        self._split = split
        batch = self._size = max(1, config.count)
        self._asked = {which: (getattr(config, f"{which}_share"), getattr(config, f"{which}_unit"))
                       for which in SHARES}
        longest = fmt.count(max(batch, *(value for value, _ in self._asked.values())))
        for which, (value, unit) in self._asked.items():
            self._rows[which].make_room(longest)
            self._rows[which].show_share(value, unit, batch)
            edge = self.bar.edge[which]
            edge.setAccessibleName(f"{NAMES[which]}, " + (
                "percent of the batch" if unit == "percent" else "number of wallpapers"))
            with QSignalBlocker(edge):
                edge.setRange(0, 100 if unit == "percent" else max(batch, value))
                edge.setValue(value)

        caption, warns = self._favorites_caption(split, problem) if counted else ("", False)
        self._rows[FAVORITE].show_outcome(f"= {fmt.count(split.favorites)}", caption, warns)
        caption, warns = self._multiplied_caption(split, batch - split.favorites) if counted else ("", False)
        sure = split.multiplied == split.multiplied_most
        self._rows[MULTIPLIER].show_outcome(
            f"{'=' if sure else '≥'} {fmt.count(split.multiplied)}", caption, warns)

        end = (batch - min(split.multiplied_asked, batch - split.favorites)) / batch
        most = split.batch_most - split.favorites - split.multiplied
        rest = rest_size(split)
        self.bar.go((min(split.favorites_asked / batch, end), end,
                     split.favorites / batch, (batch - split.multiplied) / batch),
                    (f"{rest} from the rest", rest) if most and counted else ("", ""))

    @staticmethod
    def _favorites_caption(split: Split, problem: bool) -> tuple[str, bool]:
        if problem:
            return "cannot be read", True
        if split.favorites == split.favorites_asked:
            return "", False
        ready = split.favorites_ready
        return f"only {fmt.count(ready)} in reserve" if ready else "none in reserve", True

    @staticmethod
    def _multiplied_caption(split: Split, room: int) -> tuple[str, bool]:
        most = split.multiplied_most
        if most == split.multiplied_asked:
            return "", False
        if most == room:
            return (f"room for {fmt.count(room)} only" if room else "no room left"), True
        ready = split.multiplied_ready
        return f"only {fmt.count(ready)} left" if ready else "no Remaining left", True

    def set_low(self, on: bool) -> None:
        """In a low window it is closer together, and without its title."""
        self._title.setVisible(not on)
        self.layout().setSpacing(theme.SPLIT_GAP_LOW if on else theme.SPLIT_GAP)

    def dragging(self) -> bool:
        return self.bar.held is not None

    # -- its parts, for a page and a test

    def field(self, which: str) -> SpinBox:
        return self._rows[which].field

    def unit(self, which: str) -> SegmentedControl:
        return self._rows[which].unit

    def edge(self, which: str) -> QSlider:
        return self.bar.edge[which]

    def outcome(self, which: str) -> str:
        return self._rows[which].outcome.text()

    def caption(self, which: str) -> str:
        return self._rows[which].caption.text()

    def warns(self, which: str) -> bool:
        return self._rows[which].caption.tone() == "warn"

    # -- what the user asks for

    def _ask(self, which: str, value: int, unit: str | None = None) -> None:
        asked = (value, unit or self._asked[which][1])
        if asked != self._asked[which]:
            self._asked[which] = asked
            self.share_changed.emit(which, *asked)

    def _turn(self, which: str, unit: str) -> None:
        """The same number of wallpapers in the other unit; when that is no whole
        percent, the next one above."""
        value, old = self._asked[which]
        batch = self._size
        wanted = share_size(value, old, batch)
        if unit == "percent":
            wanted = next(p for p in range(101) if share_size(p, unit, batch) >= wanted)
        self._ask(which, wanted, unit)

    def _reach(self, which: str) -> int:
        """How far an edge can go, in its unit: the Multiplier's to the favorites."""
        batch = self._size
        room = batch if which == FAVORITE else batch - self._split.favorites
        return 100 * room // batch if self._asked[which][1] == "percent" else room

    def _pulled(self, which: str, at: float) -> None:
        whole = 100 if self._asked[which][1] == "percent" else self._size
        share = at if which == FAVORITE else 1 - at
        self._ask(which, min(int(share * whole + 0.5), self._reach(which)))

    def _stepped(self, which: str, by: float) -> None:
        # from where the edge is, whatever was asked
        self._move(which, min(self._asked[which][0], self._reach(which)) + by)

    def _told(self, which: str, value: int) -> None:
        """A screen reader set the slider's value."""
        self._move(which, value)
        edge = self.bar.edge[which]
        with QSignalBlocker(edge):
            edge.setValue(self._asked[which][0])

    def _move(self, which: str, to: float) -> None:
        reach = self._reach(which)
        to = max(0, min(reach, to))
        if to != min(self._asked[which][0], reach):
            self._ask(which, int(to))

    def keyPressEvent(self, event) -> None:     # noqa: N802 - Qt's name
        # Enter ends the typing here; in a dialog it would go on to its default button.
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            event.accept()
        else:
            super().keyPressEvent(event)


def rest_size(split: Split) -> str:
    """How many the shares leave to the rest: `160`, `50–55`, or `up to 168` where
    that depends on which favorites are drawn."""
    least, most = split.rest, split.batch_most - split.favorites - split.multiplied
    if split.multiplied != split.multiplied_most:
        return f"up to {fmt.count(most)}"
    return fmt.count(most) if least == most else f"{fmt.count(least)}–{fmt.count(most)}"
