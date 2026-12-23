"""The favorite's mark: the heart a `MarkCell` draws in a Table and on a
ThumbGrid's card, the light behind a favorite's name, and the short animation
of a change.

What a mark says is one of the favorites service's states, a plain string:
`on`, `off`, `unknown` (Steam's list was never read), `saving-` and `refused-`
before the value shown. Each has a shape of its own, so none needs its colour:
full, hollow, dotted, an arc round it, a "!" on it.

Everything at rest is a picture made once and copied after. An animation is two
tiles of the row (`blend`: the look it had, the look it gets) and the heart's
prepared `frames`; `MarkPlayer` is the timer that asks for the few repaints.
"""
from __future__ import annotations

import math
import time
from typing import Callable, Sequence

from PySide6.QtCore import QByteArray, QEasingCurve, QObject, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

from ... import animations, theme
from . import icons

KEY = "favorite"        # what a click on the mark reports

# The last three are the ground an animation's frames are drawn over: a
# favorite's row with the heart still hollow, and either row with no heart.
STATES = ("off", "on", "unknown", "saving-on", "saving-off", "refused-on", "refused-off",
          "lit", "bare-on", "bare-off")

DURATIONS = {"add": animations.MARK_ADD, "remove": animations.MARK_REMOVE,
             "refused": animations.MARK_REFUSED}


def is_on(state: str) -> bool:
    return state in ("on", "lit") or state.endswith("-on")


def tip(state: str) -> str:
    """What the mark's tool tip says where the page has nothing better."""
    if state == "unknown":
        return "Not known yet: Steam's list has not been read"
    if state.startswith("saving"):
        return "Saving to Steam…"
    if state.startswith("refused"):
        return "Steam refused the last change. Click to try again"
    return "Remove from favorites" if is_on(state) else "Add to favorites"


def words(state: str) -> str:
    """The state as a screen reader says it."""
    if state == "unknown":
        return "favorite not known yet"
    return "favorite" if is_on(state) else "not a favorite"


# ---- the pictures ------------------------------------------------------------------------

_marks: dict[tuple, QPixmap] = {}
_frames: dict[tuple, list[QPixmap]] = {}
_edges: dict[tuple, QPixmap] = {}
_washes: dict[tuple, QPixmap] = {}
_lights: dict[tuple, QPixmap] = {}
WASHES = 12             # kept: a table shows about four, a resized one leaves its old widths


def _blank(width: float, height: float, dpr: float) -> QPixmap:
    pixmap = QPixmap(math.ceil(width * dpr), math.ceil(height * dpr))
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.transparent)
    return pixmap


def _heart(painter: QPainter, centre: QPointF, tone: str, *, full: bool = False,
           scale: float = 1.0, dotted: bool = False) -> None:
    side = theme.MARK_GLYPH * scale
    drawing = icons.svg("heartFull" if full else "heart", tone)
    if dotted:
        drawing = drawing.replace("<path ", '<path stroke-dasharray="1.6 2.3" ')
    QSvgRenderer(QByteArray(drawing.encode("utf-8"))).render(
        painter, QRectF(centre.x() - side / 2, centre.y() - side / 2, side, side))


def _paint_mark(painter: QPainter, centre: QPointF, state: str, look: str) -> None:
    if state.startswith("bare"):
        return
    on = is_on(state)
    hot = look != "default" and state != "unknown"
    box = QRectF(centre.x() - theme.MARK / 2, centre.y() - theme.MARK / 2, theme.MARK, theme.MARK)
    if hot:
        painter.setPen(Qt.NoPen)
        # A dark chip where buttons have a light one: a light one on a lit, hovered
        # row leaves the heart 2.2:1.
        painter.setBrush(theme.color("surface.press"))
        painter.drawRoundedRect(box, theme.R_MD, theme.R_MD)
    _heart(painter, centre, "favorite" if on or hot else "favorite.off", full=on and state != "lit",
           scale=theme.MARK_PRESSED if look == "pressed" and hot else 1.0, dotted=state == "unknown")
    if state.startswith("saving"):
        across, stroke, degrees = theme.MARK_RING
        painter.setPen(QPen(theme.color("favorite.name"), stroke, Qt.SolidLine, Qt.RoundCap))
        painter.setBrush(Qt.NoBrush)
        painter.drawArc(QRectF(centre.x() - across / 2, centre.y() - across / 2, across, across),
                        90 * 16, degrees * 16)       # on the side away from the name
    elif state.startswith("refused"):
        side = theme.MARK_BANG
        disc = QRectF(box.right() - side, box.bottom() - side, side, side)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color("warn"))
        painter.drawEllipse(disc)
        painter.setFont(theme.font("type.badge"))
        painter.setPen(theme.color("text.onAccent"))
        painter.drawText(disc, Qt.AlignCenter, "!")


def mark_pixmap(state: str, look: str, dpr: float) -> QPixmap:
    """The mark in its square (`theme.MARK`); `look` is default, hover or pressed."""
    key = (state, look, round(dpr, 3))
    found = _marks.get(key)
    if found is None:
        found = _marks[key] = _blank(theme.MARK, theme.MARK, dpr)
        painter = QPainter(found)
        painter.setRenderHint(QPainter.Antialiasing)
        _paint_mark(painter, QPointF(theme.MARK / 2, theme.MARK / 2), state, look)
        painter.end()
    return found


def thumb_edge(box: tuple[int, int, int], dpr: float) -> QPixmap:
    """The edge round a favorite's preview (`theme.THUMB`: width, height,
    radius), 1 px of it outside the box."""
    key = (box, round(dpr, 3))
    found = _edges.get(key)
    if found is None:
        width, height, radius = box
        found = _edges[key] = _blank(width + 2, height + 2, dpr)
        painter = QPainter(found)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(theme.color("favorite"), 2))
        painter.drawRoundedRect(QRectF(1, 1, width, height), radius, radius)
        painter.end()
    return found


def wash_pixmap(width: float, height: float, stops: Sequence[tuple[float, float]], rise: float,
                dpr: float, ground: str | None = None, strength: float = 1.0) -> QPixmap:
    """The light behind a favorite's name, `strength` of it, on `ground` (a
    colour token, the row's fill); `rise` px to reach full strength where it does
    not start at the row's own edge. Every row of a table has one size of it, so
    it is made once: a gradient painted per row cost scrolling a dozen calls into
    Qt."""
    key = (width, height, stops, rise, round(dpr, 3), ground, strength)
    found = _washes.get(key)
    if found is None:
        if len(_washes) >= WASHES:
            _washes.clear()
        found = _washes[key] = _blank(max(1, width), height, dpr)
        gradient = QLinearGradient(0, 0, found.width(), 0)
        if rise:
            first, *rest = stops
            stops = ((0.0, 0.0), (min(rise / max(1, width), 0.4), first[1]), *rest)
        for position, alpha in stops:
            gradient.setColorAt(position, theme.color("favorite.light", alpha * strength))
        strip = QPixmap.fromImage(_dithered(gradient, found.width(), ground))
        painter = QPainter(found)
        painter.scale(1 / dpr, 1 / dpr)
        painter.drawTiledPixmap(found.rect(), strip)
        painter.end()
    return found


_NOISE = 64             # px: the side of the noise's tile
_noise: QImage | None = None


def _dithered(gradient: QLinearGradient, width: int, ground: str | None) -> QImage:
    """A gradient across `width` device pixels, _NOISE of them high. A light this
    faint has some forty steps of alpha in eight bits, and its red, green and blue
    step in different places: wide bands with a cast of their own. So it is drawn
    in sixteen bits, its ground with it, noise of less than one step is added, and
    the high bytes are kept."""
    global _noise
    if _noise is None:
        levels = bytearray()
        for y in range(_NOISE):
            for x in range(_NOISE):     # interleaved gradient noise: even, and no pattern
                level = int(256 * (52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1) % 1))
                levels += bytes((level, 0)) * 4
        _noise = QImage(bytes(levels), _NOISE, _NOISE, _NOISE * 8,
                        QImage.Format_RGBA64_Premultiplied).copy()
    deep = QImage(width, _NOISE, QImage.Format_RGBA64_Premultiplied)
    deep.fill(theme.color(ground) if ground else Qt.transparent)
    painter = QPainter(deep)
    painter.fillRect(deep.rect(), QBrush(gradient))
    painter.setCompositionMode(QPainter.CompositionMode_Plus)
    painter.fillRect(deep.rect(), QBrush(_noise))
    painter.end()
    high = bytes(deep.constBits())[1::2]
    return QImage(high, width, _NOISE, width * 4, QImage.Format_RGBA8888_Premultiplied).copy()


def card_light(side: int, foot: float, radius: int, dpr: float) -> QPixmap:
    """The light under a card's preview, `side` px wide: `foot` px down from the
    preview, and up beside its round corners."""
    key = (side, foot, radius, round(dpr, 3))
    found = _lights.get(key)
    if found is None:
        found = _lights[key] = _blank(side, radius + foot, dpr)
        shape, preview = QPainterPath(), QPainterPath()
        shape.addRoundedRect(QRectF(0, -side, side, side + radius + foot), radius, radius)
        preview.addRoundedRect(QRectF(0, radius - side, side, side), radius, radius)
        painter = QPainter(found)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillPath(shape.subtracted(preview), Qt.black)
        painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
        painter.drawPixmap(0, 0, wash_pixmap(side, radius + foot, theme.MARK_WASH_CARD, 0, dpr))
        painter.end()
    return found


# ---- motion --------------------------------------------------------------------------------

_EASE = animations.ease()
_EASE_OUT = QEasingCurve(QEasingCurve.OutQuad)
_EASE_IN = QEasingCurve(QEasingCurve.InQuad)
_SHAKES = (0, -1, 1, -2 / 3, 2 / 3, 0)      # of MARK_SHAKE, evenly spaced
_LANDS = 300                                # ms in which an added heart comes to rest


def _paint_frame(painter: QPainter, centre: QPointF, how: str, ms: float, on: bool) -> None:
    """The heart `ms` into a change. Adding and removing leave the hollow heart
    to the row's tile, which knows whether the pointer is on it."""
    if how == "add":
        t = _EASE_OUT.valueForProgress(min(1.0, ms / _LANDS))
        grown = t / 0.42
        painter.setOpacity(min(1.0, grown))
        _heart(painter, centre, "favorite", full=True,
               scale=0.4 + 0.84 * grown if grown < 1 else 1.24 - 0.24 * (t - 0.42) / 0.58)
        t = _EASE.valueForProgress(ms / DURATIONS[how])
        painter.setOpacity(0.9 * (1 - t))
        unit = theme.MARK_GLYPH / 16 * (0.7 + 0.9 * t)
        painter.setPen(QPen(theme.color("favorite"), 1.2 * unit))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(centre, 7 * unit, 7 * unit)
    elif how == "remove":
        t = _EASE_IN.valueForProgress(ms / DURATIONS[how])
        painter.setOpacity(1 - t)
        _heart(painter, centre + QPointF(0, 5 * t), "favorite", full=True, scale=1 - 0.2 * t)
    else:
        at = ms / DURATIONS[how] * (len(_SHAKES) - 1)
        step = min(int(at), len(_SHAKES) - 2)
        shift = _SHAKES[step] + (_SHAKES[step + 1] - _SHAKES[step]) * (at - step)
        _paint_mark(painter, centre + QPointF(shift * theme.MARK_SHAKE, 0),
                    "refused-on" if on else "refused-off", "default")


def frames(how: str, size: int, dpr: float, on: bool = False) -> list[QPixmap]:
    """The heart's pictures through a change (`add`, `remove` or `refused`), one
    per tick, for a mark `size` px wide. Each is MARK_SHAKE wider on every side,
    to be drawn about the mark's middle. `on`: what a refused change went back to."""
    key = (how, size, round(dpr, 3), on)
    found = _frames.get(key)
    if found is None:
        found = []
        scale = size / theme.MARK
        side = size + 2 * theme.MARK_SHAKE * scale
        for ms in range(0, DURATIONS[how], animations.LoopDriver.FRAME):
            pixmap = _blank(side, side, dpr)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.scale(scale, scale)
            _paint_frame(painter, QPointF(side / scale / 2, side / scale / 2), how, ms, on)
            painter.end()
            found.append(pixmap)
        _frames[key] = found
    return found


def paint_heart_frame(painter: QPainter, centre: QPointF, how: str, ms: float, dpr: float,
                      on: bool = False) -> None:
    pictures = frames(how, theme.MARK, dpr, on)
    picture = pictures[min(int(ms / animations.LoopDriver.FRAME), len(pictures) - 1)]
    half = picture.deviceIndependentSize().width() / 2
    painter.drawPixmap(QPointF(centre.x() - half, centre.y() - half), picture)


def spread(left: float, right: float, centre: float, ms: float) -> QBrush:
    """How far the light of an added favorite has come between `left` and
    `right`, out from the heart, as a mask: opaque where it is, fading over
    MARK_FRONT at its front."""
    front = theme.MARK_FRONT
    t = max(0.01, _EASE.valueForProgress(min(1.0, ms / DURATIONS["add"])))
    before, after = (centre - left + front) * t, (right - centre + front) * t
    across = before + after
    full = QColor(0, 0, 0, round(255 * min(1.0, max(before, after) / front)))
    mask = QLinearGradient(centre - before, 0, centre + after, 0)
    mask.setColorAt(0.0, Qt.transparent)
    mask.setColorAt(min(before, front) / across, full)
    mask.setColorAt(1 - min(after, front) / across, full)
    mask.setColorAt(1.0, Qt.transparent)
    return QBrush(mask)


def reveal(light: QPixmap, centre: float, ms: float) -> QPixmap:
    """`light` as far as it has spread from `centre`."""
    shown = QPixmap(light)
    size = light.deviceIndependentSize()
    painter = QPainter(shown)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    painter.fillRect(QRectF(0, 0, size.width(), size.height()),
                     spread(0, size.width(), centre, ms))
    painter.end()
    return shown


def fade(how: str, ms: float) -> float:
    """How far a removed or refused change has gone over to its new look."""
    curve, duration = ((_EASE_OUT, DURATIONS[how]) if how == "remove" else (_EASE, animations.SLOW))
    return curve.valueForProgress(min(1.0, ms / duration))


def ends(how: str, on: bool) -> tuple[str, str]:
    """The states whose tiles a change goes between."""
    if how == "refused":
        return ("bare-off", "bare-on") if on else ("bare-on", "bare-off")
    return ("off", "lit") if how == "add" else ("lit", "off")


def blend(before: QPixmap, after: QPixmap, area: QRectF, centre: QPointF, how: str, ms: float,
          on: bool = False) -> QPixmap:
    """A row between two looks, in the cell `area` alone. The new look replaces
    the old rather than lying over it: both are translucent, and twice a hovered
    row's ground would flash."""
    row = QPixmap(before)
    dpr = before.devicePixelRatio()
    # Whole pixels, so that the cell is copied, and only what the row has of it.
    left, right = max(0, round(area.left() * dpr)), min(row.width(), round(area.right() * dpr))
    if right <= left:
        return row
    cell = QRect(left, 0, right - left, row.height())
    part = QRectF(left / dpr, 0, cell.width() / dpr, cell.height() / dpr)
    painter = QPainter(row)
    if how == "add":
        painter.setCompositionMode(QPainter.CompositionMode_DestinationOut)
        painter.fillRect(part, spread(part.left(), part.right(), centre.x(), ms))
        painter.setCompositionMode(QPainter.CompositionMode_Plus)
        painter.drawPixmap(part.topLeft(), reveal(after.copy(cell), centre.x() - part.left(), ms))
    else:
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        painter.setOpacity(fade(how, ms))
        painter.drawPixmap(part, after, QRectF(cell))
        painter.setOpacity(1.0)
    painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
    paint_heart_frame(painter, centre, how, ms, dpr, on)
    painter.end()
    return row


class MarkPlayer(QObject):
    """The marks of one view that are playing, by row, on one timer that runs
    only while there are any. `repaint(row)` repaints a row's mark and says
    whether it is on screen; one that is not ends there."""

    def __init__(self, view: QWidget, repaint: Callable[[int], bool]):
        super().__init__(view)
        self._view, self._repaint = view, repaint
        self._playing: dict[int, tuple[str, float]] = {}
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.setInterval(animations.LoopDriver.FRAME)
        self._timer.timeout.connect(self._tick)

    @property
    def running(self) -> bool:
        return self._timer.isActive()

    def play(self, row: int, how: str) -> None:
        if how not in DURATIONS:
            raise KeyError(f"no way {how!r} to play a mark; there are {', '.join(DURATIONS)}")
        self._playing.pop(row, None)
        if self._repaint(row) and animations.ENABLED and self._view.isVisible():
            self._playing[row] = (how, time.monotonic())
            self._timer.start()

    def at(self, row: int) -> tuple[str, float] | None:
        """(how, ms since it began) for a row whose mark plays."""
        found = self._playing.get(row)
        return found and (found[0], (time.monotonic() - found[1]) * 1000)

    def stop(self) -> None:
        self._playing.clear()
        self._timer.stop()

    def _tick(self) -> None:
        for row in list(self._playing):
            how, ms = self.at(row)
            if ms >= DURATIONS[how]:
                del self._playing[row]          # its last repaint is the row at rest
            if not self._repaint(row):
                self._playing.pop(row, None)
        if not self._playing:
            self._timer.stop()
