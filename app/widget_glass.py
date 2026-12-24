"""The desktop widget's glass and its heart.

The glass is the same for every wallpaper and stands still; the heart alone says
which one is a favorite, and it alone is animated, for the moment of a change.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import NamedTuple

from PySide6.QtCore import QByteArray, QEasingCurve, QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtSvg import QSvgRenderer

from . import animations, theme
from .dither import dithered
from .tray_icon import FINISHED, PAUSED

# Measured on the design mock-ups, in rear-lens widths: the front lens's offset
# and size, and both corner radii.
FRONT_AT, FRONT_SIZE = (.41, .52), (1.12, .83)
BACK_RADIUS, FRONT_RADIUS = .24, .23
SHADOW = .045           # of a compact edge, left clear around the lenses for their shadow
ROW_LENS = QPointF(12, 10)       # an expanded row's lens in its row
ROW_INSET, ROW_RADIUS = (6, 4), 20      # the keyboard's ring round a row
ROW_HEART, ROW_GLYPH = QPointF(112, 78), 14     # before the wallpaper's name
GLYPH = .13             # a compact heart, of the widget's edge

KEPT = 64               # pictures of hearts kept


def is_lit(favorite: str) -> bool | None:
    """Whether a state of the favorites service shows a favorite; None is not known."""
    return None if favorite == "unknown" else favorite == "on" or favorite.endswith("-on")


# ---- where things are ---------------------------------------------------------------------

def lenses(size) -> tuple[QRectF, QRectF]:
    """The rear and the front lens of the Rectangles in a square of `size`."""
    margin = size * SHADOW
    unit = (size - 2 * margin) / (FRONT_AT[0] + FRONT_SIZE[0])
    top = (size - (FRONT_AT[1] + FRONT_SIZE[1]) * unit) / 2
    back = QRectF(margin, top, unit, unit)
    front = QRectF(margin + FRONT_AT[0] * unit, top + FRONT_AT[1] * unit,
                   FRONT_SIZE[0] * unit, FRONT_SIZE[1] * unit)
    return back, front


def disc(size) -> QRectF:
    """The lens of the Rings."""
    margin = size * SHADOW
    return QRectF(margin, margin * .6, size - 2 * margin, size - 2 * margin)


def outlines(design, size) -> list[tuple[QRectF, float]]:
    """Each lens of a design with its corner radius, the front one last."""
    if design == "rings":
        return [(disc(size), disc(size).width() / 2)]
    back, front = lenses(size)
    return [(back, back.width() * BACK_RADIUS), (front, back.width() * FRONT_RADIUS)]


def lens_path(design, size, inset=0.0) -> QPainterPath:
    path = QPainterPath()
    for rect, radius in outlines(design, size):
        path = path.united(_rounded(rect, radius, inset))
    return path


def heart_at(design, size) -> QPointF:
    """The heart's middle in a compact widget: the pocket of the rear lens, or the
    foot of the circle."""
    if design == "rings":
        lens = disc(size)
        return QPointF(size / 2, lens.top() + lens.height() * .765)
    back, _front = lenses(size)
    return QPointF(back.left() + back.width() * .215, back.top() + back.height() * .755)


def _rounded(rect, radius, inset=0.0) -> QPainterPath:
    path = QPainterPath()
    radius = max(0.0, radius - inset)
    path.addRoundedRect(rect.adjusted(inset, inset, -inset, -inset), radius, radius)
    return path


# ---- the glass ------------------------------------------------------------------------------------

def picture(width, height, dpr, paint) -> QPixmap:
    """What `paint(painter)` draws, as a picture with soft gradients."""
    image = QImage(math.ceil(width * dpr), math.ceil(height * dpr), QImage.Format_RGBA64_Premultiplied)
    image.setDevicePixelRatio(dpr)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    paint(painter)
    painter.end()
    return QPixmap.fromImage(dithered(image))


def _rim(painter, rect, radius, tone="widget.edge"):
    painter.strokePath(_rounded(rect, radius, .5), QPen(theme.color(tone), 1))


def paint_panel(painter, rect):
    """The expanded widget's panel."""
    path = _rounded(rect, 27)
    painter.fillPath(path, theme.color("widget.glass"))
    painter.fillPath(path, QBrush(theme.gradient("widget.panelSheen", rect)))
    _rim(painter, rect, 27, "widget.panelEdge")


def _shadow(painter, path, depth):
    """A soft shadow outside a lens only: translucent glass must not darken itself."""
    area = QPainterPath()
    area.addRect(path.boundingRect().adjusted(-2 * depth, -2 * depth, 2 * depth, 2 * depth))
    area = area.subtracted(path)
    painter.save()
    painter.setClipPath(area, Qt.IntersectClip)
    painter.setBrush(Qt.NoBrush)
    cast = path.translated(0, depth * .35)
    # Nested strokes add up to a shadow that fades linearly over `depth`.
    for step in range(6, 0, -1):
        painter.setPen(QPen(QColor(0, 0, 0, 13), 2 * depth * step / 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPath(cast)
    painter.restore()


class Look(NamedTuple):
    """All that the glass of one monitor shows. `shares` are the fills of the rear
    and front lens, or the outer and inner ring."""
    design: str
    edge: int                   # the square its lenses are in
    state: str
    shares: tuple[float | None, float | None]


def _body(painter, rect, radius):
    path = _rounded(rect, radius)
    painter.fillPath(path, theme.color("widget.lens"))
    painter.fillPath(path, QBrush(theme.gradient("widget.sheen", rect)))


def _outside(edge, path) -> QPainterPath:
    area = QPainterPath()
    area.addRect(QRectF(0, 0, edge, edge))
    return area.subtracted(path)


def _fill_edge(rect, fraction):
    if fraction is None or fraction <= 0:
        return 0.0
    if fraction >= 1:
        return rect.right() + 1
    return rect.left() + rect.width() * fraction


def _fill(painter, rect, radius, fraction, colour, alphas):
    """Tint a lens from the left up to its share of progress."""
    edge = _fill_edge(rect.adjusted(1, 1, -1, -1), fraction)
    if edge <= rect.left():
        return
    tint = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    for stop, alpha in zip((0, 1), alphas):
        colour.setAlphaF(alpha)
        tint.setColorAt(stop, colour)
    painter.save()
    painter.setClipRect(QRectF(rect.left(), rect.top(), edge - rect.left(), rect.height()), Qt.IntersectClip)
    painter.fillPath(_rounded(rect, radius, 1), QBrush(tint))
    painter.restore()


def _ring(painter, rect, fraction, colour, width):
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(theme.color("widget.track"), width))
    painter.drawEllipse(rect)
    if fraction is not None and fraction > 0:
        painter.setPen(QPen(colour, width, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect, 90 * 16, -round(360 * 16 * min(1.0, fraction)))


def _paint(painter, look):
    tones = ("widget.outer", "widget.inner")
    if look.state == PAUSED:
        tones = ("text.lo", "text.lo")
    elif look.state == FINISHED and look.design != "rings":
        tones = ("ok", "ok")
    first, second = (theme.color(tone) for tone in tones)
    outer, inner = look.shares
    depth = look.edge * SHADOW * .85
    if look.design == "rings":
        lens = disc(look.edge)
        d = lens.width()
        _shadow(painter, _rounded(lens, d / 2), depth)
        _body(painter, lens, d / 2)
        for inset, share, colour, width in ((.066, outer, first, max(2.5, d * .02)),
                                            (.133, inner, second, max(2.2, d * .015))):
            _ring(painter, lens.adjusted(d * inset, d * inset, -d * inset, -d * inset), share, colour, width)
        _rim(painter, lens, d / 2)
        return
    (back, back_radius), (front, front_radius) = outlines(look.design, look.edge)
    front_path = _rounded(front, front_radius)
    painter.save()              # the rear lens ends where the front one begins
    painter.setClipPath(_outside(look.edge, front_path), Qt.IntersectClip)
    _shadow(painter, _rounded(back, back_radius), depth)
    _body(painter, back, back_radius)
    _fill(painter, back, back_radius, outer, first, (.27, .23))
    _rim(painter, back, back_radius)
    painter.restore()
    _shadow(painter, front_path, depth)
    _body(painter, front, front_radius)
    _fill(painter, front, front_radius, inner, second, (.42, .32))
    gloss = QRectF(front.left() + front.width() * .15, front.top() + front.height() * .075,
                   front.width() * .72, front.height() * .12)
    painter.fillPath(_rounded(gloss, gloss.height() / 2), theme.color("widget.gloss"))
    _rim(painter, front, front_radius)


def lens_picture(look: Look, dpr: float) -> QPixmap:
    """The lenses of one monitor for one reading, without their words."""
    return picture(look.edge, look.edge, dpr, lambda painter: _paint(painter, look))


# ---- the heart ----------------------------------------------------------------------------------

# The kit's `heart`, embedded for the reason tray_menu.py gives for its icons;
# tests/test_widget_marks.py fails if the two part.
HEART = "M8 13.7C3.4 10.5 1.7 8.2 1.7 5.7A3.25 3.25 0 0 1 8 4.5a3.25 3.25 0 0 1 6.3 1.2c0 2.5-1.7 4.8-6.3 8Z"
_BOX = 20               # its picture, of a 16 px drawing whose dark edge runs over
_HEART_PARTS = {
    "hollow": ('<path d="{d}" stroke="{key}" stroke-opacity="{shade}" stroke-width="4"/>'
               '<path d="{d}" stroke="{line}" stroke-width="1.5"/>'),
    # Four strokes and four gaps of its 39.45 px outline.
    "unknown": ('<path d="{d}" stroke="{key}" stroke-opacity="{shade}" stroke-width="4"/>'
                '<path d="{d}" stroke="{line}" stroke-width="1.7" stroke-linecap="butt"'
                ' stroke-dasharray="6.71 3.156" stroke-dashoffset="3.353"/>'),
    "full": '<path d="{d}" fill="{full}" stroke="{edge}" stroke-width="1.3"/>',
    "bang": '<path d="M8 6.3v2.4M8 11v.05" stroke="{line}" stroke-width="1.9"/>',
    "bangOnFull": '<path d="M8 6.3v2.4M8 11v.05" stroke="{ink}" stroke-width="1.9"/>',
}


@lru_cache(maxsize=KEPT)
def _heart(part: str, side: float, dpr: float) -> QPixmap:
    key = theme.color("widget.heart.key")
    body = _HEART_PARTS[part].format(
        d=HEART, key=key.name(), shade=key.alphaF(), full=theme.css("widget.heart"),
        edge=theme.css("widget.heart.edge"), ink=theme.css("widget.heart.ink"),
        line=theme.css("text.hi" if part == "bang" else "text.body"))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 {_BOX} {_BOX}" fill="none"'
           f' stroke-linejoin="round" stroke-linecap="round">{body}</svg>')
    across = side * _BOX / 16
    return picture(across, across, dpr, lambda painter: QSvgRenderer(QByteArray(svg.encode())).render(
        painter, QRectF(0, 0, across, across)))


def paint_heart(painter: QPainter, centre: QPointF, side: float, favorite: str, dpr: float,
                change: "Change | None" = None) -> None:
    """The mark: full, hollow, or broken while it is not known; with a "!" when
    Steam refused. `change` is what it is in the middle of."""
    lit = is_lit(favorite)
    half = side * _BOX / 32
    painter.save()
    shown, scale, drained, shift = change.heart(bool(lit)) if change else (float(bool(lit)), 1.0, 0.0, 0.0)
    painter.translate(centre + QPointF(shift, 0))
    painter.drawPixmap(QPointF(-half, -half), _heart("unknown" if lit is None else "hollow", side, dpr))
    if shown:
        painter.save()
        painter.setOpacity(shown)
        painter.setClipRect(QRectF(-half, -half + 2 * half * drained, 2 * half, 2 * half))
        painter.setRenderHint(QPainter.SmoothPixmapTransform, scale != 1)
        painter.scale(scale, scale)
        painter.drawPixmap(QPointF(-half, -half), _heart("full", side, dpr))
        painter.restore()
    if favorite.startswith("refused"):
        painter.drawPixmap(QPointF(-half, -half), _heart("bangOnFull" if lit else "bang", side, dpr))
    painter.restore()


# ---- a change -----------------------------------------------------------------------------------

_EASE = animations.ease()
_FADE = QEasingCurve(QEasingCurve.OutQuad)
_CROSS = QEasingCurve(QEasingCurve.InOutSine)
_SHAKES = (0, -2.5, 2.5, -2, 1.5, 0)    # px, evenly spaced


class Change:
    """The heart on its way from one state to another.

    add: it fills. remove: it drains. refused: it goes back, and shakes its head.
    quiet: nobody asked, one even cross-fade."""

    DURATIONS = {"add": animations.HEART_ADD, "remove": animations.HEART_REMOVE,
                 "refused": animations.HEART_REFUSED, "quiet": animations.HEART_QUIET}

    def __init__(self, kind: str, was_lit: bool, heart=None):
        """`heart` is what is on screen: a change taken back half-way goes on from there."""
        self.kind, self.ms = kind, 0
        self._heart = heart or (float(was_lit), 1.0 if was_lit else .3, 0.0, 0.0)

    @property
    def over(self) -> bool:
        return self.ms >= self.DURATIONS[self.kind]

    def _shake(self) -> float:
        if self.kind != "refused":
            return 0.0
        at = min(1.0, self.ms / self.DURATIONS["refused"]) * (len(_SHAKES) - 1)
        step = min(int(at), len(_SHAKES) - 2)
        return _SHAKES[step] + (_SHAKES[step + 1] - _SHAKES[step]) * (at - step)

    def heart(self, lit: bool) -> tuple[float, float, float, float]:
        """The full heart's opacity, size and how far it has drained from the top,
        and how far the whole heart is shaken aside."""
        shown, scale, drained, shift = self._heart
        if self.kind == "quiet":
            t = _CROSS.valueForProgress(self.ms / animations.HEART_QUIET)
            end = (1.0, 1.0, 0.0) if lit else (0.0, scale, drained)
            if lit and not shown:
                scale = 1.0                     # it fades in, it does not grow
        elif lit:
            t, end = _EASE.valueForProgress(min(1.0, self.ms / animations.HEART_ADD)), (1.0, 1.0, 0.0)
        else:
            t, end = _FADE.valueForProgress(min(1.0, self.ms / animations.HEART_REMOVE)), (shown, scale, 1.0)
        return (*(a + (b - a) * t for a, b in zip((shown, scale, drained), end)), shift * (1 - t) + self._shake())
