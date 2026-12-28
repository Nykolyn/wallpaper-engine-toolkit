"""What every kit widget is built on: the state model, and painting past its edges.

**The state model.** Every interactive kit widget has the design's five states:
default, hover (the pointer only), pressed, disabled, and a focus ring that
shows when the keyboard brought focus there — never after a click.
`Interactive` holds that logic once. Its `force_state` shows one state without
a pointer or a keyboard, for the kit preview and for snapshots; the app never
sets it.

**Painting outside.** CSS draws a box's shadow and its focus ring round the box
without either taking room in the layout. Qt clips every widget to its own
rectangle, so a kit widget that has to draw outside itself (a `Caster`) hands
that part to the *surface* behind it: the nearest GlassPanel, a scroll area's
viewport, or a widget `declare()`d one — the kit preview's page, and from the
shell step the window's backdrop. The surface draws those parts after its own
ground and before its children, which is where CSS puts them too.

A surface repaints only the strip round a widget whose outside changed, so
nothing here runs per frame.

It also holds the small pieces every module draws with: `label()`, `Glyph`,
`Elided` (one line cut with an ellipsis, which a QLabel cannot do),
`LiveDot` (the pulse of a job that runs) and `PopupBox` (what opens beside a
control and goes with a click elsewhere).
"""
from __future__ import annotations

import math
import weakref

import shiboken6
from PySide6.QtCore import (
    QEvent, QMargins, QObject, QPoint, QRect, QRectF, QSize, Qt, QVariantAnimation,
)
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QRegion
from PySide6.QtWidgets import (
    QAbstractScrollArea, QAbstractSpinBox, QComboBox, QLabel, QLayout, QSizePolicy, QWidget,
)

from ... import animations, theme
from . import icons
# `1 000`: thousands apart by a no-break space, as every count in the design
from .format import NBSP, count as grouped  # noqa: F401 - kit modules import them from here

STATES = (None, "hover", "pressed", "focus")


_SURFACE = "kitSurface"             # the dynamic property that marks a surface

_KEYBOARD_REASONS = (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
# Focus that comes back with the window or from a closed popup keeps whatever
# reason brought it the first time.
_RETURNING_REASONS = (Qt.ActiveWindowFocusReason, Qt.PopupFocusReason)


def token(spec: str | None) -> QColor:
    """A colour as the kit's state tables write it: a token, a token at part of
    its opacity (`accent/.3`), or None for nothing at all."""
    if spec is None:
        return QColor(0, 0, 0, 0)
    name, _, alpha = spec.partition("/")
    return theme.color(name, float(alpha) if alpha else None)


def mix(a: QColor, b: QColor, t: float) -> QColor:
    """`a` turning into `b`, `t` of the way, the way CSS blends a transition:
    in premultiplied colour, so fading in from nothing does not pass through grey."""
    if t <= 0:
        return QColor(a)
    if t >= 1:
        return QColor(b)
    aa, ba = a.alphaF(), b.alphaF()
    alpha = aa + (ba - aa) * t
    if alpha <= 0:
        return QColor(0, 0, 0, 0)

    def channel(x: float, y: float) -> float:
        return min(1.0, max(0.0, (x * aa + (y * ba - x * aa) * t) / alpha))

    out = QColor()
    out.setRgbF(channel(a.redF(), b.redF()), channel(a.greenF(), b.greenF()),
                channel(a.blueF(), b.blueF()), alpha)
    return out


class Fade:
    """A colour easing to a new value over motion.base, or changing at once
    when motion is off or the widget is not on screen.

    A button's fill is the one thing that moves when its state changes; its
    edge, text and geometry change at once, as the design's CSS has it.
    """

    def __init__(self, widget: QWidget, start: QColor):
        self._widget = widget
        self._from = QColor(start)
        self._to = QColor(start)
        self._t = 1.0
        self._animation = QVariantAnimation(widget)
        self._animation.setDuration(animations.BASE)
        self._animation.setEasingCurve(animations.ease())
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.valueChanged.connect(self._step)

    def value(self) -> QColor:
        return mix(self._from, self._to, self._t)

    @property
    def running(self) -> bool:
        return self._animation.state() == QVariantAnimation.Running

    def go(self, target: QColor, animate: bool = True) -> None:
        if target == self._to:
            return
        self._from = self.value()
        self._to = QColor(target)
        self._animation.stop()
        if animate and animations.ENABLED and self._widget.isVisible():
            self._t = 0.0
            self._animation.start()
        else:
            self._t = 1.0
            self._widget.update()

    def _step(self, value) -> None:
        self._t = float(value)
        self._widget.update()


LABEL_TONES = ("hi", "body", "mid", "lo", "ok", "warn", "danger", "info", "accent")


def label(text: str = "", type_token: str = "type.body", tone: str = "body",
          parent: QWidget | None = None) -> QLabel:
    """A QLabel in a type style and a text tone. The colour comes from the
    stylesheet's `QLabel[tone=…]` rules, not a stylesheet of its own."""
    if tone not in LABEL_TONES:
        raise KeyError(f"no label tone {tone!r}; there are {', '.join(LABEL_TONES)}")
    widget = QLabel(text, parent)
    widget.setFont(theme.font(type_token))
    widget.setProperty("tone", tone)
    return widget


def set_tone(widget: QLabel, tone: str) -> None:
    if tone not in LABEL_TONES:
        raise KeyError(f"no label tone {tone!r}; there are {', '.join(LABEL_TONES)}")
    if widget.property("tone") != tone:
        widget.setProperty("tone", tone)
        repolish(widget)


# The colour behind each label tone, for what paints its words itself; the
# stylesheet's QLabel[tone] rules say the same.
TONE_TOKENS = {"hi": "text.hi", "body": "text.body", "mid": "text.mid", "lo": "text.lo",
               "ok": "ok", "warn": "warn", "danger": "danger", "info": "info",
               "accent": "accent.hover"}


class Elided(QWidget):
    """One line of words in a type style and a tone, cut with an ellipsis
    where it runs out of room, and whole in its tool tip then.

    A QLabel cannot do this: it asks for its whole width, and a layout short
    of room squeezes whatever sits beside it instead — the count in a status
    line, the size at the end of a row. This one asks for its whole width but
    takes any it is given.
    """

    def __init__(self, text: str = "", type_token: str = "type.body", tone: str = "body",
                 parent: QWidget | None = None, *, mode: Qt.TextElideMode = Qt.ElideRight,
                 align: Qt.AlignmentFlag = Qt.AlignLeft):
        super().__init__(parent)
        self._font = theme.font(type_token)
        self._metrics = QFontMetricsF(self._font)
        self._mode, self._align = mode, align
        self._tone = "body"
        self._text = ""
        self.set_tone(tone)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.set_text(text)

    def text(self) -> str:
        return self._text

    def set_text(self, text: str) -> None:
        self._text = str(text)
        self.setAccessibleName(self._text)
        self.updateGeometry()
        self._tip()
        self.update()

    def tone(self) -> str:
        return self._tone

    def set_tone(self, tone: str) -> None:
        if tone not in TONE_TOKENS:
            raise KeyError(f"no label tone {tone!r}; there are {', '.join(TONE_TOKENS)}")
        self._tone = tone
        self.update()

    def shown_text(self) -> str:
        """The words as drawn at the current width, ellipsis and all."""
        return self._metrics.elidedText(self._text, self._mode, self.width())

    def is_elided(self) -> bool:
        return self.shown_text() != self._text

    def _tip(self) -> None:
        self.setToolTip(self._text if self.is_elided() else "")

    def sizeHint(self) -> QSize:                # noqa: N802 - Qt's name
        return QSize(math.ceil(self._metrics.horizontalAdvance(self._text)),
                     math.ceil(self._metrics.height()))

    def minimumSizeHint(self) -> QSize:         # noqa: N802 - Qt's name
        return QSize(math.ceil(self._metrics.horizontalAdvance("…")),
                     math.ceil(self._metrics.height()))

    def resizeEvent(self, event) -> None:       # noqa: N802 - Qt's name
        super().resizeEvent(event)
        self._tip()

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setFont(self._font)
        painter.setPen(theme.color(TONE_TOKENS[self._tone] if self.isEnabled()
                                   else "text.disabled"))
        painter.drawText(QRectF(self.rect()), self._align | Qt.AlignVCenter, self.shown_text())


class LiveDot(QWidget):
    """The dot that says a job is running: it pulses on the shared "pulse"
    clock while `live`, and stands still in its colour otherwise (and with
    Windows' animations off, where the words beside it say what is going on)."""

    def __init__(self, colour: str = "accent", parent: QWidget | None = None, *,
                 live: bool = True, size: int | None = None):
        super().__init__(parent)
        self._colour = colour
        self._live = False
        side = size or theme.LIVE_DOT
        self.setFixedSize(side, side)
        self.set_live(live)

    def colour(self) -> str:
        return self._colour

    def set_colour(self, colour: str) -> None:
        theme.color(colour)             # an unknown token fails here, not at paint time
        self._colour = colour
        self.update()

    def live(self) -> bool:
        return self._live

    def set_live(self, on: bool) -> None:
        self._live = bool(on)
        driver = animations.loop("pulse")
        if self._live:
            driver.subscribe(self)
        else:
            driver.unsubscribe(self)
        self.update()

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        dot = theme.color(self._colour)
        if self._live:
            dot.setAlphaF(dot.alphaF() * animations.loop("pulse").value())
        painter.setPen(Qt.NoPen)
        painter.setBrush(dot)
        painter.drawEllipse(QRectF(self.rect()))


class Glyph(QWidget):
    """One icon at a fixed size, drawn for the screen it is on."""

    def __init__(self, name: str, colour: str = "text.mid", size: int = 16,
                 parent: QWidget | None = None):
        super().__init__(parent)
        icons.svg(name)
        self._name, self._colour, self._size = name, colour, size
        self.setFixedSize(size, size)

    def set_icon(self, name: str, colour: str | None = None) -> None:
        icons.svg(name)
        self._name = name
        if colour is not None:
            self._colour = colour
        self.update()

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        if not self.isEnabled():
            painter.setOpacity(theme.DISABLED_OPACITY)
        painter.drawPixmap(0, 0, icons.pixmap(self._name, self._colour, self._size,
                                              self.devicePixelRatioF()))


def repolish(widget: QWidget) -> None:
    """Re-read the stylesheet after a property its rules select on has changed."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def alive(widget) -> bool:
    return widget is not None and shiboken6.isValid(widget)


# ---- surfaces ------------------------------------------------------------------

class _Filter(QObject):
    """Makes a widget that paints nothing of its own a surface: its casters'
    outside parts are drawn when it paints, before anything else it draws."""

    def __init__(self, widget: QWidget):
        super().__init__(widget)
        self.casters: list[weakref.ref] = []

    def eventFilter(self, watched, event) -> bool:      # noqa: N802 - Qt's name
        if event.type() == QEvent.Paint and self.casters:
            painter = QPainter(watched)
            paint(painter, watched, event.rect())
            painter.end()
        return False


def tab_stops(root: QWidget) -> list[QWidget]:
    """`root`'s widgets that Tab stops at, in the order its layouts set them
    out: down a column, along a row. Qt's own order is the order widgets were
    made in, which puts a row built later (a checklist's, a monitor's card)
    after everything else. Widgets in no layout follow their parent's laid-out
    ones. A spin box's or a combo box's line edit is the box's, not a stop."""
    stops: list[QWidget] = []
    seen: set[int] = set()

    def visit(widget: QWidget) -> None:
        if id(widget) in seen or widget.isWindow():
            return
        seen.add(id(widget))
        parent = widget.parentWidget()
        if widget.focusPolicy() & Qt.TabFocus and not isinstance(parent, (QAbstractSpinBox, QComboBox)):
            stops.append(widget)
        inside(widget)

    def walk(layout: QLayout) -> None:
        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item.widget() is not None:
                visit(item.widget())
            elif item.layout() is not None:
                walk(item.layout())

    def inside(widget: QWidget) -> None:
        if widget.layout() is not None:
            walk(widget.layout())
        for child in widget.children():
            if isinstance(child, QWidget):
                visit(child)

    inside(root)
    return stops


def chain_tabs(widgets: list[QWidget]) -> None:
    """Make Tab go through `widgets` in this order."""
    for first, second in zip(widgets, widgets[1:]):
        QWidget.setTabOrder(first, second)


def declare(widget: QWidget) -> None:
    """Make `widget` a surface that paints its casters itself: its paintEvent
    calls `paint(painter, self, event.rect())` after drawing its own ground."""
    if not widget.property(_SURFACE):
        widget._kit_casters = []
        widget.setProperty(_SURFACE, True)


def install(widget: QWidget) -> None:
    """Make a widget that draws nothing of its own (a viewport, a plain
    container) a surface, without changing its class."""
    if not widget.property(_SURFACE):
        widget.installEventFilter(_Filter(widget))
        widget.setProperty(_SURFACE, True)


def _casters(surface: QWidget) -> list[weakref.ref] | None:
    """The surface's casters, held weakly: a control taken off the page is not
    kept alive by the page having drawn its shadow once."""
    own = getattr(surface, "_kit_casters", None)
    if own is not None:
        return own
    found = surface.findChild(_Filter, options=Qt.FindDirectChildrenOnly)
    return found.casters if found is not None else None


def _is_viewport(widget: QWidget) -> bool:
    area = widget.parentWidget()
    return (isinstance(area, QAbstractScrollArea)
            and shiboken6.getCppPointer(area.viewport())[0]
            == shiboken6.getCppPointer(widget)[0])


def _find_surface(caster: QWidget) -> QWidget | None:
    w = caster.parentWidget()
    while w is not None:
        if w.property(_SURFACE):
            return w
        if _is_viewport(w):
            install(w)
            return w
        if w.isWindow():
            break
        w = w.parentWidget()
    # No surface on the way up: the widget's own parent becomes one. If that
    # parent paints an opaque ground of its own, the outside parts hide under it.
    parent = caster.parentWidget()
    if parent is not None:
        install(parent)
    return parent


def _area(caster: QWidget, surface: QWidget) -> QRect:
    """Where the caster draws, itself and its outside, in the surface's terms."""
    origin = caster.mapTo(surface, QPoint(0, 0))
    return QRect(origin, caster.size()).marginsAdded(caster.outside_margins())


def attach(caster: QWidget) -> None:
    """Find the caster's surface and register with it. Called on every show,
    so a widget that moved to another parent follows."""
    surface = _find_surface(caster)
    old = getattr(caster, "_kit_surface", None)
    if old is not None and surface is not None and alive(old) \
            and shiboken6.getCppPointer(old)[0] == shiboken6.getCppPointer(surface)[0]:
        return
    if alive(old):
        mine = _casters(old)
        if mine is not None:
            mine[:] = [ref for ref in mine if ref() is not caster]
    caster._kit_surface = surface
    caster._kit_area = None
    if surface is not None:
        casters = _casters(surface)
        if casters is not None and not any(ref() is caster for ref in casters):
            casters.append(weakref.ref(caster))


def refresh(caster: QWidget) -> None:
    """Repaint what the caster draws outside itself: where it was, and where it is."""
    surface = getattr(caster, "_kit_surface", None)
    if not alive(surface) or not alive(caster):
        return
    region = QRegion()
    last = getattr(caster, "_kit_area", None)
    if last is not None:
        region += last
    if surface.isAncestorOf(caster) and caster.isVisibleTo(surface):
        now = _area(caster, surface)
        _keep(caster, now)
        region += now
    if not region.isEmpty():
        surface.update(region)


def follow(caster: QWidget) -> None:
    """Call at the top of a caster's paintEvent. A widget does not hear about
    its parent moving; its own repaint is where that shows up."""
    surface = getattr(caster, "_kit_surface", None)
    if alive(surface) and surface.isAncestorOf(caster) \
            and getattr(caster, "_kit_area", None) != _area(caster, surface):
        refresh(caster)


def _edges(rect: QRect) -> tuple[int, int, int, int]:
    return rect.left(), rect.top(), rect.right(), rect.bottom()


def _misses(caster: QWidget, clip: tuple[int, int, int, int]) -> bool:
    """Whether the caster's area as last seen leaves `clip` alone: apart from
    it, or round it with `clip` inside the box clear of the corners (`_keep`).
    Plain Python on numbers kept from then: each call into Qt can wait for the
    GIL, and every caster on a surface is asked on every repaint of it. The
    area kept is current, because a caster that moves repaints, and `follow`
    then refreshes it."""
    kept = getattr(caster, "_kit_edges", None)
    if kept is None or getattr(caster, "_kit_area", None) is None:
        return False
    (left, top, right, bottom), bands = kept
    x0, y0, x1, y1 = clip
    if x1 < left or x0 > right or y1 < top or y0 > bottom:
        return True
    return any(l <= x0 and t <= y0 and x1 <= r and y1 <= b for l, t, r, b in bands)


def _keep(caster: QWidget, area: QRect) -> None:
    """Remember where the caster draws, and the parts of its box clear of its
    corners: shadows and focus rings are drawn outside the box, but rounded
    corners leave room for some inside its rectangle. No corner is rounder than
    R_XL, or than half the box's shorter side (a pill), and 2 px more is clear
    of it. A table scrolling inside a panel repaints only there, and skipping
    the panel's shadow saves a dozen calls into Qt on every step."""
    caster._kit_area = area
    box = area.marginsRemoved(caster.outside_margins())
    corner = math.ceil(min(theme.R_XL, min(box.width(), box.height()) / 2)) + 2
    caster._kit_edges = (_edges(area), (_edges(box.adjusted(0, corner, 0, -corner)),
                                        _edges(box.adjusted(corner, 0, -corner, 0))))


def paint(painter: QPainter, surface: QWidget, rect=None) -> None:
    """Draw the outside parts of every caster on this surface that meets `rect`."""
    casters = _casters(surface)
    if not casters:
        return
    clip = QRect(rect) if rect is not None else surface.rect()
    edges = _edges(clip)
    live = [ref for ref in casters if alive(ref())]
    casters[:] = live
    for ref in live:
        caster = ref()
        if _misses(caster, edges):
            continue
        if not surface.isAncestorOf(caster) or not caster.isVisibleTo(surface):
            continue
        area = _area(caster, surface)
        _keep(caster, area)
        if _misses(caster, edges):
            continue
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(caster.mapTo(surface, QPoint(0, 0)))
        caster.paint_outside(painter)
        painter.restore()


def elevation_margins(elev: str) -> QMargins:
    """How far an elevation's shadow reaches past its box, focus ring included."""
    ring = theme.FOCUS_RING
    left, top, right, bottom = theme.shadow_reach(elev)
    return QMargins(max(left, ring), max(top, ring), max(right, ring), max(bottom, ring))


class Caster:
    """Mixin for a kit widget that draws outside its rectangle. Put it before
    the Qt class: `class GlassPanel(Caster, QFrame)`.

    Subclasses say how far out they draw (`outside_margins`, the most they
    ever need) and draw it (`paint_outside`, in their own coordinates, with
    the painter set up by the surface), call `follow(self)` first thing in
    their paintEvent, and `refresh(self)` when what they draw outside changes.
    """

    def outside_margins(self) -> QMargins:
        return QMargins()

    def paint_outside(self, painter: QPainter) -> None:
        pass

    def showEvent(self, event) -> None:         # noqa: N802 - Qt's name
        if not self.isWindow():         # a window draws its own outside, if any
            attach(self)
        super().showEvent(event)
        refresh(self)

    def hideEvent(self, event) -> None:         # noqa: N802 - Qt's name
        super().hideEvent(event)
        refresh(self)

    def moveEvent(self, event) -> None:         # noqa: N802 - Qt's name
        super().moveEvent(event)
        refresh(self)

    def resizeEvent(self, event) -> None:       # noqa: N802 - Qt's name
        super().resizeEvent(event)
        refresh(self)


# ---- the state model ------------------------------------------------------------

class Interactive:
    """Mixin: the design's five states, read one way by every kit control.

    `visual_state()` is "disabled", "pressed", "hover" or "default";
    `focus_visible()` says whether the ring shows. `_kit_qss` is True in
    classes the stylesheet draws, so that forcing a state reaches their rules
    through the `forceState` property. Subclasses react to any change in
    `state_changed()`.
    """

    _kit_force: str | None = None
    _kit_keyboard = False
    _kit_qss = False

    # -- the debug-only override

    @property
    def force_state(self) -> str | None:
        """Show one state regardless of pointer and keyboard: None, "hover",
        "pressed" or "focus". For the kit preview and snapshots only."""
        return self._kit_force

    @force_state.setter
    def force_state(self, state: str | None) -> None:
        if state not in STATES:
            raise ValueError(f"no state {state!r}; there are {STATES[1:]} and None")
        self._kit_force = state
        if self._kit_qss:
            self.setProperty("forceState", state or "")
            repolish(self)
        self.state_changed()

    # -- reading the state

    def is_down(self) -> bool:
        """The pointer is pressing it. Buttons answer with isDown()."""
        return False

    def visual_state(self) -> str:
        if not self.isEnabled():
            return "disabled"
        forced = self._kit_force
        if forced is not None:
            return forced if forced in ("hover", "pressed") else "default"
        if self.is_down():
            return "pressed"
        if self.underMouse():
            return "hover"
        return "default"

    def focus_visible(self) -> bool:
        if not self.isEnabled():
            return False
        if self._kit_force is not None:
            return self._kit_force == "focus"
        return self.hasFocus() and self._kit_keyboard

    def state_changed(self) -> None:
        self.update()
        if isinstance(self, Caster):
            refresh(self)

    # -- what changes it

    def focusInEvent(self, event) -> None:      # noqa: N802 - Qt's name
        reason = event.reason()
        if reason in _KEYBOARD_REASONS:
            self._kit_keyboard = True
        elif reason not in _RETURNING_REASONS:
            self._kit_keyboard = False
        super().focusInEvent(event)
        self.state_changed()

    def focusOutEvent(self, event) -> None:     # noqa: N802 - Qt's name
        super().focusOutEvent(event)
        self.state_changed()

    def enterEvent(self, event) -> None:        # noqa: N802 - Qt's name
        super().enterEvent(event)
        self.state_changed()

    def leaveEvent(self, event) -> None:        # noqa: N802 - Qt's name
        super().leaveEvent(event)
        self.state_changed()

    def changeEvent(self, event) -> None:       # noqa: N802 - Qt's name
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self.state_changed()


# ---- what opens over the page ----------------------------------------------------------

class PopupBox(Caster, QWidget):
    """A box on surface.popup over elev.3, a hairline edge and the sheen.

    It is a window of its own, with room round it for its shadow, which it
    draws itself. `embedded=True` makes it an ordinary child instead, whose
    shadow its surface draws — how the kit preview shows it open.
    """

    def __init__(self, owner: QWidget | None, *, embedded: bool = False,
                 parent: QWidget | None = None):
        flags = (Qt.Widget if embedded
                 else Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        QWidget.__init__(self, parent if embedded else owner, flags)
        self._embedded = embedded
        declare(self)                   # its controls' shadows and rings go over its ground
        if not embedded:
            self.setAttribute(Qt.WA_TranslucentBackground)
            # a click outside closes it, and is not replayed onto what opened
            # it, which would open it again
            self.setAttribute(Qt.WA_NoMouseReplay)

    def _window_margins(self) -> QMargins:
        if self._embedded:
            return QMargins()
        left, top, right, bottom = theme.shadow_reach("elev.3")
        return QMargins(left, top, right, bottom)

    def box(self) -> QRectF:
        """The box inside the window, without the room for its shadow."""
        m = self._window_margins()
        return QRectF(self.rect()).adjusted(m.left(), m.top(), -m.right(), -m.bottom())

    def outside_margins(self) -> QMargins:
        return elevation_margins("elev.3") if self._embedded else QMargins()

    def paint_outside(self, painter: QPainter) -> None:
        theme.paint_shadow(painter, QRectF(self.rect()), "elev.3", theme.R_ROW)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        follow(self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        box = self.box()
        if not self._embedded:
            theme.paint_shadow(painter, box, "elev.3", theme.R_ROW)
        path = QPainterPath()
        path.addRoundedRect(box, theme.R_ROW, theme.R_ROW)
        painter.fillPath(path, theme.color("surface.popup"))
        theme.paint_sheen(painter, box, theme.R_ROW, "elev.3")
        painter.setPen(QPen(theme.color("border.control"), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5),
                                theme.R_ROW - 0.5, theme.R_ROW - 0.5)
        paint(painter, self, event.rect())
