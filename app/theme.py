"""The one place the toolkit's look is defined.

Everything visual comes from the design system's token table: colours by their
dotted design names (`text.lo`, `surface.well`, `accent.hover`), a type scale
(`type.h3`), spacing, radii and elevations. Qt draws the standard controls from
one stylesheet generated here out of those tokens; everything the kit paints
itself asks `color()`, `font()` and `paint_shadow()` for the same values.

The design is dark only. The token *names* say what a colour is for, never what
it looks like, so a light palette can come back later without touching the UI;
it is not kept half-built in the meantime.
"""
from __future__ import annotations

import hashlib
import math
import re
import sys
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QIcon, QImage, QLinearGradient, QPainter,
    QPainterPath, QPalette, QPixmap, QRadialGradient, QTransform,
)
from PySide6.QtWidgets import QApplication


# ---- Colour ---------------------------------------------------------------
#
# Values are exactly the design's: a hex colour, or `rgba()` with a 0–1 alpha.
# Glass is translucent white over a dark gradient, so most surfaces are white
# at a few percent rather than a grey — a grey would not pick up the gradient.

TOKENS: dict[str, str] = {
    # background and chrome
    "bg.solid": "#1B2130",                      # dialogs, and behind the gradient
    "chrome.titlebar": "rgba(255,255,255,.04)",
    "chrome.statusbar": "rgba(255,255,255,.05)",
    "chrome.divider": "rgba(255,255,255,.07)",
    "nav.edge": "rgba(255,255,255,.09)",
    "nav.edgeInner": "rgba(255,255,255,.05)",
    "nav.selected": "rgba(255,255,255,.13)",
    "nav.selectedSheen": "rgba(255,255,255,.16)",
    "nav.overline": "#8B94A6",                  # the one text below text.lo
    "scrim": "rgba(8,10,14,.62)",

    # surfaces
    "surface.raised": "rgba(255,255,255,.12)",  # hover, selected, chip ground
    "surface.raisedHi": "rgba(255,255,255,.16)",
    "surface.wash": "rgba(255,255,255,.06)",    # secondary button
    "surface.washHover": "rgba(255,255,255,.13)",
    "surface.washPress": "rgba(255,255,255,.05)",
    "surface.washDisabled": "rgba(255,255,255,.03)",
    "surface.press": "rgba(0,0,0,.25)",         # ghost and icon buttons, pressed
    "surface.subtle": "rgba(255,255,255,.035)",
    "surface.header": "rgba(255,255,255,.04)",  # table header
    "surface.footer": "rgba(255,255,255,.03)",  # table footer
    "surface.zebra": "rgba(255,255,255,.025)",
    "surface.well": "rgba(8,10,14,.5)",         # inputs, tracks, thumbs
    "surface.console": "rgba(6,8,12,.72)",
    "surface.overlay": "rgba(18,22,30,.94)",    # dialog, toast
    "widget.glass": "rgba(24,30,40,.87)",       # desktop glass, readable over bright wallpapers
    "widget.panelEdge": "rgba(255,255,255,.30)",
    "widget.lens": "rgba(28,31,38,.87)",        # the smoke of a lens
    "widget.outer": "#C3D2ED",
    "widget.inner": "#C5A6E8",
    "widget.track": "rgba(255,255,255,.10)",
    "widget.gloss": "rgba(255,255,255,.10)",    # the highlight along the front lens
    "widget.edge": "rgba(255,255,255,.34)",     # a lens's rim
    "widget.text.edge": "rgba(0,0,0,.40)",      # under every word, 1 px down
    # The heart, with a dark edge round it so that it never needs the wallpaper's help.
    "widget.heart": "#FF86B0",
    "widget.heart.edge": "#FFE0EA",
    "widget.heart.key": "rgba(12,10,18,.62)",
    "widget.heart.over": "rgba(255,255,255,.14)",        # the place around it, under the pointer
    "widget.heart.ink": "#3A0F22",              # the "!" on a full one
    "widget.focus.edge": "#0B0D12",             # the dark line under the keyboard's ring
    "surface.popup": "rgba(18,22,30,.97)",      # menu, dropdown, tool tip
    "surface.note": "rgba(255,255,255,.04)",    # a neutral Callout
    "surface.tile": "rgba(255,255,255,.05)",    # an EmptyState's icon tile
    "surface.rowHover": "rgba(255,255,255,.08)",  # a TagSelect option under the pointer
    "surface.tileActive": "rgba(255,255,255,.10)",  # the loop's tile of the job that runs
    "surface.still": "rgba(255,255,255,.07)",   # a placeholder row of a list that stopped filling
    # A Thumb with no picture: two diagonals, white .28 drawn at .4 opacity.
    "thumb.cross": "rgba(255,255,255,.11)",

    # borders
    "border.hairline": "rgba(255,255,255,.10)",
    "border.control": "rgba(255,255,255,.14)",
    "border.faint": "rgba(255,255,255,.055)",   # between a checklist's rows
    "border.strong": "rgba(255,255,255,.22)",
    "border.focus": "#6FA5FF",
    "focus.ring": "rgba(76,141,255,.45)",
    "sheen": "rgba(255,255,255,.12)",           # inset top light

    # text
    "text.hi": "#F0F3F8",                       # titles, numerals
    "text.body": "#E6E9EF",
    "text.mid": "#B7C0D0",                      # secondary
    "text.lo": "#98A1B3",                       # captions; the floor on glass
    "text.disabled": "rgba(230,233,239,.38)",
    "text.onAccent": "#0E1116",                 # on accent, ok and warn fills
    "text.onDanger": "#FFFFFF",

    # accent and status
    "accent": "#4C8DFF",
    "accent.hover": "#6FA5FF",
    "accent.press": "#3B76DE",
    "accent.soft": "rgba(76,141,255,.16)",
    "ok": "#3DD68C",
    "ok.soft": "rgba(61,214,140,.15)",
    "ok.band": "rgba(61,214,140,.10)",          # a checklist group that is safe
    "warn": "#F5A524",
    "warn.soft": "rgba(245,165,36,.16)",
    "danger": "#FF6B6B",                        # text and icons on dark
    "danger.soft": "rgba(255,107,107,.15)",
    "danger.solid": "#D64545",                  # DangerButton
    "danger.solidHover": "#E25555",
    "danger.solidPress": "#B93A3A",
    "info": "#7FB2FF",
    "info.soft": "rgba(127,178,255,.14)",

    # The edge of a tinted box — a chip, a callout, a panel with a verdict —
    # in its own hue, stronger than its fill so the box reads on glass.
    "accent.line": "rgba(76,141,255,.55)",
    "ok.line": "rgba(61,214,140,.40)",
    "warn.line": "rgba(245,165,36,.45)",
    "danger.line": "rgba(255,107,107,.45)",
    "info.line": "rgba(127,178,255,.40)",

    # A favorite: its heart and the edge of its preview, the light behind its name,
    # the name, and a control that shows favorites only. `favorite.off` is the
    # hollow heart of the rest. The two hearts are a step lighter than the mock-up
    # drew them, to stay 3:1 on a row under the pointer (test_theme.py).
    "favorite": "#FF92B8",
    "favorite.light": "#FF86B0",
    "favorite.name": "#FFD3E2",
    "favorite.soft": "rgba(255,134,176,.16)",
    "favorite.line": "rgba(255,134,176,.6)",
    "favorite.off": "#98A1B3",

    # the log console
    "console.text": "#D3D9E3",
    "console.dim": "#98A1B3",
    "console.ok": "#3DD68C",
    "console.warn": "#F5A524",
    "console.err": "#FF6B6B",
    "console.rowAlt": "rgba(255,255,255,.035)",
    "console.selection": "rgba(76,141,255,.28)",

    # The tray icon (`Tray: fill icon`): the mark's two frames fill with the
    # state's colour; frame and body are what the fill has not reached. The
    # frames are dark in any Windows theme, so one set serves both taskbars.
    "tray.fill.running": "#4C8DFF",
    "tray.fill.paused": "#7C879C",
    "tray.fill.ok": "#3DD68C",
    "tray.fill.unknown": "#E8A33D",
    "tray.frame": "#4A5468",
    "tray.body": "#2B3345",
    "tray.badge.glyph": "#151A24",
    "tray.badge.pause": "#FFFFFF",

    # The app's mark (Branding): a grey outline and an accent fill on a dark
    # tile (`brand.tile`); the fill is cut out of the outline by this edge.
    "brand.edge": "#222A3B",

    # The gallery's cards: the shade over a preview under "Click to subscribe"
    # or a spinner, the plate under "scene · 214 MB", the halo of the card
    # under the pointer, and the empty check offered on it.
    "gallery.shade": "rgba(10,14,22,.66)",
    "gallery.plate": "rgba(10,13,18,.8)",
    "gallery.halo": "rgba(76,141,255,.35)",
    "gallery.check": "rgba(10,13,18,.55)",
}

# Three surfaces are gradients rather than colours. Stops are (position, value).
GRADIENTS: dict[str, tuple[tuple[float, str], ...]] = {
    # radial-gradient(1100px 620px at 16% -12%, ...), painted once per window
    "bg.app": ((0.0, "#2C3752"), (0.46, "#1B2130"), (1.0, "#141821")),
    # linear-gradient(155deg, ...), every panel and card
    "surface.glass": ((0.0, "rgba(255,255,255,.085)"), (1.0, "rgba(255,255,255,.022)")),
    # the same glass under the pointer: a StatCard that opens a page
    "surface.glassHover": ((0.0, "rgba(255,255,255,.12)"), (1.0, "rgba(255,255,255,.04)")),
    # linear-gradient(180deg, ...), the sidebar
    "nav.gradient": ((0.0, "rgba(255,255,255,.115)"), (0.48, "rgba(255,255,255,.05)"),
                     (1.0, "rgba(255,255,255,.015)")),
    # linear-gradient(180deg, ...), the light from above on the widget's panel and lenses
    "widget.panelSheen": ((0.0, "rgba(255,255,255,.12)"), (0.5, "rgba(255,255,255,.02)"),
                          (1.0, "rgba(255,255,255,0)")),
    "widget.sheen": ((0.0, "rgba(255,255,255,.08)"), (0.5, "rgba(255,255,255,.02)"),
                     (1.0, "rgba(255,255,255,0)")),
    # linear-gradient(180deg, ...), the tile behind the app's mark
    "brand.tile": ((0.0, "#34425F"), (1.0, "#151A24")),
}

# The app background's ellipse, as the design writes it.
BG_APP_CENTRE = (0.16, -0.12)        # fraction of the width and of the height
BG_APP_RADII = (1100.0, 620.0)       # px
GLASS_ANGLE = 155.0                  # CSS degrees: 0 points up, 90 right

_RGBA = re.compile(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)")


def parse(value: str) -> QColor:
    """A colour as the design writes it — `#RRGGBB` or `rgba(r,g,b,.5)` — as a QColor.

    QColor reads the hex forms itself but not CSS's `rgba()` with a fractional
    alpha, which is how every translucent value in the design is written.
    """
    value = value.strip()
    match = _RGBA.fullmatch(value)
    if match:
        r, g, b, a = match.groups()
        colour = QColor(int(r), int(g), int(b))
        colour.setAlphaF(float(a) if a is not None else 1.0)
        return colour
    colour = QColor(value)
    if not colour.isValid():
        raise ValueError(f"not a colour: {value!r}")
    return colour


@lru_cache(maxsize=None)
def _parsed(name: str) -> QColor:
    try:
        return parse(TOKENS[name])
    except KeyError:
        raise KeyError(f"no colour token {name!r}") from None


def color(name: str, alpha: float | None = None) -> QColor:
    """A colour token as a QColor. A copy, so the caller may change it freely.

    `alpha` scales the token's own opacity, as `css()` does: the design's
    disabled AccentButton is "the accent at 30 %".
    """
    c = QColor(_parsed(name))
    if alpha is not None:
        c.setAlphaF(c.alphaF() * alpha)
    return c


def css(name: str, alpha: float | None = None) -> str:
    """A colour token as text for a stylesheet, rich text or QColor().

    `#RRGGBB` when opaque, otherwise Qt's `#AARRGGBB` — the one spelling that
    QSS, QColor and Qt's rich text all read the same way. `alpha` scales the
    token's own opacity, for the few states the design writes as "the accent
    at 30%".
    """
    c = color(name, alpha)
    return c.name(QColor.HexArgb if c.alpha() < 255 else QColor.HexRgb).upper()


def composite(top: str | QColor, bottom: str | QColor) -> QColor:
    """`top` laid over an opaque `bottom`: what a translucent token actually shows.

    Contrast has to be measured on this, not on the token — `text.lo` over
    `surface.glass` means text over white-at-5% over the app background.
    """
    t = color(top) if isinstance(top, str) else QColor(top)
    b = color(bottom) if isinstance(bottom, str) else QColor(bottom)
    a = t.alphaF()
    return QColor(round(t.red() * a + b.red() * (1 - a)),
                  round(t.green() * a + b.green() * (1 - a)),
                  round(t.blue() * a + b.blue() * (1 - a)))


def panel_ground() -> QColor:
    """What text on a panel actually sits on: `surface.glass` at its middle, over
    `bg.solid`. The design measures it at ≈#262C3A and holds `text.lo` to it."""
    stops = [parse(value) for _, value in GRADIENTS["surface.glass"]]
    middle = QColor(stops[0])
    middle.setAlphaF((stops[0].alphaF() + stops[-1].alphaF()) / 2)
    return composite(middle, "bg.solid")


def contrast(fg: QColor, bg: QColor) -> float:
    """WCAG contrast ratio between two opaque colours."""
    def luminance(c: QColor) -> float:
        def channel(v: int) -> float:
            v /= 255
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * channel(c.red()) + 0.7152 * channel(c.green()) + 0.0722 * channel(c.blue())
    hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def gradient(name: str, rect: QRectF) -> QLinearGradient:
    """`surface.glass` (or its hover) or `nav.gradient` laid across `rect`, as
    the design draws it."""
    if name in ("surface.glass", "surface.glassHover"):
        # CSS spreads an angled gradient so that the two far corners land
        # exactly on the first and last stop; the half-length is the rectangle
        # projected onto the gradient's direction.
        rad = math.radians(GLASS_ANGLE)
        dx, dy = math.sin(rad), -math.cos(rad)
        half = (abs(rect.width() * dx) + abs(rect.height() * dy)) / 2
        c = rect.center()
        grad = QLinearGradient(c - QPointF(dx, dy) * half, c + QPointF(dx, dy) * half)
    elif name in ("nav.gradient", "brand.tile", "widget.panelSheen", "widget.sheen"):
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    else:
        raise KeyError(f"no linear gradient {name!r}")
    for position, value in GRADIENTS[name]:
        grad.setColorAt(position, parse(value))
    return grad


def app_background(rect) -> QBrush:
    """`bg.app` for a window of this size, as a brush to keep until it resizes.

    CSS draws it as an ellipse 1100 × 620 px centred above the top-left of the
    window. Qt's radial gradient is a circle, so it is drawn with the vertical
    radius and the brush is stretched sideways into the ellipse.
    """
    rect = QRectF(rect)
    rx, ry = BG_APP_RADII
    grad = QRadialGradient(QPointF(0, 0), ry)
    for position, value in GRADIENTS["bg.app"]:
        grad.setColorAt(position, parse(value))
    brush = QBrush(grad)
    t = QTransform()
    t.translate(rect.left() + rect.width() * BG_APP_CENTRE[0],
                rect.top() + rect.height() * BG_APP_CENTRE[1])
    t.scale(rx / ry, 1.0)
    brush.setTransform(t)
    return brush


def paint_app_background(painter: QPainter, rect) -> None:
    """Fill `rect` with `bg.app`, the radial gradient everything else sits on."""
    painter.fillRect(QRectF(rect), app_background(rect))


# ---- Type -----------------------------------------------------------------

SANS = ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI")
# Consolas is monospaced, so every numeral is tabular and a count does not
# jitter sideways while it climbs.
MONO = ("Consolas", "Cascadia Mono")


@dataclass(frozen=True)
class TypeSpec:
    px: float                 # size in CSS px = Qt logical px
    line: float               # line height, as a multiple of the size
    weight: int = 400
    mono: bool = False
    upper: bool = False
    tracking: float = 0.0     # letter spacing in em


TYPE: dict[str, TypeSpec] = {
    "type.display": TypeSpec(38, 1.0, 600, mono=True),     # big counters
    "type.numeric": TypeSpec(30, 1.1, 600, mono=True),     # StatCard value
    "type.count": TypeSpec(26, 1.0, 600, mono=True),       # MonitorCard count
    "type.metricLg": TypeSpec(22, 1.0, 600, mono=True),    # Pace value
    "type.metric": TypeSpec(17, 1.0, 600, mono=True),      # MetricStrip numbers
    "type.h1": TypeSpec(24, 1.2, 600),
    "type.hero": TypeSpec(17, 1.3, 600),                   # EmptyState title
    "type.h2": TypeSpec(15, 1.3, 600),                     # page title
    "type.h3": TypeSpec(12.5, 1.35, 600),                  # card title
    "type.body": TypeSpec(12.5, 1.45),
    "type.bodySm": TypeSpec(11.5, 1.4),                    # dense rows, buttons
    "type.label": TypeSpec(11, 1.3),
    "type.labelStrong": TypeSpec(11, 1.3, 600),            # a Callout's title
    "type.caption": TypeSpec(10.5, 1.4),                   # text.lo only
    "type.overline": TypeSpec(10, 1.3, 600, mono=True, upper=True, tracking=0.11),
    "type.chip": TypeSpec(10, 1.2, 600, mono=True, upper=True, tracking=0.04),  # Chip label
    "type.mono": TypeSpec(11, 1.85, mono=True),            # paths, ids, log
    "type.monoSm": TypeSpec(10.5, 1.4, mono=True),         # meta, counts
    # The in-between sizes the screens use for data, each where the design
    # draws it: a row's meta line, a card's facts, a ring's percentage.
    "type.monoXs": TypeSpec(10, 1.4, mono=True),           # meta under a title, step captions
    "type.value": TypeSpec(12, 1.35, mono=True),           # MonitorCard's SHOWN FOR / REMAINING
    "type.ring": TypeSpec(12, 1.0, 600, mono=True),        # the % in a 58 or 52 px ring
    "type.ringSm": TypeSpec(10, 1.0, 600, mono=True),      # the % in a 34 px ring
    "type.tableHead": TypeSpec(10, 1.3, 600, mono=True, upper=True, tracking=0.09),
    "type.badge": TypeSpec(10, 1.2, 600, mono=True),       # a count on a nav item
    "type.nav": TypeSpec(12.5, 1.3),                       # a page's name in the sidebar
    "type.step": TypeSpec(12, 1.35),                       # a StepList title
    "type.lead": TypeSpec(12, 1.6),                        # an EmptyState's body
    "type.folder": TypeSpec(12, 1.35, 600, mono=True),     # a folder's name in the Rotator's tables
    "type.runCount": TypeSpec(16, 1.0, 600, mono=True),    # the "/ 1 000" after a running count
    # A dialog's title: type.h3's weight at the 14 px the confirmation (frame 09)
    # draws it at, a step up from a card's title in the panel over the scrim.
    "type.dialog": TypeSpec(14, 1.35, 600),
}


def _spec(token: str) -> TypeSpec:
    try:
        return TYPE[token]
    except KeyError:
        raise KeyError(f"no type token {token!r}") from None


def point_size(px: float) -> float:
    """CSS px to Qt points. 11.5 px cannot go through setPixelSize(int)."""
    return px * 0.75


def font(token: str) -> QFont:
    """A type token as a QFont: family, size (fractional px survive), weight."""
    spec = _spec(token)
    f = QFont()
    f.setFamilies(list(MONO if spec.mono else SANS))
    f.setStyleHint(QFont.Monospace if spec.mono else QFont.SansSerif)
    f.setPointSizeF(point_size(spec.px))
    f.setWeight(QFont.Weight(spec.weight))
    if spec.upper:
        f.setCapitalization(QFont.AllUppercase)
    if spec.tracking:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spec.tracking * spec.px)
    return f


def line_height(token: str) -> float:
    """The token's line height in px, for layouts that stack lines by hand."""
    spec = _spec(token)
    return spec.px * spec.line


def _families(families) -> str:
    return ", ".join(f'"{name}"' for name in families)


def qss_font(token: str) -> str:
    """A type token as stylesheet declarations. Sizes in pt, as fractions need."""
    spec = _spec(token)
    return (f"font-family: {_families(MONO if spec.mono else SANS)}; "
            f"font-size: {point_size(spec.px):g}pt; font-weight: {spec.weight};")


# ---- Space, radius, elevation ---------------------------------------------

SPACING: dict[str, int] = {f"sp.{n}": n for n in (2, 4, 6, 8, 10, 12, 14, 16, 20, 24, 32)}
SP_2, SP_4, SP_6, SP_8, SP_10, SP_12, SP_14, SP_16, SP_20, SP_24, SP_32 = SPACING.values()

RADIUS: dict[str, int] = {
    "r.sm": 4,      # chips, thumbs, badges
    "r.md": 6,      # buttons, inputs
    "r.row": 7,     # nav items, list rows, callouts
    "r.lg": 10,     # cards, panels
    "r.xl": 12,     # dialogs, drop zones
    "r.pill": 999,  # toggles, pills
}
R_SM, R_MD, R_ROW, R_LG, R_XL, R_PILL = RADIUS.values()


@dataclass(frozen=True)
class Elevation:
    dy: float = 0.0       # the shadow's offset downwards, px
    blur: float = 0.0     # CSS blur radius, px (a Gaussian of sigma blur/2)
    alpha: float = 0.0    # black at this opacity
    sheen: float = 0.0    # the inset top light, white at this opacity
    inset: bool = False


ELEVATION: dict[str, Elevation] = {
    "elev.0": Elevation(),                                  # flush, inside a card
    "elev.1": Elevation(2, 6, 0.28, sheen=0.12),            # controls
    "elev.2": Elevation(14, 34, 0.42, sheen=0.12),          # cards, panels
    "elev.3": Elevation(28, 70, 0.60, sheen=0.14),          # dialog, menu, toast
    "elev.inset": Elevation(2, 5, 0.45, inset=True),        # wells, pressed
}


def _elevation(elev: str) -> Elevation:
    try:
        return ELEVATION[elev]
    except KeyError:
        raise KeyError(f"no elevation {elev!r}") from None


def _phi(x: float) -> float:
    """The standard normal CDF: how much of a blurred edge has faded at x sigmas."""
    return 0.5 * math.erfc(-x / math.sqrt(2))


def _margin(e: Elevation) -> int:
    """How far a shadow reaches past its box: three sigmas, where it is gone."""
    return math.ceil(3 * e.blur / 2)


def shadow_reach(elev: str) -> tuple[int, int, int, int]:
    """How far an elevation's outer shadow reaches past its box: left, top,
    right, bottom. Nothing for elev.0 and the inset."""
    e = _elevation(elev)
    if e.inset or e.blur <= 0:
        return (0, 0, 0, 0)
    m, dy = _margin(e), math.ceil(e.dy)
    return (m, max(0, m - dy), m, m + dy)


_shadows: dict[tuple[str, float], QPixmap] = {}


def shadow(elev: str, dpr: float = 1.0) -> QPixmap:
    """The pre-blurred shadow of an elevation, as a nine-slice source. Cached.

    It is a box of 2m+1 px with the shadow's full reach m around it, so every
    corner piece is 2m square — m of falloff outside the box and m inside, where
    the other edge's falloff ends. Blurring a box by a Gaussian separates into
    one profile across and one down, so the image is two one-pixel profiles
    multiplied together by the painter, not a per-pixel loop in Python.

    Corners are the square box's; at these blurs (sigma 3 to 35 px against
    radii of 6 to 12) the rounding does not show in the shadow.
    """
    key = (elev, round(dpr, 3))
    cached = _shadows.get(key)
    if cached is not None:
        return cached
    e = _elevation(elev)
    if e.inset or e.blur <= 0:
        raise ValueError(f"{elev} has no outer shadow")
    sigma, m = e.blur / 2, _margin(e)
    logical = 4 * m + 1
    size = math.ceil(logical * dpr)

    def profile() -> bytes:
        out = bytearray(4 * size)
        for i in range(size):
            x = (i + 0.5) / dpr
            cover = _phi((x - m) / sigma) - _phi((x - (3 * m + 1)) / sigma)
            out[4 * i + 3] = max(0, min(255, round(255 * cover)))
        return bytes(out)

    line = profile()
    across = QImage(line, size, 1, 4 * size, QImage.Format_ARGB32_Premultiplied).copy()
    down = QImage(line, 1, size, 4, QImage.Format_ARGB32_Premultiplied).copy()

    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setOpacity(e.alpha)
    p.drawImage(QRectF(0, 0, size, size), across)
    p.setOpacity(1.0)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.drawImage(QRectF(0, 0, size, size), down)
    p.end()

    pix = QPixmap.fromImage(image)
    pix.setDevicePixelRatio(dpr)
    _shadows[key] = pix
    return pix


def paint_shadow(painter: QPainter, rect, elev: str, radius: float = R_LG) -> None:
    """Paint an elevation's shadow for a box at `rect` with corner `radius`.

    Outer shadows are drawn only outside the box, as CSS draws them: glass is
    translucent, and a shadow under it would read as a darker panel. The inset
    shadow of wells is the top edge darkening inside the box.
    """
    e = _elevation(elev)
    rect = QRectF(rect)
    if e.blur <= 0 or rect.isEmpty():
        return
    box = QPainterPath()
    box.addRoundedRect(rect, radius, radius)
    painter.save()
    if e.inset:
        _paint_inset(painter, rect, box, e)
        painter.restore()
        return

    dpr = painter.device().devicePixelRatioF() if painter.device() else 1.0
    pix = shadow(elev, dpr)
    m = _margin(e)
    outer = rect.adjusted(-m, -m + e.dy, m, m + e.dy)
    clip = QPainterPath()
    clip.addRect(outer)
    painter.setClipPath(clip.subtracted(box))

    # Nine pieces. A box narrower than the two corners shares what it has.
    src_c = 2 * m * dpr
    src_mid = pix.width() - 2 * src_c
    cx = min(2 * m, outer.width() / 2)
    cy = min(2 * m, outer.height() / 2)
    xs = (outer.left(), outer.left() + cx, outer.right() - cx, outer.right())
    ys = (outer.top(), outer.top() + cy, outer.bottom() - cy, outer.bottom())
    sx = (0.0, src_c, src_c + src_mid, float(pix.width()))
    sy = (0.0, src_c, src_c + src_mid, float(pix.height()))
    for row in range(3):
        for col in range(3):
            target = QRectF(QPointF(xs[col], ys[row]), QPointF(xs[col + 1], ys[row + 1]))
            if target.width() <= 0 or target.height() <= 0:
                continue
            source = QRectF(QPointF(sx[col], sy[row]), QPointF(sx[col + 1], sy[row + 1]))
            painter.drawPixmap(target, pix, source)
    painter.restore()


def _paint_inset(painter: QPainter, rect: QRectF, box: QPainterPath, e: Elevation) -> None:
    """`inset 0 2px 5px`: the top of a well in shade, fading within a few px."""
    sigma = e.blur / 2
    depth = e.dy + 3 * sigma
    grad = QLinearGradient(rect.topLeft(), rect.topLeft() + QPointF(0, depth))
    shade = QColor(0, 0, 0)
    for step in range(6):
        y = depth * step / 5
        shade.setAlphaF(e.alpha * _phi((e.dy - y) / sigma))
        grad.setColorAt(step / 5, shade)
    painter.setClipPath(box)
    painter.fillRect(QRectF(rect.left(), rect.top(), rect.width(), min(depth, rect.height())),
                     QBrush(grad))


def paint_sheen(painter: QPainter, rect, radius: float, elev: str = "elev.1") -> None:
    """The inset top light of a raised box: a 1 px line just inside its top edge."""
    e = _elevation(elev)
    if not e.sheen:
        return
    rect = QRectF(rect)
    radius = min(radius, rect.height() / 2)
    box = QPainterPath()
    box.addRoundedRect(rect, radius, radius)
    painter.save()
    painter.setClipPath(box)
    painter.fillRect(QRectF(rect.left(), rect.top(), rect.width(), 1.0),
                     QColor(255, 255, 255, round(255 * e.sheen)))
    painter.restore()


# The knob of a Toggle: `0 1px 2px rgba(0,0,0,.5)` under a 12 px disc.
KNOB_SHADOW = Elevation(1, 2, 0.5)


def paint_disc_shadow(painter: QPainter, centre: QPointF, radius: float,
                      e: Elevation = KNOB_SHADOW) -> None:
    """A soft shadow under a disc. The nine-slice box shadow would show its
    square corners round something this small, so this one is radial."""
    sigma = e.blur / 2
    reach = radius + 3 * sigma
    c = QPointF(centre.x(), centre.y() + e.dy)
    grad = QRadialGradient(c, reach)
    shade = QColor(0, 0, 0)
    for step in range(9):
        r = reach * step / 8
        shade.setAlphaF(e.alpha * _phi((radius - r) / sigma))
        grad.setColorAt(step / 8, shade)
    painter.save()
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(grad))
    painter.drawEllipse(c, reach, reach)
    painter.restore()


# The focus ring: `0 0 0 2px focus.ring` round the box, keyboard focus only.
FOCUS_RING = 2


def paint_focus_ring(painter: QPainter, rect, radius: float) -> None:
    """The ring round a box with keyboard focus, outside it, following its corners."""
    rect = QRectF(rect)
    radius = min(radius, rect.height() / 2)
    inner = QPainterPath()
    inner.addRoundedRect(rect, radius, radius)
    grown = rect.adjusted(-FOCUS_RING, -FOCUS_RING, FOCUS_RING, FOCUS_RING)
    outer = QPainterPath()
    outer.addRoundedRect(grown, radius + FOCUS_RING, radius + FOCUS_RING)
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    painter.fillPath(outer.subtracted(inner), color("focus.ring"))
    painter.restore()


# A disabled control is drawn at this opacity, sheen and shadow dropped. Fields
# are a shade stronger, so the text in them stays legible.
DISABLED_OPACITY = 0.4
DISABLED_FIELD_OPACITY = 0.45


# ---- Component metrics -------------------------------------------------------
#
# The design system's component sizes, in CSS px = Qt logical px, so no kit
# module carries a number of its own. The design draws most controls with CSS
# `content-box` sizing, so a bordered box is 2 px bigger than its padding says;
# these are the outer sizes, border included.

# A single-line control — a medium button, a field, a Dropdown — is this tall,
# so a toolbar of them lines up.
CONTROL_HEIGHT = 30


@dataclass(frozen=True)
class ButtonSize:
    height: int          # outer, border included
    pad: int             # left and right, inside the 1 px border
    font: str            # type token
    icon: int            # leading icon, px
    gap: int             # between icon, text and key cap


BUTTON: dict[str, ButtonSize] = {
    # a filter in the line over a table (TableSummary)
    "xs": ButtonSize(24, 7, "type.monoSm", 14, 6),
    # inline actions in a card header ("Open log"): padding 6/10 around 11 px
    "sm": ButtonSize(26, 9, "type.label", 13, 6),
    # the default: padding 7/13 around 11.5 px
    "md": ButtonSize(CONTROL_HEIGHT, 12, "type.bodySm", 14, 7),
    # an empty state's one action ("Choose folders"): padding 9/18 around 12 px
    "lg": ButtonSize(34, 17, "type.body", 16, 7),
}

# IconButton: (side, glyph) — 30 px in toolbars, 22 px in a Pagination
ICON_BUTTON: dict[str, tuple[int, int]] = {"md": (30, 16), "sm": (22, 13)}

KEY_CAP_PAD = 4          # the "Ctrl+V" cap inside a button: padding 0 4px, r.sm

CHECK_BOX = 17           # 15 px inside a 1 px border
CHECK_GAP = 8            # box to label
TOGGLE_TRACK = (36, 20)  # 34 × 18 inside a 1 px border
TOGGLE_KNOB = 12
TOGGLE_INSET = 3         # knob to track, inside the border
TOGGLE_GAP = 9           # track to label
SEGMENT_HEIGHT = 26      # padding 5/11 around 11 px, and the border
SEGMENT_PAD = 11
PAGE_GAP = 3             # between a Pagination's cells
PAGE_PAD = 5             # a page number's padding, in a 22 px cell

CHIP_HEIGHT = 18         # padding 2 around 10 px mono, and the border
CHIP_PAD = 8
CHIP_GAP = 5             # leading dot or glyph to the label
CHIP_DOT = 5
CHIP_GLYPH = 10
CHIP_DASH = (3.0, 2.0)   # the Unidentified chip's dashed edge, in pen widths

FIELD_PAD = 10           # TextInput and Dropdown: padding 7/10
FIELD_ICON = 13          # a field's leading search icon, and the chevron
FIELD_ICON_GAP = 7
FIELD_ERROR_GAP = 5      # the box to its error line
FIELD_ERROR_HEIGHT = FIELD_ERROR_GAP + math.ceil(line_height("type.label"))
POPUP_GAP = 4            # a Dropdown's box to its popup
POPUP_PAD = 4
POPUP_ROW = (6, 8)       # a row's padding, vertical and horizontal
POPUP_CHECK = 12         # the selected row's check

PANEL_PADDING: dict[str, tuple[int, int]] = {   # (vertical, horizontal)
    "none": (0, 0),
    "sm": (12, 13),
    "md": (13, 14),
    "lg": (14, 15),
}
CALLOUT_PAD = (9, 11)
CALLOUT_ICON = 14
CALLOUT_GAP = 9
METRIC_PAD = 11          # each value's side padding, either side of a divider
METRIC_RULE_PAD = 10     # above and below the values, inside the rules
METRIC_CAPTION_GAP = 4

# -- data display: thumbs, progress, cards, tables, empty states, steps

# A wallpaper's preview, at the sizes the screens draw it: (width, height, radius).
THUMB: dict[str, tuple[int, int, int]] = {
    "xs": (34, 19, 3),       # an ActivityLine
    "sm": (40, 23, 4),
    "md": (64, 36, 5),
    "card": (100, 100, 5),   # a compact MonitorCard
    "row": (250, 250, 8),    # a table's thumb column: square, as Wallpaper Engine's browser;
                             # Settings › Appearance chooses its side (ROW_THUMB_SIDES)
    "rowsm": (120, 120, 6),  # the same, in a table too narrow for it (THUMB_NARROWER)
    "rowxs": (72, 72, 5),    # and narrower still
    "wide": (200, 200, 5),   # the leading monitor's preview (Tracker)
    "grid": (160, 90, 6),    # 16:9 in a grid; the width follows the cell
}
# Sizes that fill their box, the picture cropped about its middle, rather than
# letterboxed in it: a square well around a 16:9 picture is mostly empty.
ROW_THUMB_SIDES = (120, 160, 200, 250, 300)
ROW_THUMB_DEFAULT = 250


def row_thumb_side(value) -> int:
    """A saved preview side, or the default when it is not one of the choices."""
    return value if type(value) is int and value in ROW_THUMB_SIDES else ROW_THUMB_DEFAULT


THUMB_COVER = frozenset({"row", "rowsm", "rowxs", "card", "wide"})
THUMB_GAP = 9            # a thumb to the text beside it
# A table's stretched thumb column too narrow to leave its words this much (about a
# dozen characters) draws the next thumb down, as far down as it must. Measured: at
# 1 280 px the Tracker's playlist has 199 px for a thumb and its title, the Rotator's
# reserve 157; from about 1 400 px both draw the whole 200.
THUMB_NARROWER = {"row": "rowsm", "rowsm": "rowxs"}
TABLE_EMPTY = 120        # the height an empty table's words are centred in
TABLE_WORDS_MIN = 80

PROGRESS_HEIGHTS = (3, 4, 5, 6, 8)
PROGRESS_CAPTION_GAP = 5
PROGRESS_SWEEP = 0.38    # the indeterminate sweep, as a share of the track
PROGRESS_SWEEP_TRAVEL = 3.65   # from -100 % to +265 % of the sweep's width
# A ring: its outer size → (radius of the stroke's centre line, the label's type)
RING: dict[int, tuple[float, str]] = {58: (25, "type.ring"), 52: (22, "type.ring"),
                                      34: (13, "type.ringSm")}
RING_STROKE = 4
RING_SPIN_ARC = 0.25     # the indeterminate arc, as a share of the circle
RING_TICK = (16, 12, 10)  # the done tick in a 58, 52 and 34 px ring

STAT_PAD = (13, 15)      # a StatCard: vertical, horizontal
STAT_MIN_WIDTH = 186
STAT_VALUE_GAP = 6       # overline to value
STAT_CAPTION_GAP = 5     # value to caption
STAT_EXT = 13            # the ↗ that says a hovered card opens a page
# the loading skeleton: three bars, (width, height, radius) and the gap above each
STAT_SKELETON = ((72, 9, 3, 0), (104, 26, 5, 10), (88, 8, 3, 9))
SKELETON_STAGGER = 200   # ms between one skeleton bar and the next

MONITOR_PAD = {"compact": (11, 13), "detail": (14, 15)}
MONITOR_GAP = {"compact": 9, "detail": 12}
MONITOR_ICON = 15
BADGE_PAD = (2, 6)       # LEADING, PAUSED, DISCONNECTED
DIM_OPACITY = 0.6        # a table row already behind you (shown this cycle)

TABLE_PAD = 13           # a table row's sides
TABLE_GAP = 11           # between columns
TABLE_ROW_PAD = 6        # above and below a row's tallest cell
TABLE_ROW_PAD_TEXT = 7   # the same, in a table without thumbs
TABLE_HEAD_PAD = 8       # above and below the column titles
TABLE_GROUP_PAD = 9      # above and below a group's title
TABLE_GROUP_GAP = 10     # a group's title to its count
TABLE_FOOTER_PAD = (8, 13)
TABLE_SORT_ICON = 11
TABLE_SELECT_EDGE = 2    # the accent inset down a selected row's left side
TABLE_ICON = 13          # a column's leading glyph (a video file)
TABLE_ICON_GAP = 7
TABLE_SUB_GAP = 3        # a Cell's text to its second line
TABLE_DISC = 18          # a DiscCell's disc
TABLE_SPINNER = 14       # a BusyCell's ring
TABLE_BUTTONS_GAP = 4    # between a ButtonsCell's glyph buttons
DISC_GLYPH = 0.6         # a disc's glyph, as a share of the disc
TABLE_STATES = (5, 7)    # a TableSummary with filters: above and below them, between them

STATE_MARK = 14          # how far a wallpaper is through the cycle: a ring, or a disc
STATE_RING = (10.6, 1.2)        # its ring: diameter, stroke
STATE_ARC = (10, 3)             # the part of it that has been drawn
STATE_STEPS = 24         # the arc's lengths: a picture each, however many shares there are
STATE_DASHES = 8         # the ring of one not known
STATE_CHECK = (((4.2, 7.2), (6.2, 9.2), (9.8, 5.1)), 1.6)       # its points, stroke
STATE_GAP = 8            # the mark to the words, the words to the button

MARK = 28                # the favorite heart's square, all of it clickable
MARK_GAP = (5, 3)        # the preview to the mark, the mark to the words
MARK_GLYPH = 17          # the heart in it
MARK_PRESSED = 0.88      # the heart's size while held
MARK_RING = (22.75, 1.8, 115)   # the arc of a change being saved: diameter, stroke, degrees
MARK_BANG = 12           # the "!" of a change Steam refused
MARK_SHAKE = 3           # how far that shakes the mark, each way
MARK_NAME_DIM = 0.75     # a favorite's name on a dimmed row, over DIM_OPACITY
MARK_SORT = (36, 13)     # the header's heart that sorts: its button, the heart
# The light behind a favorite's name: (where across the cell, `favorite.light` at this opacity)
MARK_WASH = ((0.0, 0.2), (0.45, 0.15), (1.0, 0.0))
MARK_WASH_EDGED = ((0.0, 0.2), (1.0, 0.0))      # on a row with an edge of its own, from the mark
MARK_WASH_CARD = ((0.0, 0.2), (1.0, 0.08))
MARK_WASH_IN = 40        # px it takes to rise where it does not begin at the row's own edge
MARK_WASH_IN_EDGED = 24
MARK_FRONT = 80          # px over which the light's front fades while it spreads

SPLIT_GAP = 7            # the split of a batch: between its bar and its rows
SPLIT_GAP_LOW = 5        # in a low window
SPLIT_BAR = 28           # the bar with its edges, which are taller than it
SPLIT_TRACK = 20
SPLIT_GRIP = 6           # an edge's width, and while it is held or has the keyboard
SPLIT_GRIP_HELD = 8
SPLIT_GLYPH = 13         # the heart in the favorites' part
SPLIT_SIGN = 14          # the heart and the × before the two names
SPLIT_FIELD = 40         # a share's number, up to four digits
SPLIT_SEGMENT_PAD = 6    # "% | number", tighter than a SegmentedControl on its own
SPLIT_OUTCOME = 48       # "= 1 000", at least

LIST_ROW_PAD = (8, 11)
LIST_ROW_GAP = 11
LIST_ROW_THUMB = 30      # a list row's square thumb
LIST_ROW_TICK = 13       # the check that ends a row gone through
LIST_ROW_DIM = 0.75      # such a row, set back
LIST_ROW_NOTE_MIN = 40   # room a title's note needs to be drawn at all
# SkeletonRows: a placeholder row's padding (vertical, horizontal), its well, its two
# bars (height, radius) and the gap between them; widths are fractions of the text column
SKELETON_ROW_PAD = (8, 8)
SKELETON_WELL = 26
SKELETON_GAP = 9          # the well to the bars
SKELETON_BARS = ((8, 3), (7, 3))
SKELETON_BAR_GAP = 5
SKELETON_WIDTHS = (0.52, 0.65, 0.78, 0.91, 0.57, 0.70, 0.83, 0.96, 0.62)
SKELETON_SECOND = 0.38    # the second bar, shorter
SKELETON_ROW_STAGGER = 90     # ms from one row's shimmer to the next
SKELETON_BAR_STAGGER = 120    # and from a row's first bar to its second
SKELETON_STILL_OPACITY = 0.5  # rows that stopped: set back, and still
LIST_ROW_TIME = 58       # the time column of an activity list

PATH_PAD = (6, 9)        # a compact PathField
PATH_ICON = 13
PATH_MARK = 12           # the ✓ that says the folder is there
PATH_GAP = 7

TAG_POPUP_WIDTH = 540
TAG_POPUP_PAD = (12, 14)
TAG_POPUP_GAP = 10
TAG_COLUMNS = 4
TAG_GRID_GAP = (2, 10)   # between rows, between columns
TAG_ROW_PAD = (5, 6)
TAG_BOX = 14
TAG_TICK = 9
TAG_PILL_PAD = (2, 7)
TAG_PILL_GAP = 5
TAG_FIELD_PAD = (5, 8)

EMPTY_TILE = 56
EMPTY_TILE_RADIUS = 14
EMPTY_ICON = 24
EMPTY_GAP = 14
EMPTY_BODY_WIDTH = 440   # the body's measure; a drop zone's is wider
DROP_BODY_WIDTH = 520
DROP_PAD = (38, 34)
DROP_DASH = (4.0, 3.0)   # the drop zone's dashed edge, in pen widths
EMPTY_META_ICON = 13

STEP_DOT = 15
STEP_GAP = 10            # dot to title
STEP_LINK_GAP = 3        # dot to the connector under it
STEP_PAD = 9             # below a step's caption, before the next
STEP_PAD_LINE = 6        # below one without a caption
STEP_TICK = (9, 8)       # the ✓ in a done dot, the × in a failed one

ACTIVITY_PAD = (8, 10)
ACTIVITY_GAP = 10
ACTIVITY_SPINNER = 14
ACTIVITY_SPINNER_STROKE = 2
ACTIVITY_SPIN_ARC = 0.5  # two of the ring's four sides, as the CSS draws it

# -- feedback: the log, toasts, the status line, dialogs

LIVE_DOT = 7             # the pulsing dot of a job that runs (log header, status line)

LOG_HEAD_PAD = (9, 13)   # the header row: vertical, horizontal
LOG_ROW_PAD = 13         # a console line's sides
LOG_COLUMN_GAP = 10      # time · kind · message
LOG_COLUMNS = (62, 52)   # time and kind, at the least (ds-12's grid)
LOG_CONSOLE_PAD = 6      # above the first line and below the last
LOG_BODY = 232           # the console's height, expanded
LOG_CAP = 5_000          # lines a LogPanel keeps; the file keeps the rest
LOG_BADGE_PAD = (2, 7)   # the problem count on a collapsed panel
EXCERPT_PAD = (10, 12)   # a ConsoleExcerpt's well: vertical, horizontal
EXCERPT_LINE = 18        # one of its lines (10.5 px mono at 1.7)
EXCERPT_RADIUS = 8

TOAST_WIDTH = 430        # ds-12's least width
TOAST_PAD = (10, 12)
TOAST_RADIUS = 9
TOAST_EDGE = 3           # the left edge in the toast's hue
TOAST_ICON = 15
TOAST_GAP = 11           # icon, text, link and close, side by side
TOAST_STACK_GAP = 8      # one toast to the next
TOAST_MARGIN = 16        # the stack to the page's bottom-right corner
TOAST_RISE = 8           # how far a toast rises while it fades in
TOAST_TIMEOUT = 6000     # ms before a toast that is not danger goes by itself
TOAST_LIMIT = 4          # shown at once; the oldest that may go makes room

STATUS_HEIGHT = 34 + 1   # and the divider over it (see TITLE_BAR_HEIGHT)
STATUS_PAD = 14          # the line's sides
STATUS_GAP = 10
STATUS_BAR = 150         # a running job's bar, 4 px tall

DIALOG_WIDTH = 440       # a confirmation or a form
DIALOG_WIDE = 540        # a confirmation with a checklist
DIALOG_PAD = (20, 22)    # above the head, and the sides (ds-12, frames 08, 09, 16)
DIALOG_GAP = 14          # between the head, the body's parts and the footer
DIALOG_TILE = 30         # the icon tile beside the title
DIALOG_TILE_RADIUS = 8
DIALOG_ICON = 16
DIALOG_HEAD_GAP = 11     # the tile to the words
DIALOG_FOOTER_PAD = (14, 18)    # above the buttons, below them
DIALOG_WELL_RADIUS = 8   # the steps' well, the checklist's box
DIALOG_WELL_PAD = (11, 13)      # the steps' well: vertical, horizontal
DIALOG_STEP_GAP = 7      # one step to the next
DIALOG_STEP_NUMBER = 12  # a step's number, and 9 px to its words
DIALOG_STEP_NUMBER_GAP = 9
DIALOG_ROW_GAP = 12      # a form's labelled rows
DIALOG_SCREEN_MARGIN = 24  # the panel to the window's edge, at the least
CHECK_ROW_PAD = (7, 12)  # a checklist row: vertical, horizontal
CHECK_HEAD_PAD = (8, 12)  # a group's band
CHECK_ROW_GAP = 10
CHECK_LINE_GAP = 2       # a row's name to its reason
CHECK_SIZE_WIDTH = 64    # the right-aligned size column
CHECK_LIMIT = 3          # rows a group shows before "N more like these" (frame 09)
CHECKLIST_MAX = 300      # the checklist's height before it scrolls
CONFIRM_LINES = 14       # lines a confirmation lists before "… and N more"
CONFIRM_LINES_PAD = (8, 11)  # their well: vertical, horizontal

# -- the frame: title bar, sidebar, page header (the status line is above)

WINDOW_SIZE = (1780, 860)     # at first start
WINDOW_MIN = (1040, 720)
WINDOW_SAVE_DELAY = 500      # ms after the last resize before the size is saved

# The design sizes the frame's bands by their content (CSS content-box): each
# divider and edge is 1 px more than the size it names, and the sidebar's sides
# are outside its 246. Measured on frame 01: the sidebar's edge at x 266, the
# header's divider at y 85.
TITLE_BAR_HEIGHT = 32 + 1     # the buttons' 32 and the divider under them
TITLE_BAR_PAD = (11, 4)       # before the mark, after the buttons
TITLE_BAR_GAP = 8             # the mark to the name
TITLE_MARK = 16
CAPTION_BUTTON = (42, 32)     # minimise, maximise, close
CAPTION_GLYPH = 10
RESIZE_BORDER = 6             # how close to the edge the pointer resizes the window
# Opening (main_window.LoadingCover): the mark it shows, how long after its first
# paint the pages start being made (a frame, so that paint is on screen first), and
# how long the window waits for that paint before making them anyway.
LOADING_MARK = 48
LOADING_SETTLE = 16
LOADING_FALLBACK = 1500
FAVORITES_READ_DELAY = 4000     # ms from the pages to the look whether Steam's favorites are a day old

SIDEBAR_PAD = (12, 10)        # vertical, horizontal
SIDEBAR_ITEMS = 246           # the items' width
SIDEBAR_WIDTH = SIDEBAR_ITEMS + 2 * SIDEBAR_PAD[1] + 1    # and the edge
RAIL_WIDTH = 56               # the sidebar as icons only
RAIL_BELOW = 1200             # a window narrower than this shows the rail
NAV_PAD = (8, 9)              # an item: vertical, horizontal
NAV_PAD_TWO_LINES = 7         # the vertical padding of an item with a second line
NAV_GAP = 10                  # the icon to the label
NAV_SPACING = 2               # one item to the next
NAV_ICON = 16
NAV_BAR = 3                   # an item's progress or count bar
NAV_LINE_GAP = 3              # the label to its second line
NAV_META_GAP = 6              # a bar to the percentage beside it
NAV_BADGE_PAD = (2, 6)
NAV_BADGE_RADIUS = 8
NAV_SECTION_PAD = (8, 8)      # an overline's sides, and below it
NAV_SECTION_GAP = 18          # above the second section's overline
NAV_FOOTER_PAD = 10           # the footer's divider to what is under it
NEXT_PAD = (4, 9, 9)          # "Next in the loop": top, sides, bottom
NEXT_GAP = 5                  # its overline to its sentence
RAIL_ITEM = 36                # an item in the rail, square
RAIL_DOT = 6                  # what stands for a badge or a bar in the rail

HEADER_HEIGHT = 52 + 1        # and its divider
HEADER_PAD = 16
HEADER_GAP = 12               # the title, the subtitle and the actions
HEADER_ACTION_GAP = 8
BODY_PAD = (14, 16)           # a page's body: vertical, horizontal
PANEL_GAP = 12                # between a page's panels

# -- the Overview (OverviewBody)

OVERVIEW_STAT_PAD = (12, 14)  # its StatCards, a little tighter than the kit's
OVERVIEW_SIDE = 306           # the right column: the monitors and the log
LOOP_PAD = (13, 15)           # "The loop" panel
LOOP_GAP = 11                 # its title, its tiles and its sentence
LOOP_RULE_PAD = 9             # the hairline to the sentence under it
TILE_PAD = (11, 12)           # a tool's tile in the loop
TILE_GAP = 7                  # its heading, status, bar and meta
TILE_SPACING = 9              # one tile to the next
TILE_RADIUS = 8
TILE_ICON = 15
TILE_DOT = 6                  # the pulsing dot of the tile whose job runs
TILE_BAR = 5
ACTIVITY_HEAD_PAD = (11, 14, 9)   # "Recent activity": top, sides, bottom
ACTIVITY_LIST_PAD = 6             # the rows' inset from the panel's sides and foot

# -- the Tracker (TrackerBody)

TRACKER_SIDE = 330            # room for the monitor metadata and a 200 px preview
PACE_PAD = (12, 14)           # the Pace panel: vertical, horizontal
PACE_GAP = 10                 # its overline, figure, rule, sentence and notes
PACE_ICON = 14                # the clock before the finish sentence
PACE_FIGURE_GAP = 8           # the figure to the words after it
TRACKER_FILTER = 184          # the filter over the playlist (the design's 168 cuts its words)
# the playlist's fixed columns; the wallpaper's takes the rest (SHOWN is wider than the
# design's 52 px, which cuts "1 h 10 min"; SIZE fits "1023 MB"). The last holds a row's
# two glyph buttons, Mark [protected] and Delete: text buttons left
# WALLPAPER no room at 1 040.
TRACKER_COLUMNS = {"number": 32, "type": 48, "size": 60, "shown": 64, "state": 64,
                   "actions": 3 * ICON_BUTTON["sm"][0] + 2 * TABLE_BUTTONS_GAP}

# -- Creator (reading, scanned, building, done)


CREATOR_SIDE = 330
WALLPAPER_TAGS_WIDTH = 110
WALLPAPER_NAME_MIN = 227      # the name's column at its narrowest: a 72 px preview, the heart, 119 px of words
WALLPAPER_AGE_WIDTH = 100
CREATOR_COLUMNS = (18, None, 110, 86, 58, 70)
CREATOR_RESULT_COLUMNS = (None, 110, 84)
CREATOR_READ_SKELETONS = 3
CREATOR_RUN_ROWS = 7
CREATOR_EMPTY_WIDTH = 360
CREATOR_RING = 58
CREATOR_RENDER_MS = 90
CREATOR_LOG_HEIGHT = 120
TABLE_PROGRESS_HEIGHT = 5
TABLE_PROGRESS_SWEEP = .35

# -- the Rotator (RotatorIdle, RotatorRunning, RotatorDone, RotatorProblems)
ROTATOR_SIDE = 330            # the left column: the next run, the run under way, its result
ROTATOR_PANEL_GAP = 9         # a left panel's parts
ROTATOR_STEPS_MIN = 40        # what scrolls in a left panel, in a window too short for all of it
ROTATOR_LOW = 730             # a page lower than this does with less: PANEL_GAP_LOW, no steps
ROTATOR_PANEL_GAP_LOW = 5
CYCLE_HERO_GAP = 13           # This cycle: the ring to the numbers
CYCLE_ROW_GAP = 4             # its table's rows
CYCLE_MARK = 10               # the states' marks over the table
CYCLE_SKELETON = (34, 90, 8)  # a number being counted: its width, the favorites', its height
RESET_GROUP_PAD = (9, 12)     # the question before a reset, a group: vertical, horizontal
RESET_GROUP_GAP = (3, 11)     # its two lines, its columns
RESET_BAR = (108, 12)         # its bar by state
RESET_BAR_PART = (4, 2, 5)    # a part of it: the least width, the gap, the ends' radius
RESET_HATCH = (7, 2)          # partly shown: line to line across, stroke
RESET_COUNT = 74              # the numbers' columns, there and under Now and After
ROW_RESET_WIDTH = 292         # one wallpaper's: beside its row
ROW_RESET_PAD = (12, 13)
RUN_PANEL_GAP = 8             # the result panel's parts
RUN_HEAD_GAP = 9              # the pulse or the disc to the panel's title
RUN_DISC = 22                 # the result panel's tick, warning or stop, in a circle
RUN_DISC_ICON = 13
RUN_FACT_ICON = 13            # the lock before "2 [protected] folders stay"
ROTATOR_FILTER = 184          # the filter over the tables (as the Tracker's)
# the reserve's fixed columns (the design's grid, LAST USED wider so its title
# fits on one line, and "3 Jul 2025" too); the folder's takes the rest
ROTATOR_COLUMNS = {"author": 80, "type": 44, "size": 56, "used": 70,
                   "multiplier": 78, "remaining": 130,
                   # a row's Delete, as the Tracker's glyph buttons
                   "actions": 2 * ICON_BUTTON["sm"][0] + TABLE_BUTTONS_GAP}
# the history's (RUN · STARTED · TOOK · MOVED · RETURNED · DUPES); RESULT takes the rest
# The history's fixed columns, as wide as their longest value or title: STARTED
# "26 Sep 2025 09:02", the counts five digits under RETURNED's title. RESULT takes
# the rest, and needs ~60 px for "2 problems" (it had 55 at 1 280 px with these wider).
HISTORY_COLUMNS = {"run": 44, "started": 104, "took": 64, "moved": 56, "returned": 60,
                   "dupes": 48, "log": 28}
RUN_LOG_WIDTH = 760           # a run's log read back, in its dialog
DUPLICATES_WIDTH = 640        # the Duplicates dialog
DUPLICATES_TABLE = 300        # its table's height
DUPLICATES_COLUMNS = {"size": 64, "files": 56, "modified": 96, "chip": 92}

# -- Review (ReviewEmpty, ReviewScanning, ReviewError, ReviewDone; frame 16)

REVIEW_SIDE = 262             # the author panel
REVIEW_HEAD_PAD = (11, 13)    # its header: vertical, horizontal
REVIEW_HEAD_GAP = 8           # its title row, bar, filter and sort
REVIEW_AVATAR = 26            # an author's well in a row
REVIEW_LIST_PAD = 4           # the rows' inset from the panel's sides
REVIEW_FOOT_PAD = (8, 13)     # the panel's foot: "106 authors had nothing new"
REVIEW_SCAN_PAD = (16, 18)    # the scan panel
REVIEW_SCAN_GAP = 13          # its title, figure, bar and current author
REVIEW_FIGURE_GAP = 10        # the count to "authors checked · ≈70 s left"
REVIEW_TOTAL_GAP = 6          # "34" to "/ 118"
REVIEW_SPINNER = 15           # the spinner before "Scanning the Workshop"
REVIEW_FOUND_HEAD_PAD = (10, 14)  # "Found so far"
REVIEW_STOPPED_WIDTH = 470    # the stopped state's column (with its console excerpt)
REVIEW_DONE_WIDTH = 520       # the finished state's column (with its numbers)
REVIEW_EMPTY_PAD = 40         # the empty and stopped panels' inner margin
REVIEW_DONE_PAD = 34
REVIEW_GALLERY_HEAD_PAD = (11, 14)  # an author's name and what is new, over the gallery
REVIEW_BAR_PAD = (9, 14)      # the gallery's bottom bar
REVIEW_LIST_BODY_PAD = (13, 14)  # round the gallery's list view
REVIEW_DONE_NAME = 18         # characters of an author's name in "Done with … →"
REVIEW_SETTLE_MS = 220        # the arrow keys open an author once the selection rests
REVIEW_WATCH_MS = 4000        # a look for wallpapers subscribed elsewhere
REVIEW_RENDER_MS = 80         # a scan's events, drawn together

# The gallery (app/ui/gallery.py): a grid of cards, 16:9 previews.
GALLERY_GAP = 14              # between cards, and round the grid
GALLERY_CARD = 230            # the card width the number of columns aims at
GALLERY_SLACK = 2             # px the cards leave free, so the last column does not wrap
GALLERY_COLUMNS = (3, 5)      # the fewest and the most columns
GALLERY_TEXT_GAP = 6          # the preview to the title, the title to its date
GALLERY_INSET = 6             # a chip, the plate and a check from the preview's edges
GALLERY_PLATE_PAD = (1, 5)    # "scene · 214 MB": vertical, horizontal
GALLERY_PLATE_RADIUS = 3
GALLERY_CHECK = 18            # the subscribed check, the selection check
GALLERY_CHECK_HIT = 26        # the selection check's target, round it
GALLERY_SPINNER = 15          # "Subscribing…"
GALLERY_HINT_ICON = 14        # the + before "Click to subscribe"
GALLERY_HINT_GAP = 7
GALLERY_SELECT_EDGE = 2       # a selected card's edge
GALLERY_DIM = 0.5             # a card subscribed or already had
GALLERY_STILL_MAX = 640       # a preview's still is kept no larger than this, px
GALLERY_PAGE = 30             # wallpapers to a page
GALLERY_PLAYERS = 8           # previews that may animate at once
GALLERY_FRAME_MS = 50         # the animation's clock
GALLERY_LATE = 0.25           # a tick this late, twice running, rests the animation…
GALLERY_CALM = 2.0            # …until the clock has kept time this long
GALLERY_SETTLE_MS = 120       # previews are asked for once scrolling rests
GALLERY_PLAYERS_MS = 150      # who plays is worked out once per burst of arrivals
GALLERY_IMAGES = 90           # previews kept in memory at most (one page, or a list's view)
GALLERY_LIST_COLUMNS = {"type": 52, "size": 60, "mark": 104, "action": 96}
AUTHORS_WIDTH = 600           # the authors database dialog
AUTHORS_TABLE = 220           # its table of backups
AUTHORS_COLUMNS = {"taken": 112, "authors": 64, "size": 60}


# ---- Qt palette -----------------------------------------------------------

def _palette() -> QPalette:
    """What Qt paints without consulting the stylesheet.

    Palette colours end up on opaque grounds Qt fills itself, so the
    translucent tokens are composited over `bg.solid` first.
    """
    def solid(token: str) -> QColor:
        return composite(token, "bg.solid")

    p = QPalette()
    p.setColor(QPalette.Window, color("bg.solid"))
    p.setColor(QPalette.WindowText, color("text.body"))
    p.setColor(QPalette.Base, solid("surface.well"))
    p.setColor(QPalette.AlternateBase, solid("surface.zebra"))
    p.setColor(QPalette.Text, color("text.body"))
    p.setColor(QPalette.PlaceholderText, color("text.lo"))
    p.setColor(QPalette.Button, solid("surface.wash"))
    p.setColor(QPalette.ButtonText, color("text.body"))
    p.setColor(QPalette.BrightText, color("danger"))
    p.setColor(QPalette.Highlight, color("accent"))
    p.setColor(QPalette.HighlightedText, color("text.onAccent"))
    p.setColor(QPalette.Link, color("accent.hover"))
    p.setColor(QPalette.LinkVisited, color("accent.hover"))
    p.setColor(QPalette.ToolTipBase, solid("surface.popup"))
    p.setColor(QPalette.ToolTipText, color("text.body"))
    p.setColor(QPalette.Light, solid("border.strong"))
    p.setColor(QPalette.Midlight, solid("border.control"))
    p.setColor(QPalette.Mid, solid("border.hairline"))
    p.setColor(QPalette.Dark, solid("surface.well"))
    p.setColor(QPalette.Shadow, QColor(0, 0, 0))

    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, solid("text.disabled"))
    return p


# ---- Stylesheet -----------------------------------------------------------
#
# Written with $(token) placeholders and filled in from the tables above, so a
# value appears once, under its design name. Understood: a colour $(text.lo),
# a colour at part of its opacity $(accent/.3), a radius $(r.md) or space
# $(sp.8), a type style $(font:type.bodySm), a gradient $(grad:surface.glass),
# a component size $(px:field.error), and a drawing in a colour
# $(img:check/text.onAccent), with an optional stroke width after a third
# slash. Anything left unfilled is a typo, and test_theme.py fails on it.

_TEMPLATE = """
* { outline: none; }

QWidget {
    background: transparent;
    color: $(text.body);
}
QMainWindow, QDialog, QMessageBox { background: $(bg.solid); }

/* ---- panels ---- */
QGroupBox {
    background: $(grad:surface.glass);
    border: 1px solid $(border.hairline);
    border-radius: $(r.lg)px;
    margin-top: 24px;
    padding: 14px 12px 12px 12px;
    $(font:type.h3)
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 2px;
    padding: 0 2px 6px 2px;
    color: $(text.mid);
}

/* ---- buttons: the design's SecondaryButton, and AccentButton ---- */
QPushButton {
    background: $(surface.wash);
    border: 1px solid $(border.control);
    border-radius: $(r.md)px;
    padding: 6px 13px;
    color: $(text.body);
    $(font:type.bodySm)
}
QPushButton:hover { background: $(surface.washHover); border-color: $(border.strong); }
QPushButton:pressed { background: $(surface.washPress); border-color: $(border.strong); }
QPushButton:disabled {
    background: $(surface.washDisabled);
    border-color: $(border.control);
    color: $(text.disabled);
}

QToolButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: $(r.md)px;
    padding: 4px;
    color: $(text.mid);
}
QToolButton:hover { background: $(surface.raised); color: $(text.hi); }
QToolButton:pressed { background: $(surface.press); }

/* ---- text, number and choice inputs ---- */
QLineEdit, QAbstractSpinBox, QComboBox, QPlainTextEdit, QTextEdit {
    background: $(surface.well);
    border: 1px solid $(border.control);
    border-radius: $(r.md)px;
    padding: 6px 10px;
    color: $(text.body);
    selection-background-color: $(console.selection);
    selection-color: $(text.hi);
    $(font:type.bodySm)
}
QLineEdit:hover, QAbstractSpinBox:hover, QComboBox:hover {
    border-color: $(border.strong);
}
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus, QComboBox:on,
QPlainTextEdit:focus, QTextEdit:focus {
    border-color: $(border.focus);
}
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {
    background: $(surface.subtle);
    border-color: $(border.hairline);
    color: $(text.disabled);
}

/* Numbers are mono, so they are tabular; the arrows are a column of their own. */
QAbstractSpinBox {
    padding: 5px 30px 5px 10px;
    $(font:type.mono)
    font-size: 9pt;
}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    subcontrol-origin: border;
    width: 20px;
    background: transparent;
    border: none;
    border-left: 1px solid $(border.hairline);
}
QAbstractSpinBox::up-button {
    subcontrol-position: top right;
    border-bottom: 1px solid $(border.hairline);
    border-top-right-radius: $(r.md)px;
}
QAbstractSpinBox::down-button {
    subcontrol-position: bottom right;
    border-bottom-right-radius: $(r.md)px;
}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {
    background: $(surface.raised);
}
QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed {
    background: $(surface.press);
}
QAbstractSpinBox::up-arrow {
    image: url("$(img:chevU/text.mid/2)");
    width: 9px; height: 9px;
}
QAbstractSpinBox::down-arrow {
    image: url("$(img:chevD/text.mid/2)");
    width: 9px; height: 9px;
}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {
    image: url("$(img:chevU/text.disabled/2)");
}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {
    image: url("$(img:chevD/text.disabled/2)");
}

/* A number without arrows. Not Qt's NoButtons: under a stylesheet, Qt 6.12 then
   leaves the digits 1 px. */
QAbstractSpinBox[bare="true"] { padding: 5px 2px; }
QAbstractSpinBox[bare="true"]::up-button, QAbstractSpinBox[bare="true"]::down-button {
    width: 0; border: none;
}
QAbstractSpinBox[bare="true"]::up-arrow, QAbstractSpinBox[bare="true"]::down-arrow {
    image: none; width: 0; height: 0;
}

/* The popup opens below the box as a list, as the design's Dropdown does,
   rather than over it as a menu: a list's rows take the rules below, where a
   menu's would be drawn by Fusion with its own outline. */
QComboBox { padding-right: 28px; combobox-popup: 0; }
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 26px;
    border: none;
}
QComboBox::down-arrow {
    image: url("$(img:chevD/text.mid)");
    width: 13px; height: 13px;
}
QComboBox::down-arrow:disabled { image: url("$(img:chevD/text.disabled)"); }
QComboBox QAbstractItemView {
    background: $(surface.popup);
    border: 1px solid $(border.control);
    padding: 4px;
    outline: none;
    color: $(text.body);
    selection-background-color: $(accent.soft);
    selection-color: $(text.hi);
}
QComboBox QAbstractItemView::item {
    padding: 6px 8px;
    border: none;
    border-radius: 5px;
    min-height: 16px;
}
QComboBox QAbstractItemView::item:hover { background: $(surface.raised); }
QComboBox QAbstractItemView::item:selected { background: $(accent.soft); color: $(text.hi); }

/* ---- check boxes: the tick is drawn, and instant ----
   The same box in a list or tree row (the cleanup dialog ticks its folders
   there): left to Fusion, an unticked row draws no box at all on this ground. */
QCheckBox { spacing: 8px; }
QCheckBox:disabled { color: $(text.disabled); }
QCheckBox::indicator, QAbstractItemView::indicator {
    /* 15 px inside the border, as the design draws it: a 9 px tick and 3 px
       of padding round it (QSS counts width without the padding) */
    width: 9px; height: 9px;
    padding: 3px;
    border: 1px solid $(border.control);
    border-radius: $(r.sm)px;
    background: transparent;
}
QCheckBox::indicator:hover, QAbstractItemView::indicator:hover {
    background: $(surface.raised); border-color: $(border.strong);
}
QCheckBox::indicator:checked, QCheckBox::indicator:indeterminate,
QAbstractItemView::indicator:checked, QAbstractItemView::indicator:indeterminate {
    background: $(accent);
    border-color: $(accent);
}
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked {
    image: url("$(img:check/text.onAccent/2.4)");
}
QCheckBox::indicator:indeterminate, QAbstractItemView::indicator:indeterminate {
    image: url("$(img:dash/text.onAccent)");
}
QCheckBox::indicator:checked:hover, QCheckBox::indicator:indeterminate:hover,
QAbstractItemView::indicator:checked:hover, QAbstractItemView::indicator:indeterminate:hover {
    background: $(accent.hover); border-color: $(accent.hover);
}
QCheckBox::indicator:disabled { border-color: $(border.hairline); background: transparent; }
QCheckBox::indicator:checked:disabled, QCheckBox::indicator:indeterminate:disabled {
    background: $(accent/.4); border-color: transparent;
}

/* ---- lists, trees and tables ---- */
QAbstractItemView {
    background: $(surface.subtle);
    alternate-background-color: $(surface.zebra);
    border: 1px solid $(border.hairline);
    border-radius: $(r.md)px;
    selection-background-color: $(accent.soft);
    selection-color: $(text.hi);
}
/* Rows are painted here rather than from the palette, which holds opaque
   colours for what Qt fills itself: a table with alternating rows would
   otherwise lay solid bands over the glass. */
QAbstractItemView::item { padding: 3px 8px; border: none; background: transparent; }
QAbstractItemView::item:alternate { background: $(surface.zebra); }
QAbstractItemView::item:hover { background: $(surface.raised); }
QAbstractItemView::item:selected { background: $(accent.soft); color: $(text.hi); }
QTableView { gridline-color: $(border.hairline); }
QHeaderView { background: transparent; border: none; }
QHeaderView::section {
    background: $(surface.header);
    color: $(text.lo);
    border: none;
    border-bottom: 1px solid $(border.hairline);
    padding: 7px 12px;
    $(font:type.overline)
}
QHeaderView::section:hover { color: $(text.body); }
QHeaderView::up-arrow { image: url("$(img:sortUp/accent)"); width: 11px; height: 11px; }
QHeaderView::down-arrow { image: url("$(img:chevD/accent)"); width: 11px; height: 11px; }
QTableCornerButton::section { background: $(surface.header); border: none; }

/* ---- progress ---- */
QProgressBar {
    background: $(surface.well);
    border: none;
    border-radius: $(r.sm)px;
    min-height: 8px;
    text-align: center;
    color: $(text.hi);
    $(font:type.monoSm)
}
QProgressBar::chunk { background: $(accent); border-radius: $(r.sm)px; }

/* ---- scroll bars: a thin handle, no arrows ---- */
QScrollBar:vertical, QScrollBar:horizontal {
    background: transparent; border: none; margin: 0;
}
QScrollBar:vertical { width: 10px; }
QScrollBar:horizontal { height: 10px; }
QScrollBar::handle {
    background: $(surface.raisedHi);
    border: 2px solid transparent;
    border-radius: 5px;
    background-clip: padding;
}
QScrollBar::handle:hover { background: $(border.strong); }
QScrollBar::handle:pressed { background: $(text.lo); }
QScrollBar::handle:vertical { min-height: 30px; }
QScrollBar::handle:horizontal { min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; border: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---- menus and tool tips: the popup surface ---- */
QMenu {
    background: $(surface.popup);
    border: 1px solid $(border.control);
    padding: 4px;
    color: $(text.body);
    $(font:type.bodySm)
}
QMenu::item { padding: 6px 22px 6px 10px; border-radius: 5px; }
QMenu::item:selected { background: $(surface.raised); color: $(text.hi); }
QMenu::item:disabled { color: $(text.disabled); }
QMenu::separator { height: 1px; background: $(border.hairline); margin: 4px 6px; }
QToolTip {
    background: $(surface.popup);
    color: $(text.body);
    border: 1px solid $(border.control);
    padding: 5px 8px;
    $(font:type.label)
}

/* ---- misc chrome ---- */
QSplitter::handle { background: transparent; }
QSplitter::handle:horizontal { width: 10px; }
QSplitter::handle:vertical { height: 10px; }
QScrollArea { border: none; background: transparent; }

/* ---- the kit's fields and check box (app/ui/kit) ----
   They are Qt's own controls under the rules above; these add what the kit
   classes know and Qt does not. [forceState] draws a state without a pointer,
   for the kit preview. A field in error keeps its red edge under the pointer
   and in focus, and makes room below itself for the message. */
TextInput[forceState="hover"], SpinBox[forceState="hover"] {
    border-color: $(border.strong);
}
TextInput[forceState="focus"], SpinBox[forceState="focus"] { border-color: $(border.focus); }
TextInput[error="true"], TextInput[error="true"]:hover, TextInput[error="true"]:focus {
    border-color: $(danger);
}
TextInput[error="true"] { margin-bottom: $(px:field.error)px; }
/* its list paints its own rows, on its own popup ground */
DropdownPopup QListView { background: transparent; border: none; padding: 0; }
/* A PathField draws its own box; the line you type a path into is bare. */
PathField QLineEdit, PathField QLineEdit:hover, PathField QLineEdit:focus,
PathField QLineEdit:disabled {
    background: transparent; border: none; padding: 0; margin: 0;
    selection-background-color: $(console.selection);
    $(font:type.monoSm)
}
/* A Table and a RowList paint their own rows, on the card they sit in; the
   log's lines are painted on its console well. */
Table, RowList, LogView { background: transparent; border: none; border-radius: 0; }
/* A kit dialog paints its scrim and its panel itself; the bg.solid every
   QDialog takes above would lay an opaque sheet over the window it covers. */
OverlayDialog { background: transparent; }

/* Kit labels name their colour, so no label carries a stylesheet of its own. */
QLabel[tone="hi"] { color: $(text.hi); }
QLabel[tone="body"] { color: $(text.body); }
QLabel[tone="mid"] { color: $(text.mid); }
QLabel[tone="lo"] { color: $(text.lo); }
QLabel[tone="ok"] { color: $(ok); }
QLabel[tone="warn"] { color: $(warn); }
QLabel[tone="danger"] { color: $(danger); }
QLabel[tone="info"] { color: $(info); }
QLabel[tone="accent"] { color: $(accent.hover); }
QLabel[tone]:disabled { color: $(text.disabled); }

Checkbox { $(font:type.bodySm) spacing: $(px:check.gap)px; }
Checkbox[forceState="hover"]::indicator {
    background: $(surface.raised); border-color: $(border.strong);
}
Checkbox[forceState="hover"]::indicator:checked,
Checkbox[forceState="hover"]::indicator:indeterminate {
    background: $(accent.hover); border-color: $(accent.hover);
}
"""

# Sizes the stylesheet takes from the component metrics, as $(px:name).
_QSS_PX = {
    "field.error": FIELD_ERROR_HEIGHT,
    "check.gap": CHECK_GAP,
}

_PLACEHOLDER = re.compile(r"\$\(([^()]*)\)")

# Drawings the stylesheet needs that are not icons: the indeterminate check.
_QSS_SHAPES = {
    "dash": '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" '
            'viewBox="0 0 16 16"><rect x="2" y="6.2" width="12" height="3.6" '
            'rx="1.8" fill="currentColor"/></svg>',
}


def _asset_dir() -> Path:
    """Where the stylesheet's images go. The drawings live in Python (nothing
    to bundle), but a stylesheet only takes a file; the temp folder is fine for
    files rewritten at every start."""
    return Path(tempfile.gettempdir()) / "WallpaperEngineToolkit" / "qss"


def _asset(spec: str, folder: Path) -> str:
    """`check/text.onAccent/2.4` → a file holding that drawing, in that colour.

    Each file is named after its contents, so the window and a tray of another
    version, running side by side, never overwrite each other's drawings.
    """
    from .ui.kit import icons

    parts = spec.split("/")
    name, token = parts[0], parts[1]
    stroke = float(parts[2]) if len(parts) > 2 else None
    c = color(token)
    if name in _QSS_SHAPES:
        text = _QSS_SHAPES[name].replace("currentColor", c.name(QColor.HexRgb))
        if c.alpha() < 255:
            text = text.replace("<rect ", f'<rect fill-opacity="{c.alphaF():.3f}" ')
    else:
        text = icons.svg(name, c, stroke=stroke)
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    path = folder / f"{name}-{digest}.svg"
    try:
        if not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    except OSError:
        pass            # a missing tick is not worth refusing to start over
    return path.as_posix()


def _qss_gradient(name: str) -> str:
    stops = GRADIENTS[name]
    if name in ("surface.glass", "surface.glassHover"):
        rad = math.radians(GLASS_ANGLE)
        dx, dy = math.sin(rad) / 2, -math.cos(rad) / 2
        coords = f"x1:{0.5 - dx:.3f}, y1:{0.5 - dy:.3f}, x2:{0.5 + dx:.3f}, y2:{0.5 + dy:.3f}"
    else:
        coords = "x1:0, y1:0, x2:0, y2:1"
    parts = ", ".join(f"stop:{pos:g} {parse(value).name(QColor.HexArgb).upper()}"
                      for pos, value in stops)
    return f"qlineargradient({coords}, {parts})"


def stylesheet(asset_dir: Path | None = None) -> str:
    """The stylesheet for every standard control, filled in from the tokens."""
    folder = asset_dir or _asset_dir()

    def fill(match: re.Match) -> str:
        key = match.group(1)
        try:
            if key.startswith("font:"):
                return qss_font(key[5:])
            if key.startswith("img:"):
                return _asset(key[4:], folder)
            if key.startswith("grad:"):
                return _qss_gradient(key[5:])
            if key.startswith("px:"):
                return str(_QSS_PX[key[3:]])
            if key in RADIUS:
                return str(RADIUS[key])
            if key in SPACING:
                return str(SPACING[key])
            if "/" in key:
                token, alpha = key.split("/")
                return css(token, float(alpha))
            return css(key)
        except (KeyError, ValueError):
            return match.group(0)      # left in place for the test to find

    return _PLACEHOLDER.sub(fill, _TEMPLATE)


def unresolved(qss: str) -> list[str]:
    """Placeholders a stylesheet still carries — each one a misspelt token."""
    return _PLACEHOLDER.findall(qss)


# ---- Applying it ----------------------------------------------------------

def icon_path() -> Path:
    """assets/icon.ico, both from source and from inside the bundled exe."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets" / "icon.ico"


def app_icon() -> QIcon:
    path = icon_path()
    return QIcon(str(path)) if path.exists() else QIcon()


def apply(app: QApplication, *, styled: bool = True) -> None:
    """Paint the whole application. Call once, before building any window.

    Also reads Windows' own animation switch: with animations off there, the
    app's motion is off too.

    `styled=False` leaves the stylesheet out: the style, palette, font and
    icon only. The tray tracker's one widget is its menu, which draws itself
    (see tray_menu), and the sheet — a few hundred rules, parsed once and then
    consulted by every widget — is the biggest thing a process that sits at
    below-normal priority all day would otherwise load for nothing.
    """
    from . import animations

    animations.ENABLED = not animations.reduced_motion()

    app.setStyle("Fusion")
    app.setPalette(_palette())
    app.setFont(font("type.body"))
    if styled:
        app.setStyleSheet(stylesheet())
    app.setWindowIcon(app_icon())



# -- the tray menu (`Tray and Notifications`): a popup of its own, 268 px wide
# on `surface.overlay`; the tray process draws it without the stylesheet.

TRAY_MENU_WIDTH = 268
TRAY_MENU_PAD = 5          # frame + padding, 1 + 4
TRAY_MENU_RADIUS = R_LG    # the design's 9, the nearest token
TRAY_ROW_HEIGHT = 32       # 8 + a 16 px line + 8
TRAY_ROW_PAD = 11          # left and right inside a row
TRAY_ROW_GAP = 11          # icon to label
TRAY_ICON_BOX = 16
TRAY_HEADER_HEIGHT = 53    # 10 + the two lines (17 + 2 + 15) + 9
TRAY_HEADER_PAD = (11, 10)  # left, top
TRAY_HEADER_GAP = 10       # ring to words
TRAY_HEADER_LINE_GAP = 2   # the title to its line
TRAY_HEADER_RING = 24
TRAY_DIVIDER_HEIGHT = 11   # the hairline, 5 above and 5 below
TRAY_DIVIDER_INSET = 9
