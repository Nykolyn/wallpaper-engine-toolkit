"""The desktop widget's glass: the smoke, the light that travels in it, the fills,
the rims and the heart.

The light is the one animation that runs all day, in a process of low priority, so
nothing here is drawn twice. A `Glass` is what one monitor's lenses need, as
pictures: the smoke below the light, the light itself (`tide`), and the fills and
rims above it. A tick lays them over each other again with the light a little
further on, under the clip of the lenses. `Living` says where the light is and
how strong, from the milliseconds it is told.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import NamedTuple

from PySide6.QtCore import QByteArray, QEasingCurve, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtSvg import QSvgRenderer

from . import animations, theme
from .dither import NOISE, dithered
from .tray_icon import FINISHED, PAUSED

# Measured on the design mock-ups, in rear-lens widths: the front lens's offset
# and size, and both corner radii.
FRONT_AT, FRONT_SIZE = (.41, .52), (1.12, .83)
BACK_RADIUS, FRONT_RADIUS = .24, .23
SHADOW = .045           # of a compact edge, left clear around the lenses for their shadow
LIT_RIM = .022          # of that edge: the band round a favorite's lens
ROW_LENS = QPoint(12, 10)       # an expanded row's lens in its row
ROW_INSET, ROW_RADIUS = (6, 4), 20      # a favorite's row in the panel
ROW_GLOW = 330
ROW_HEART, ROW_GLYPH = QPointF(112, 78), 14     # before the wallpaper's name
GLYPH = .13             # a compact heart, of the widget's edge

# How strong the light is in a lens and in a favorite's row; at rest, half of it,
# and next to nothing under a finished playlist's green.
LENS_LIGHT, ROW_LIGHT, AT_REST, FINISHED_LIGHT = .90, .80, .5, .25
# Where the light is: how far its hues keep from the deep one, and one loop's way
# across, in widths of the glass.
PLACES = {"lens": (1.0, 1.02), "rowLens": (.86, .72), "row": (.62, .72)}
STILL = .20             # the place in the loop that a light which never moves rests at
MAX_STEP = 250          # ms: the longest a tick counts, so a computer that slept does not jump
KEPT = 16               # pictures of each kind kept; a lens no longer shown leaves its own behind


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


# ---- the light --------------------------------------------------------------------------------

def _soft(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor.fromRgbF(*(x + (y - x) * t for x, y in zip(a.getRgbF()[:3], b.getRgbF()[:3])))


def _swell(t: float, hues) -> QColor:
    """The hue at `t` of a loop: a slow rise through the three and a shorter, still
    soft fall. The short side is the front, so a still picture shows the direction."""
    first, middle, last = hues
    t %= 1
    if t < .36:
        return _mix(last, middle, _soft(t / .36))
    return _mix(middle, first, _soft((t - .36) / .32)) if t < .68 else _mix(first, last, _soft((t - .68) / .32))


@lru_cache(maxsize=KEPT)
def tide(family: str, shape: str, size: int, dpr: float, place: str = "lens") -> QPixmap:
    """The light of a `family` (favorite or plain) for glass `size` px wide, opaque
    and in device pixels. A `strip` is one loop's way across, and is tiled; a
    `cone` holds two loops round its middle, and is turned."""
    names = ("coral", "rose", "plum", "warmDeep") if family == "favorite" else ("teal", "indigo", "lilac", "coolDeep")
    *hues, deep = (theme.color(f"widget.tide.{name}") for name in names)
    depth, across = PLACES[place]
    hues = [_mix(deep, hue, depth) for hue in hues]
    if shape == "strip":
        image = QImage(round(size * across * dpr), NOISE, QImage.Format_RGBA64_Premultiplied)
        ground = QLinearGradient(0, 0, image.width(), 0)
        loops = 1
    else:
        side = round(size * 1.04 * dpr)
        image = QImage(side, side, QImage.Format_RGBA64_Premultiplied)
        ground = QConicalGradient(side / 2, side / 2, 0)
        loops = -2                      # Qt counts a cone's angle against the clock
    for step in range(101):
        ground.setColorAt(step / 100, _swell(step / 100 * loops, hues))
    painter = QPainter(image)
    painter.fillRect(image.rect(), QBrush(ground))
    if shape == "cone":                 # the hues meet in one tone under the digits
        middle = QRadialGradient(side / 2, side / 2, side / 2 * .42)
        for step in range(17):
            tone = QColor(hues[1])
            tone.setAlphaF(1 - _soft(step / 16))
            middle.setColorAt(step / 16, tone)
        painter.fillRect(image.rect(), QBrush(middle))
    painter.end()
    return QPixmap.fromImage(dithered(image))


class Living:
    """Where one monitor's light is in its loop, and how awake it is. It eases to
    rest and on again over TIDE_EASE, and dims as it slows."""

    def __init__(self, phase: float = 0.0):
        self.phase = phase
        self._pace = 0.0

    @property
    def strength(self) -> float:
        return _soft(self._pace)

    def settle(self, moving: bool) -> None:
        """There at once: nobody saw it get there, or motion is off."""
        self._pace = float(moving)

    def advance(self, ms: int, moving: bool) -> bool:
        """`ms` later. False once it is at rest."""
        ms = min(ms, MAX_STEP)
        step = ms / animations.TIDE_EASE
        self._pace = min(1.0, self._pace + step) if moving else max(0.0, self._pace - step)
        self.phase = (self.phase + self.strength * ms / animations.TIDE_LOOP) % 1
        return moving or self._pace > 0


# ---- the parts that stand still ---------------------------------------------------------------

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


def _radial(name, centre, radius) -> QBrush:
    light = QRadialGradient(centre, radius)
    for position, value in theme.GRADIENTS[name]:
        light.setColorAt(position, theme.parse(value))
    return QBrush(light)


def _edge(painter, rect, radius, brush, width, inset=None, dashes=None):
    inset = width / 2 if inset is None else inset
    pen = QPen(brush, width)
    if dashes:
        pen.setDashPattern([dashes / width] * 2)
        pen.setCapStyle(Qt.FlatCap)
    painter.strokePath(_rounded(rect, radius, inset), pen)


def paint_panel(painter, rect):
    """The expanded widget's panel."""
    path = _rounded(rect, 27)
    painter.fillPath(path, theme.color("widget.glass"))
    painter.fillPath(path, QBrush(theme.gradient("widget.panelSheen", rect)))
    _edge(painter, rect, 27, theme.color("widget.panelEdge"), 1)


def _shadow(painter, path, depth, keep_out=None):
    """A soft shadow outside a lens only: translucent glass must not darken itself."""
    area = QPainterPath()
    area.addRect(path.boundingRect().adjusted(-2 * depth, -2 * depth, 2 * depth, 2 * depth))
    area = area.subtracted(path if keep_out is None else path.united(keep_out))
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
    """All that the glass of one monitor shows. `lit` is a favorite, None not known;
    `shares` are the fills of the rear and front lens, or the outer and inner ring."""
    design: str
    edge: int                   # the square its lenses are in
    lit: bool | None
    state: str
    shares: tuple[float | None, float | None]
    row: tuple[int, int] | None = None      # an expanded row's size


def _body(painter, rect, radius, lit, lamp, reach):
    path = _rounded(rect, radius)
    painter.fillPath(path, theme.color("widget.lit" if lit else "widget.lens"))
    if lit:
        painter.fillPath(path, _radial("widget.glow", lamp, reach))
    painter.fillPath(path, QBrush(theme.gradient("widget.sheen", rect)))


def _outside(edge, path) -> QPainterPath:
    area = QPainterPath()
    area.addRect(QRectF(0, 0, edge, edge))
    return area.subtracted(path)


def _smoke(painter, design, edge, lit, lamp):
    """The lenses below their light; the rear one ends where the front one begins."""
    *rear, (front, radius) = outlines(design, edge)
    front_path = _rounded(front, radius)
    for rect, round_ in rear:
        painter.save()
        painter.setClipPath(_outside(edge, front_path), Qt.IntersectClip)
        _shadow(painter, _rounded(rect, round_), edge * SHADOW * .85)
        _body(painter, rect, round_, lit, lamp, edge)
        painter.restore()
    if not rear:
        _shadow(painter, front_path, edge * SHADOW * .85)
    _body(painter, front, radius, lit, lamp, edge)


def _plate(painter, width, height, lit):
    """A favorite's row, lit from its heart; a broken edge while that is not known."""
    left, top = ROW_INSET
    rect = QRectF(left, top, width - 2 * left, height - 2 * top)
    if lit:
        painter.fillPath(_rounded(rect, ROW_RADIUS), _radial("widget.rowGlow", ROW_HEART, ROW_GLOW))
        _edge(painter, rect, ROW_RADIUS, theme.color("widget.row.edge"), 1.5)
    else:
        _edge(painter, rect, ROW_RADIUS, theme.color("widget.row.unknown"), 1.5, dashes=4)


@lru_cache(maxsize=KEPT)
def _below(design, edge, lit, row, dpr) -> tuple[QPixmap | None, QPixmap]:
    """The pictures below the light: the row, where it says something, and the
    smoke of the lenses."""
    lamp = _lamp(design, edge, row)
    plate = None if row is None or lit is False else picture(*row, dpr, lambda painter: _plate(painter, *row, lit))
    return plate, picture(edge, edge, dpr, lambda painter: _smoke(painter, design, edge, lit, lamp))


def _lamp(design, edge, row) -> QPointF:
    """The heart, seen from the lenses' square: where a favorite's glow begins."""
    return ROW_HEART - QPointF(ROW_LENS) if row else heart_at(design, edge)


# ---- the parts above the light ----------------------------------------------------------------

def _fill_edge(rect, fraction):
    if fraction is None or fraction <= 0:
        return 0.0
    if fraction >= 1:
        return rect.right() + 1
    return rect.left() + rect.width() * fraction


def _fill(painter, rect, radius, fraction, colour, alphas, inset):
    """Tint a lens from the left up to its share of progress, and darken what is
    still to come a little, so that the edge between them holds on any light."""
    edge = _fill_edge(rect.adjusted(inset, inset, -inset, -inset), fraction) or rect.left()
    tint = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    for stop, alpha in zip((0, 1), alphas):
        colour.setAlphaF(alpha)
        tint.setColorAt(stop, colour)
    for left, right, brush, within in ((rect.left(), edge, QBrush(tint), inset),
                                       (edge, rect.right(), QBrush(theme.color("widget.rest")), .5)):
        if right > left:
            painter.save()
            painter.setClipRect(QRectF(left, rect.top(), right - left, rect.height()), Qt.IntersectClip)
            painter.fillPath(_rounded(rect, radius, within), brush)
            painter.restore()


def _rim(painter, rect, radius, look, lamp):
    """Lit: a band of its own that no fill reaches. Plain: a hairline. Not known:
    the hairline is broken."""
    if look.lit:
        _edge(painter, rect, radius, _radial("widget.rim", lamp, look.edge), _band(look))
        _edge(painter, rect, radius, theme.color("widget.edge.lit"), 1)
    elif look.lit is None:
        _edge(painter, rect, radius, theme.color("widget.edge.unknown"), 1.5, dashes=5)
    else:
        _edge(painter, rect, radius, theme.color("widget.edge"), 1)


def _band(look) -> float:
    return max(2.0, look.edge * LIT_RIM) if look.lit else 1.0


def _ring(painter, rect, fraction, colour, width):
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(theme.color("widget.track"), width))
    painter.drawEllipse(rect)
    if fraction is not None and fraction > 0:
        painter.setPen(QPen(colour, width, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect, 90 * 16, -round(360 * 16 * min(1.0, fraction)))


def _above(painter, look, lamp):
    """The fills or the rings, and the rims."""
    tones = ("widget.outer", "widget.inner")
    if look.state == PAUSED:
        tones = ("text.lo", "text.lo")
    elif look.state == FINISHED and look.design != "rings":
        tones = ("ok", "ok")
    first, second = (theme.color(tone) for tone in tones)
    outer, inner = look.shares
    if look.design == "rings":
        lens = disc(look.edge)
        d = lens.width()
        for inset, share, colour, width in ((.066, outer, first, max(2.5, d * .02)),
                                            (.133, inner, second, max(2.2, d * .015))):
            _ring(painter, lens.adjusted(d * inset, d * inset, -d * inset, -d * inset), share, colour, width)
        _rim(painter, lens, d / 2, look, lamp)
        return
    (back, back_radius), (front, front_radius) = outlines(look.design, look.edge)
    front_path = _rounded(front, front_radius)
    veils = ((.27, .23), (.42, .32)) if look.state == FINISHED else ((.19, .18), (.30, .29))
    painter.save()
    painter.setClipPath(_outside(look.edge, front_path), Qt.IntersectClip)
    _fill(painter, back, back_radius, outer, first, veils[0], _band(look))
    _rim(painter, back, back_radius, look, lamp)
    painter.restore()
    _shadow(painter, front_path, look.edge * SHADOW * .85)
    _fill(painter, front, front_radius, inner, second, veils[1], _band(look))
    gloss = QRectF(front.left() + front.width() * .15, front.top() + front.height() * .075,
                   front.width() * .72, front.height() * .12)
    painter.fillPath(_rounded(gloss, gloss.height() / 2), theme.color("widget.gloss"))
    _rim(painter, front, front_radius, look, lamp)


class Glass:
    """The glass of one monitor as it is now, in pictures, and the light between them."""

    def __init__(self, look: Look, dpr: float):
        self.look, self.dpr = look, dpr
        design, edge, lit, _state, _shares, row = look
        self.width, self.height = row or (edge, edge)
        self._at = ROW_LENS if row else QPoint()
        self._plate, self._smoke = _below(design, edge, lit, row, dpr)
        self._above = picture(edge, edge, dpr, lambda painter: _above(painter, look, _lamp(design, edge, row)))
        family = "favorite" if lit else "plain"
        self._lens = lens_path(design, edge, .5).translated(QPointF(self._at))
        self._cone = design == "rings" and not row
        self._tide = tide(family, "cone" if self._cone else "strip", self.width, dpr, "rowLens" if row else "lens")
        self._row = None                # a favorite's row has a light of its own
        if row and lit:
            left, top = ROW_INSET
            self._row = _rounded(QRectF(left, top, self.width - 2 * left, self.height - 2 * top), ROW_RADIUS, 1.5)
            self._row_tide = tide(family, "strip", self.width, dpr, "row")

    @property
    def area(self) -> QRect:
        """What a tick changes, and a pixel more: at 150 % an edge ends between two."""
        return (self._row or self._lens).boundingRect().toAlignedRect().adjusted(-1, -1, 1, 1)

    def paint(self, painter: QPainter, living: Living) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        if self._plate is not None:
            painter.drawPixmap(0, 0, self._plate)
        if self._row is not None:
            self._light(painter, living, self._row, self._row_tide, ROW_LIGHT, ROW_LIGHT * AT_REST)
        painter.drawPixmap(self._at, self._smoke)
        # Green comes at once, and the light goes with it: white is not 4.5:1 over both.
        awake, rest = ((FINISHED_LIGHT, FINISHED_LIGHT) if self.look.state == FINISHED
                       else (LENS_LIGHT, LENS_LIGHT * AT_REST))
        self._light(painter, living, self._lens, self._tide, awake, rest, self._cone)
        painter.drawPixmap(self._at, self._above)

    def _light(self, painter, living, path, light, awake, rest, cone=False):
        painter.save()
        painter.setClipPath(path, Qt.IntersectClip)
        painter.setOpacity(rest + (awake - rest) * living.strength)
        if cone:
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.translate(path.boundingRect().center())
            painter.rotate(180 * living.phase)          # it holds two loops
            painter.scale(1 / self.dpr, 1 / self.dpr)
            painter.drawPixmap(QPointF(-light.width() / 2, -light.height() / 2), light)
        else:
            painter.scale(1 / self.dpr, 1 / self.dpr)   # whole device pixels: a copy, not a transform
            period = light.width()
            start = round(self.width * self.dpr / 2 + living.phase * period)
            painter.drawTiledPixmap(QRect(0, 0, math.ceil(self.width * self.dpr), math.ceil(self.height * self.dpr)),
                                    light, QPoint(-start % period, 0))
        painter.restore()

    def still(self, living: Living) -> QPixmap:
        """All of it as one picture."""
        found = QPixmap(math.ceil(self.width * self.dpr), math.ceil(self.height * self.dpr))
        found.setDevicePixelRatio(self.dpr)
        found.fill(Qt.transparent)
        painter = QPainter(found)
        self.paint(painter, living)
        painter.end()
        return found


# ---- the heart ----------------------------------------------------------------------------------

# The kit's `heart`, embedded for the reason tray_menu.py gives for its icons;
# tests/test_widget_living.py fails if the two part.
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


@lru_cache(maxsize=4 * KEPT)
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
_SPREAD = animations.bezier((.45, .15), (.45, 1.0))
_PULL = animations.bezier((.5, 0.0), (.5, 1.0))
_FADE = QEasingCurve(QEasingCurve.OutQuad)
_CROSS = QEasingCurve(QEasingCurve.InOutSine)
_SHAKES = (0, -2.5, 2.5, -2, 1.5, 0)    # px, evenly spaced
_FILLS = 240                            # ms in which an added heart is full
_PULLED = 340                           # and in which a refused light is back in it


class Change:
    """One look of the glass becoming another, over the last picture of the old one.

    add: the light leaves the heart and fills the glass. remove: the glass cools
    evenly and the heart drains, in half the time. refused: the light goes back
    the way it came, and the heart shakes its head. quiet: nobody asked, one even
    cross-fade."""

    DURATIONS = {"add": animations.GLASS_ADD, "remove": animations.GLASS_REMOVE,
                 "refused": animations.GLASS_REFUSED, "quiet": animations.GLASS_QUIET}

    def __init__(self, kind: str, before: QPixmap, was_lit: bool, heart=None):
        """`before` and `heart` are what is on screen: a change taken back half-way
        goes on from there."""
        self.kind, self.before, self.ms = kind, before, 0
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
            t = _CROSS.valueForProgress(self.ms / animations.GLASS_QUIET)
            end = (1.0, 1.0, 0.0) if lit else (0.0, scale, drained)
            if lit and not shown:
                scale = 1.0                     # it fades in, it does not grow
        elif lit:
            t, end = _EASE.valueForProgress(min(1.0, self.ms / _FILLS)), (1.0, 1.0, 0.0)
        else:
            t, end = _FADE.valueForProgress(min(1.0, self.ms / animations.GLASS_REMOVE)), (shown, scale, 1.0)
        return (*(a + (b - a) * t for a, b in zip((shown, scale, drained), end)), shift * (1 - t) + self._shake())

    def picture(self, glass: Glass, living: Living) -> QPixmap:
        """The glass at this moment of the change."""
        after, lit = glass.still(living), bool(glass.look.lit)
        backwards = self.kind == "remove" or self.kind == "refused" and not lit
        ground, top = (after, self.before) if backwards else (self.before, after)
        # Both are translucent: the one replaces the other rather than lying over it.
        row = QPixmap(ground)
        inner = QPainter(row)
        inner.setRenderHint(QPainter.Antialiasing)
        inner.setCompositionMode(QPainter.CompositionMode_Source)
        if self.kind == "quiet":
            inner.setOpacity(_CROSS.valueForProgress(self.ms / animations.GLASS_QUIET))
        elif self.kind == "remove":
            inner.setOpacity(1 - _FADE.valueForProgress(self.ms / animations.GLASS_REMOVE))
        else:
            design, edge = glass.look.design, glass.look.edge
            lamp = ROW_HEART if glass.look.row else heart_at(design, edge)
            reach = 270 if glass.look.row else edge * (.78 if design == "rings" else .96)
            spread = (_SPREAD.valueForProgress(self.ms / animations.GLASS_ADD) if not backwards
                      else 1 - _PULL.valueForProgress(min(1.0, self.ms / _PULLED)))
            circle = QPainterPath()
            circle.addEllipse(lamp, reach * spread, reach * spread)
            inner.setClipPath(circle)
        inner.drawPixmap(0, 0, top)
        inner.end()
        return row
