"""The kit preview: the design system, drawn by the app's own code.

A development tool, not part of the app: it is not bundled and nothing in `app/`
imports it. It lays out every token, type style, icon and loop the way the
design system page does, so a change to the theme can be looked at in one
place, and compared with the design's own pictures.

    .venv\\Scripts\\python.exe tools\\kit_preview.py
    .venv\\Scripts\\python.exe tools\\kit_preview.py --grab icons icons.png

`--grab <section> <out.png>` renders one section offscreen at 100 % and saves
it; `--grab all <folder>` saves every section, and `--grab dialogs <folder>`
each dialog open over a made-up page. The sections are the design
system's: color, type, space, motion, icons, controls (Qt's own widgets under
the stylesheet), then the kit's buttons, inputs, selection, chips and panels,
each state in a row, and its data display: fields, progress, cards, tables
(33 000 made-up rows to scroll) and empty states with steps; and feedback:
the log, toasts, the status line and the dialogs; and the frame: the title
bar, the sidebar's items in each state, the rail, the page header. Each kit
step adds its own. Nothing shown comes from this machine's library: previews are
painted into a temp folder.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

GRAB = "--grab" in sys.argv[1:]
if GRAB:
    # Offscreen has no fonts of its own; point it at Windows' so a grab uses
    # the faces the app does.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QPA_FONTDIR",
                          str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"))

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QEventLoop, QPointF, QRectF, QSize, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QProgressBar, QPushButton,
    QScrollArea, QSizePolicy, QSpinBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app import animations, theme  # noqa: E402
from app.ui.kit import base as kit_base, icons  # noqa: E402

PAGE_WIDTH = 1440
PAGE_PADDING = (48, 44, 48, 64)      # left, top, right, bottom, as the design page


# ---- small builders -----------------------------------------------------------

def text(content: str, type_token: str = "type.bodySm", color: str = "text.body",
         wrap: bool = False) -> QLabel:
    label = QLabel(content)
    label.setFont(theme.font(type_token))
    label.setStyleSheet(f"color: {theme.css(color)};")
    label.setWordWrap(wrap)
    return label


def overline(content: str) -> QLabel:
    return text(content, "type.overline", "text.lo")


def divider(token: str = "border.hairline") -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background: {theme.css(token)};")
    return line


class Page(QWidget):
    """The design system page's ground: `bg.app`, like the app's window. It is
    the surface the kit's controls draw their shadows and focus rings on."""

    def __init__(self):
        super().__init__()
        kit_base.declare(self)
        self.setFocusPolicy(Qt.ClickFocus)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        theme.paint_app_background(painter, self.rect())
        kit_base.paint(painter, self, event.rect())


class Section(QWidget):
    """A numbered section: "01  Colour", a line of description, then content."""

    def __init__(self, number: int, title: str, description: str = ""):
        super().__init__()
        self.hover_rows: list = []      # (table, row) drawn under the pointer in a grab
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, 34, 0, 34)
        self.body.setSpacing(18)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(text(f"{number:02d}", "type.label", "accent.hover"),
                       0, Qt.AlignBottom)
        head.addWidget(text(title, "type.h1", "text.hi"), 0, Qt.AlignBottom)
        head.addStretch()
        self.body.addLayout(head)
        if description:
            note = text(description, "type.bodySm", "text.mid", wrap=True)
            note.setMaximumWidth(760)
            # In a row with a stretch, so its wrapped height is measured at the
            # 760 px it gets, not at the page's width: measured wide, two lines
            # count as one and every row below is squeezed.
            line = QHBoxLayout()
            line.addWidget(note, 1)
            line.addStretch(0)
            self.body.addLayout(line)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.fillRect(QRectF(0, 0, self.width(), 1), theme.color("border.hairline"))


# ---- 01 colour -------------------------------------------------------------------

COLOR_GROUPS = (
    ("Background & chrome", ("bg.", "chrome.", "nav.", "scrim")),
    ("Surface", ("surface.",)),
    ("Border", ("border.", "focus.", "sheen")),
    ("Text", ("text.",)),
    ("Accent & status", ("accent", "ok", "warn", "danger", "info")),
    ("Console", ("console.",)),
    ("Brand, thumbs and the gallery's cards", ("brand.", "thumb.", "gallery.")),
    ("Tray", ("tray.",)),
)


class Swatch(QWidget):
    """A token painted as the design shows it: over the page, with a hairline."""

    def __init__(self, token: str):
        super().__init__()
        self.token = token
        self.setFixedSize(38, 38)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self.token == "bg.app":
            painter.setBrush(theme.app_background(self.rect()))
        elif self.token in theme.GRADIENTS:
            painter.setBrush(QBrush(theme.gradient(self.token, rect)))
        else:
            painter.setBrush(theme.color(self.token))
        painter.setPen(QPen(theme.color("border.hairline"), 1))
        painter.drawRoundedRect(rect, theme.R_ROW, theme.R_ROW)


def _gradient_text(name: str) -> str:
    """A gradient's stops, short: `.115 → .05 → .015 white`, or the colours."""
    stops = [theme.parse(value) for _, value in theme.GRADIENTS[name]]
    if all(c.rgb() == 0xFFFFFFFF for c in stops):
        return " → ".join(f"{c.alphaF():.3f}".rstrip("0").lstrip("0") for c in stops) + " white"
    return " → ".join(c.name().upper() for c in stops)


def color_section() -> Section:
    section = Section(1, "Colour",
                      "Glass panels are translucent: a colour is only legible if it "
                      "survives the panel wash over the app gradient. Panel ground "
                      f"measures ≈{theme.panel_ground().name().upper()} — text.lo is the "
                      f"floor at {theme.contrast(theme.color('text.lo'), theme.panel_ground()):.1f}:1.")
    entries = [(name, _gradient_text(name)) for name in theme.GRADIENTS]
    entries += list(theme.TOKENS.items())
    for title, prefixes in COLOR_GROUPS:
        group = [(n, v) for n, v in entries if n.startswith(prefixes)]
        entries = [(n, v) for n, v in entries if not n.startswith(prefixes)]
        box = QVBoxLayout()
        box.setSpacing(12)
        box.addWidget(overline(title))
        grid = QGridLayout()
        grid.setHorizontalSpacing(22)
        grid.setVerticalSpacing(14)
        for i, (name, value) in enumerate(group):
            cell = QHBoxLayout()
            cell.setSpacing(10)
            cell.addWidget(Swatch(name))
            words = QVBoxLayout()
            words.setSpacing(1)
            words.addWidget(text(name, "type.bodySm", "text.body"))
            value_label = text(value, "type.monoSm", "text.lo")
            # a long value is cut at the column, as the design's ellipsis does
            value_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            words.addWidget(value_label)
            cell.addLayout(words, 1)
            grid.addLayout(cell, i // 3, i % 3)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        box.addLayout(grid)
        section.body.addLayout(box)
        section.body.addSpacing(8)
    assert not entries, f"tokens in no group: {entries}"
    return section


# ---- 02 type ----------------------------------------------------------------------

TYPE_SAMPLES = {
    "type.display": "412/1000",
    "type.numeric": "33 421",
    "type.count": "4 / 201",
    "type.metricLg": "≈6 min",
    "type.metric": "1 000",
    "type.h1": "Toolkit for Wallpaper Engine",
    "type.hero": "Nothing to review yet",
    "type.h2": "Tracker",
    "type.h3": "The four steps",
    "type.body": "Move 1 000 new folders in",
    "type.bodySm": "Drawn at random from 8 204 not shown",
    "type.label": "Verify after move",
    "type.labelStrong": "Move empties the source folder",
    "type.caption": "kept for 30 days",
    "type.overline": "The loop",
    "type.chip": "New author",
    "type.mono": r"D:\reserve\1234567890",
    "type.monoSm": "412 / 1 000 · 41%",
}


def _type_spec(token: str) -> str:
    spec = theme.TYPE[token]
    parts = [f"{spec.px:g}px/{spec.line:g}", str(spec.weight), "mono" if spec.mono else "sans"]
    if spec.tracking:
        parts.append(f".{round(spec.tracking * 100):02d}em")
    if spec.upper:
        parts.append("UPPER")
    return " · ".join(parts)


def type_section() -> Section:
    section = Section(2, "Typography",
                      "Segoe UI Variable Text for prose and UI; Consolas for anything "
                      "counted, pathed or logged. Numerals in mono are tabular so "
                      "columns do not jitter while counting.")
    for token in theme.TYPE:
        row = QHBoxLayout()
        row.setSpacing(14)
        name = QVBoxLayout()
        name.setContentsMargins(0, 0, 0, 0)
        name.setSpacing(1)
        name.addWidget(text(token, "type.bodySm", "text.body"))
        name.addWidget(text(_type_spec(token), "type.monoSm", "text.lo"))
        holder = QWidget()
        holder.setLayout(name)
        holder.setFixedWidth(216)
        row.addWidget(holder)
        sample = text(TYPE_SAMPLES.get(token, token), token,
                      "text.lo" if token in ("type.caption", "type.overline") else "text.hi")
        row.addWidget(sample, 1)
        section.body.addLayout(row)
        section.body.addWidget(divider())
    return section


# ---- 03 space, radius, elevation ------------------------------------------------------

class Bar(QWidget):
    """A spacing step: the width it names, in accent."""

    def __init__(self, width: int):
        super().__init__()
        self.setFixedSize(width + 2, 36)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(theme.color("accent.soft"))
        painter.setPen(QPen(QColor(theme.css("accent", 0.55)), 1))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 2, 2)


def paint_tile(painter: QPainter, rect: QRectF, radius: float, elev: str = "elev.0",
               border: str = "border.hairline") -> None:
    """A glass tile with a radius and an elevation, painted the way GlassPanel will be."""
    radius = min(radius, rect.height() / 2)
    e = theme.ELEVATION[elev]
    if not e.inset:
        theme.paint_shadow(painter, rect, elev, radius)
    painter.setBrush(QBrush(theme.gradient("surface.glass", rect)))
    painter.setPen(QPen(theme.color(border), 1))
    painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    if e.inset:
        theme.paint_shadow(painter, rect, elev, radius)
    if e.sheen:
        # the inset top light: a line one px inside the top edge
        sheen = QColor(255, 255, 255)
        sheen.setAlphaF(e.sheen)
        painter.setPen(QPen(sheen, 1))
        y = rect.top() + 1.5
        painter.drawLine(QPointF(rect.left() + radius, y), QPointF(rect.right() - radius, y))


class Tile(QWidget):
    """One radius specimen."""

    def __init__(self, width: int, height: int, radius: float):
        super().__init__()
        self.radius = radius
        self.setFixedSize(width, height)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        paint_tile(painter, QRectF(self.rect()), self.radius, border="border.control")


class ElevationRow(QWidget):
    """The five elevations side by side, in one widget so a shadow can spread
    past its own tile the way it does in the app."""

    TILE = QSize(96, 52)
    GAP = 28
    TOP = 40          # room for elev.3 to fade out above its tile, not be cut

    def __init__(self):
        super().__init__()
        reach = max(e.dy + 3 * e.blur / 2 for e in theme.ELEVATION.values())
        self.setFixedSize(len(theme.ELEVATION) * (self.TILE.width() + self.GAP),
                          int(self.TOP + self.TILE.height() + reach))

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        tiles = []
        for i, name in enumerate(theme.ELEVATION):
            rect = QRectF(i * (self.TILE.width() + self.GAP) + 6, self.TOP,
                          self.TILE.width(), self.TILE.height())
            paint_tile(painter, rect, theme.R_LG, name)
            tiles.append((name, rect))
        painter.setFont(theme.font("type.monoSm"))
        for name, rect in tiles:
            below = QRectF(rect.left() - 20, rect.bottom() + 8, rect.width() + 40, 16)
            painter.setPen(theme.color("text.body"))
            painter.drawText(below, Qt.AlignHCenter, name)
            painter.setPen(theme.color("text.lo"))
            painter.drawText(below.translated(0, 18), Qt.AlignHCenter, ELEVATION_NOTES[name])


def _captioned(widget: QWidget, name: str, note: str) -> QVBoxLayout:
    column = QVBoxLayout()
    column.setSpacing(7)
    column.addWidget(widget, 0, Qt.AlignHCenter)
    column.addWidget(text(name, "type.monoSm", "text.body"), 0, Qt.AlignHCenter)
    column.addWidget(text(note, "type.monoSm", "text.lo"), 0, Qt.AlignHCenter)
    return column


RADIUS_NOTES = {"r.sm": "chips, thumbs", "r.md": "buttons, inputs", "r.row": "rows, nav items",
                "r.lg": "cards, panels", "r.xl": "dialogs", "r.pill": "badges, toggles"}
ELEVATION_NOTES = {"elev.0": "flush, inside a card", "elev.1": "controls",
                   "elev.2": "cards, panels", "elev.3": "dialog, menu, toast",
                   "elev.inset": "wells, pressed"}


def space_section() -> Section:
    section = Section(3, "Spacing, radius, elevation")

    section.body.addWidget(overline("Spacing — 2px base"))
    bars = QHBoxLayout()
    bars.setSpacing(16)
    for name, value in theme.SPACING.items():
        column = QVBoxLayout()
        column.setSpacing(6)
        column.addWidget(Bar(value), 0, Qt.AlignHCenter | Qt.AlignBottom)
        column.addWidget(text(name, "type.monoSm", "text.lo"), 0, Qt.AlignHCenter)
        bars.addLayout(column)
    bars.addStretch()
    section.body.addLayout(bars)
    section.body.addWidget(divider())

    section.body.addWidget(overline("Radius"))
    radii = QHBoxLayout()
    radii.setSpacing(24)
    for name, value in theme.RADIUS.items():
        radii.addLayout(_captioned(Tile(58, 42, value),
                                   name, f"{value}px · {RADIUS_NOTES[name]}"))
    radii.addStretch()
    section.body.addLayout(radii)
    section.body.addWidget(divider())

    section.body.addWidget(overline("Elevation"))
    section.body.addWidget(ElevationRow())
    return section


# ---- 05 icons ---------------------------------------------------------------------

class IconTile(QWidget):
    def __init__(self, name: str):
        super().__init__()
        self.name = name
        self.setFixedSize(138, 60)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setBrush(QBrush(theme.gradient("surface.glass", rect)))
        painter.setPen(QPen(theme.color("border.hairline"), 1))
        painter.drawRoundedRect(rect, theme.R_LG, theme.R_LG)
        glyph = icons.pixmap(self.name, "text.body", 16, self.devicePixelRatioF())
        painter.drawPixmap(QPointF((self.width() - 16) / 2, 13), glyph)
        painter.setFont(theme.font("type.monoSm"))
        painter.setPen(theme.color("text.lo"))
        painter.drawText(QRectF(0, 36, self.width(), 16), Qt.AlignHCenter, self.name)


DESIGN_SET = 26


def icons_section() -> Section:
    section = Section(5, "Icons",
                      "16px grid, 1.3px stroke, no fill, drawn in any token. 18px in "
                      "empty states, 13px inline with 11px text. The first 26 are the "
                      "design system's set; the rest are glyphs the screens use.")
    for title, names in (("The set", icons.NAMES[:DESIGN_SET]),
                         ("From the screens", icons.NAMES[DESIGN_SET:])):
        section.body.addWidget(overline(title))
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, name in enumerate(names):
            grid.addWidget(IconTile(name), i // 9, i % 9)
        grid.setColumnStretch(9, 1)
        section.body.addLayout(grid)
    return section


# ---- 04 motion ----------------------------------------------------------------------

class Specimen(QWidget):
    """A live loop, painted from its shared driver the way kit widgets will."""

    def __init__(self, kind: str, size: QSize):
        super().__init__()
        self.kind = kind
        self.driver = animations.loop(kind)
        self.setFixedSize(size)
        self.driver.subscribe(self)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        getattr(self, f"_paint_{self.kind}")(painter)

    def _paint_spin(self, painter: QPainter) -> None:
        rect = QRectF(4, 4, 34, 34).adjusted(2, 2, -2, -2)
        painter.setPen(QPen(theme.color("surface.well"), 4))
        painter.drawEllipse(rect)
        painter.setPen(QPen(theme.color("accent"), 4, Qt.SolidLine, Qt.RoundCap))
        start = 90 - self.driver.value()
        painter.drawArc(rect, int(start * 16), int(-90 * 16))
        if not animations.ENABLED:
            painter.setFont(theme.font("type.bodySm"))
            painter.setPen(theme.color("text.mid"))
            painter.drawText(QRectF(48, 0, 120, 42), Qt.AlignVCenter, "working")

    def _paint_pulse(self, painter: QPainter) -> None:
        dot = theme.color("accent")
        dot.setAlphaF(self.driver.value())
        painter.setPen(Qt.NoPen)
        painter.setBrush(dot)
        painter.drawEllipse(QRectF(4, 17, 8, 8))
        painter.setFont(theme.font("type.bodySm"))
        painter.setPen(theme.color("text.body"))
        painter.drawText(QRectF(20, 0, 200, 42), Qt.AlignVCenter, "step 2 of 4")

    def _paint_shimmer(self, painter: QPainter) -> None:
        painter.setPen(Qt.NoPen)
        for i, width in enumerate((0.8, 0.55, 0.65)):
            bar = theme.color("surface.raised")
            bar.setAlphaF(bar.alphaF() * self.driver.value(delay=200 * i))
            painter.setBrush(bar)
            painter.drawRoundedRect(QRectF(0, 6 + 14 * i, self.width() * width, 8), 4, 4)

    def _paint_indeterminate(self, painter: QPainter) -> None:
        track = QRectF(0, (self.height() - 8) / 2, self.width(), 8)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color("surface.well"))
        painter.drawRoundedRect(track, 4, 4)
        sweep = track.width() * 0.38
        # translateX(-100%) → translateX(265%) of the sweep's own width
        x = track.left() + sweep * (-1.0 + 3.65 * self.driver.value())
        grad = QLinearGradient(QPointF(x, 0), QPointF(x + sweep, 0))
        clear = theme.color("accent")
        clear.setAlpha(0)
        grad.setColorAt(0, clear)
        grad.setColorAt(0.5, theme.color("accent"))
        grad.setColorAt(1, clear)
        painter.save()
        path_rect = track
        painter.setClipRect(path_rect)
        painter.setBrush(QBrush(grad))
        painter.drawRoundedRect(QRectF(x, track.top(), sweep, track.height()), 4, 4)
        painter.restore()


MOTION_ROWS = (
    ("motion.fast", f"{animations.FAST}ms · ease.standard", "hover tint, icon colour"),
    ("motion.base", f"{animations.BASE}ms · ease.standard", "button fill, toggle knob, cross-fade"),
    ("motion.slow", f"{animations.SLOW}ms · ease.standard", "progress width, panel expand/collapse"),
    ("ease.standard", "cubic-bezier(.2,.7,.3,1)", "everything except spinners"),
    ("flash", f"{animations.FLASH}ms · ease.standard", "a count that changed by itself"),
)


def motion_section() -> Section:
    state = "on" if animations.ENABLED else "off (Windows animations are off)"
    section = Section(4, "Motion",
                      "Three durations and one curve carry the whole app; the loops "
                      "share one clock per kind and stop when nothing shows them. "
                      f"Motion is {state}.")
    for name, value, use in MOTION_ROWS:
        row = QHBoxLayout()
        label = text(name, "type.bodySm", "text.body")
        label.setFixedWidth(196)
        row.addWidget(label)
        timing = text(value, "type.monoSm", "accent.hover")
        timing.setFixedWidth(266)
        row.addWidget(timing)
        row.addWidget(text(use, "type.bodySm", "text.mid"), 1)
        section.body.addLayout(row)
        section.body.addWidget(divider())

    section.body.addWidget(overline("Loops, live"))
    specimens = QHBoxLayout()
    specimens.setSpacing(28)
    for kind, size in (("spin", QSize(170, 42)), ("pulse", QSize(170, 42)),
                       ("shimmer", QSize(220, 42)), ("indeterminate", QSize(220, 42))):
        period = animations.LOOPS[kind][0]
        specimens.addLayout(_captioned(Specimen(kind, size), f"anim.{kind}", f"{period}ms"))
    specimens.addStretch()
    section.body.addLayout(specimens)
    return section


# ---- standard controls ------------------------------------------------------------

def _row(label: str, *widgets: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(14)
    name = text(label, "type.bodySm", "text.body")
    name.setFixedWidth(196)
    row.addWidget(name)
    for widget in widgets:
        row.addWidget(widget)
    row.addStretch()
    return row


def _disabled(widget: QWidget) -> QWidget:
    widget.setEnabled(False)
    return widget


def controls_section() -> Section:
    """The standard Qt controls used by dialogs and kit editors."""
    section = Section(6, "Standard controls",
                      "Qt's own widgets, drawn by the stylesheet theme.py generates: "
                      "Every state that "
                      "can be set without a pointer is shown.")

    start = QPushButton(icons.icon("play", "text.onAccent"), "Start run")
    stopped = QPushButton(icons.icon("play", "text.onAccent"), "Start run")
    section.body.addLayout(_row("QPushButton", start, _disabled(stopped),
                                QPushButton(icons.icon("refresh"), "Rescan"),
                                QPushButton("Playlist settings"),
                                _disabled(QPushButton(icons.icon("stop"), "Stop"))))

    filled = QLineEdit("sunset")
    empty = QLineEdit()
    empty.setPlaceholderText("Filter by author…")
    off = QLineEdit()
    off.setPlaceholderText("Filter by author…")
    for field in (filled, empty, off):
        field.setFixedWidth(190)
    section.body.addLayout(_row("QLineEdit", empty, filled, _disabled(off)))

    spin = QSpinBox()
    spin.setRange(1, 100000)
    spin.setValue(1000)
    top = QSpinBox()
    top.setRange(1, 1000)
    top.setValue(1000)
    minutes = QSpinBox()
    minutes.setSuffix(" min")
    minutes.setValue(5)
    section.body.addLayout(_row("QSpinBox", spin, top, minutes, _disabled(QSpinBox())))

    combo = QComboBox()
    combo.addItems(["Random from unused", "Random from all", "Oldest first"])
    combo.setFixedWidth(200)
    still = QComboBox()
    still.addItems(["Random from unused"])
    still.setFixedWidth(200)
    section.body.addLayout(_row("QComboBox", combo, _disabled(still)))

    on = QCheckBox("Verify after move")
    on.setChecked(True)
    partly = QCheckBox("Some selected")
    partly.setTristate(True)
    partly.setCheckState(Qt.PartiallyChecked)
    locked = QCheckBox("Verify after move")
    locked.setChecked(True)
    section.body.addLayout(_row("QCheckBox", QCheckBox("Verify after move"), on, partly,
                                _disabled(QCheckBox("Verify after move")), _disabled(locked)))

    bars = []
    for value in (0, 41, 100):
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(value)
        bar.setTextVisible(value == 41)
        bar.setFixedWidth(200)
        bars.append(bar)
    section.body.addLayout(_row("QProgressBar", *bars))

    items = QListWidget()
    items.addItems([f"folder {n:04d}" for n in range(1, 30)])
    items.setCurrentRow(2)
    items.setFixedSize(240, 150)
    table = QTableWidget(12, 2)
    table.setHorizontalHeaderLabels(["Folder path", "Copies"])
    table.setAlternatingRowColors(True)
    for row in range(12):
        table.setItem(row, 0, QTableWidgetItem(f"folder {row + 1:04d}"))
        table.setItem(row, 1, QTableWidgetItem("2"))
    table.selectRow(1)
    table.setFixedSize(360, 150)
    table.setSortingEnabled(True)
    table.sortByColumn(0, Qt.AscendingOrder)
    section.body.addLayout(_row("Lists and tables", items, table))

    box = QGroupBox("QGroupBox")
    inside = QVBoxLayout(box)
    inside.addWidget(text("A standard Qt group box, with its title above.",
                          "type.bodySm", "text.mid"))
    box.setFixedWidth(420)
    section.body.addLayout(_row("QGroupBox", box))
    return section


# ---- kit controls: a state table like the design system's ------------------------------

NAME_COLUMN = 210


class StateTable:
    """Rows of one component, a column per state, as the design system lays
    out its Buttons, Inputs and Selection sections."""

    def __init__(self, section: Section, columns: tuple[str, ...]):
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(13)
        self.grid.setColumnMinimumWidth(0, NAME_COLUMN)
        for i, name in enumerate(columns, start=1):
            self.grid.addWidget(overline(name), 0, i)
            self.grid.setColumnStretch(i, 1)
        self.grid.addWidget(divider(), 1, 0, 1, len(columns) + 1)
        self.width = len(columns) + 1
        self.row = 2
        section.body.addLayout(self.grid)

    def add(self, name: str, note: str, *widgets: QWidget) -> None:
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addWidget(text(name, "type.bodySm", "text.body"))
        if note:
            words.addWidget(text(note, "type.monoSm", "text.lo"))
        self.grid.addLayout(words, self.row, 0)
        for i, widget in enumerate(widgets, start=1):
            self.grid.addWidget(widget, self.row, i, Qt.AlignLeft | Qt.AlignVCenter)
        self.grid.addWidget(divider("chrome.divider"), self.row + 1, 0, 1, self.width)
        self.row += 2


def in_state(widget: QWidget, state: str | None) -> QWidget:
    """A kit control shown in one state: None, hover, pressed, focus or disabled."""
    if state == "disabled":
        widget.setEnabled(False)
    elif state:
        widget.force_state = state
    return widget


BUTTON_STATES = ("DEFAULT", "HOVER", "PRESSED", "DISABLED", "FOCUS")
_BUTTON_ORDER = (None, "hover", "pressed", "disabled", "focus")


def buttons_section() -> Section:
    from app.ui.kit import (AccentButton, DangerButton, FavoritesButton, GhostButton,
                            IconButton, SecondaryButton)

    section = Section(7, "Buttons",
                      "Every interactive widget has these five states. Hover is the "
                      "pointer only; the focus ring shows on keyboard focus only. The "
                      "fill eases over motion.base; the box never moves.")
    table = StateTable(section, BUTTON_STATES)

    def favorites(on: bool) -> FavoritesButton:
        button = FavoritesButton()
        button.set_note("4\u00a0997")
        button.setChecked(on)
        return button

    rows = (
        ("AccentButton", "one per screen", lambda: AccentButton("Start run")),
        ("SecondaryButton", "default weight", lambda: SecondaryButton("Playlist settings")),
        ("DangerButton", "destructive only", lambda: DangerButton("Delete")),
        ("GhostButton", "inline, low weight", lambda: GhostButton("Open folder")),
        ("GhostButton outlined", "page header", lambda: GhostButton("Skip for now", outlined=True)),
        ("IconButton", "30×30 · 16px glyph", lambda: IconButton("refresh", "Refresh")),
        ("IconButton sm", "22×22 · 13px glyph", lambda: IconButton("chevR", "Next page", size="sm")),
        ("FavoritesButton", "favorites only", lambda: favorites(False)),
        ("FavoritesButton on", "heart full", lambda: favorites(True)),
    )
    for name, note, make in rows:
        table.add(name, note, *(in_state(make(), state) for state in _BUTTON_ORDER))

    section.body.addWidget(overline("Content and sizes"))
    row = QHBoxLayout()
    row.setSpacing(16)
    for widget in (AccentButton("Start run", icon="play"),
                   SecondaryButton("Open destination", icon="folder"),
                   GhostButton("Paste path", icon="clipboard", key="Ctrl+V"),
                   GhostButton("Open log", size="sm"),
                   SecondaryButton("Retry", size="sm"),
                   AccentButton("Choose folders", size="lg"),
                   SecondaryButton("Paste path", icon="clipboard", key="Ctrl+V", size="lg")):
        row.addWidget(widget)
    row.addStretch()
    section.body.addLayout(row)
    section.body.addWidget(text("sm: inline actions in a card header · md: the default · lg: an "
                                "empty state's one action. Every variant of a size has the "
                                "same box, so a row of them lines up.",
                                "type.bodySm", "text.mid", wrap=True))
    return section


def inputs_section() -> Section:
    from app.ui.kit import Dropdown, DropdownPopup, SpinBox, TextInput

    section = Section(8, "Text, number and choice inputs",
                      "Qt's own fields under the generated stylesheet, with the inset "
                      "shade and the focus ring the kit adds. A field you type into shows "
                      "its ring whenever it has focus; a Dropdown only from the keyboard.")
    table = StateTable(section, ("DEFAULT", "HOVER", "FOCUS", "DISABLED", "ERROR / AT MAX"))

    def field(value: str = "", *, search: bool = False, placeholder="Filter by author…"):
        widget = TextInput(value, placeholder=placeholder, search=search)
        widget.setFixedWidth(190)
        return widget

    wrong = field("rain?")
    wrong.set_error("no author by that name")
    table.add("TextInput", "placeholder = text.lo",
              field(), in_state(field(), "hover"), in_state(field("rain"), "focus"),
              in_state(field(), "disabled"), wrong)
    missing = field("zzz", search=True, placeholder="Filter…")
    missing.set_error("nothing matches")
    table.add("TextInput search", "leading glyph",
              field(search=True, placeholder="Filter…"),
              in_state(field(search=True, placeholder="Filter…"), "hover"),
              in_state(field("dune", search=True, placeholder="Filter…"), "focus"),
              in_state(field(search=True, placeholder="Filter…"), "disabled"), missing)

    def spin(maximum: int = 100_000):
        return SpinBox(minimum=1, maximum=maximum, value=1000)

    table.add("SpinBox", "tabular numerals, 1 000",
              spin(), in_state(spin(), "hover"), in_state(spin(), "focus"),
              in_state(spin(), "disabled"), spin(1000))

    def choice(prefix: str = ""):
        widget = Dropdown(prefix=prefix)
        for option in ("Random from unused", "Random from all", "Oldest first", "By author"):
            widget.add_item(option)
        widget.setFixedWidth(190)
        return widget

    table.add("Dropdown", "closed / open below",
              choice(), in_state(choice(), "hover"), in_state(choice(), "focus"),
              in_state(choice(), "disabled"),
              text("see open state below", "type.monoSm", "text.lo"))

    def sources():
        widget = Dropdown()
        widget.add_section("Your folders")
        widget.add_item("all", count=12547)
        widget.add_item("filter", count=836)
        widget.add_item("new", count=3366)
        widget.add_separator()
        for option in ("All folders", "Not in any folder", "Everything you have"):
            widget.add_item(option)
        widget.setCurrentIndex(3)
        widget.setFixedWidth(190)
        return widget

    sort = choice("Sort")
    sort.clear()
    for option in ("Known first", "Most new", "A to Z"):
        sort.add_item(option)
    table.add("Dropdown extras", "prefix, section, counts",
              sort, sources(), in_state(sources(), "focus"))

    section.body.addSpacing(10)
    row = QHBoxLayout()
    row.setSpacing(40)
    for build, hot, note in ((choice, 1, "Dropdown open: the popup on surface.popup at elev.3, 4px "
                                 "padding, rows at r.sm. The chosen row carries accent.soft "
                                 "and a check; the hovered row surface.raised."),
                        (sources, 2, "Section rows (YOUR FOLDERS) and separators are never "
                                  "chosen; counts sit right in mono, and the closed box "
                                  "shows the chosen row's count.")):
        column = QVBoxLayout()
        column.setSpacing(theme.POPUP_GAP)
        box = in_state(build(), "focus")
        column.addWidget(box)
        popup = DropdownPopup(box, embedded=True)
        popup.set_hot_row(hot)
        column.addWidget(popup)
        column.addStretch()
        row.addLayout(column)
        words = text(note, "type.bodySm", "text.mid", wrap=True)
        words.setFixedWidth(250)
        row.addWidget(words, 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)
    return section


def batch_split(favorites_share: int, multiplier_share: int, favorites: int = 4765,
                multiplied: int = 295) -> QWidget:
    from app.engines.rotator.config import Config
    from app.engines.rotator.core import Tally, split_batch
    from app.ui.kit import BatchSplit

    config = Config(count=200, favorite_share=favorites_share, multiplier_share=multiplier_share)
    tally = Tally({(False, "not", True): favorites, (True, "not", False): multiplied,
                   (False, "not", False): 33000}, 0, 0)
    widget = BatchSplit()
    widget.setFixedSize(302, widget.sizeHint().height())

    def show(which: str = "favorite", value: int = favorites_share, unit: str = "percent") -> None:
        setattr(config, f"{which}_share", value)
        setattr(config, f"{which}_unit", unit)
        widget.set_split(split_batch(config, tally), config)

    widget.share_changed.connect(show)
    show()
    return widget


def selection_section() -> Section:
    from app.ui.kit import Checkbox, Pagination, SegmentedControl, Toggle

    section = Section(9, "Selection controls",
                      "The tick is instant; the Toggle's knob and track move together "
                      "over motion.base, and jump when motion is off.")
    table = StateTable(section, ("OFF", "HOVER", "ON", "INDETERMINATE / ON HOVER",
                                 "DISABLED", "FOCUS"))

    def check(state=Qt.Unchecked):
        widget = Checkbox("Verify after move", tristate=True)
        widget.setCheckState(state)
        return widget

    table.add("Checkbox", "",
              check(), in_state(check(), "hover"), check(Qt.Checked),
              check(Qt.PartiallyChecked), in_state(check(), "disabled"),
              in_state(check(), "focus"))

    def switch(on: bool = False):
        return Toggle("Restart Wallpaper Engine", checked=on)

    table.add("Toggle", "34×18 · knob 12px",
              switch(), in_state(switch(), "hover"), switch(True),
              in_state(switch(True), "hover"), in_state(switch(), "disabled"),
              in_state(switch(), "focus"))

    section.body.addSpacing(12)
    segments = StateTable(section, BUTTON_STATES)

    def segmented(labels=("Queue", "Shown")):
        return SegmentedControl(labels)

    segments.add("SegmentedControl", "2–3 segments · exclusive",
                 *(in_state(segmented(), state) for state in _BUTTON_ORDER))
    segments.add("SegmentedControl 3", "the most it takes",
                 *(in_state(segmented(("All", "Problems", "Shown")), state)
                   for state in _BUTTON_ORDER))
    section.body.addWidget(text(
        "Selected segment is surface.raised + text.hi; the rest sit on transparent with "
        "text.mid. Never more than three segments and never a lone one — for a binary "
        "setting use Toggle.", "type.bodySm", "text.mid", wrap=True))

    section.body.addSpacing(12)
    splits = StateTable(section, ("10 % AND 10 %", "TOO MUCH ASKED FOR", "TOO FEW"))
    splits.add("BatchSplit", "drag an edge, type, or change the unit",
               batch_split(10, 10), batch_split(70, 50),
               batch_split(10, 10, favorites=6, multiplied=0))

    section.body.addSpacing(12)
    pages = StateTable(section, ("DEFAULT", "HOVER", "IN THE MIDDLE", "AT LAST PAGE"))
    hovered = Pagination(pages=6, current=1)
    hovered.force_state = "hover"
    pages.add("Pagination", "gallery and table footers",
              Pagination(pages=6, current=1), hovered, Pagination(pages=6, current=3),
              Pagination(pages=6, current=6))
    section.body.addWidget(text(
        "Current page is an accent fill; the rest are ghost. At most four numbers — first, "
        "current, current+1, last — and an ellipsis for each gap. Both chevrons are "
        "IconButtons at 22px and go disabled at the ends. Below two pages the whole "
        "control is hidden, not disabled.", "type.bodySm", "text.mid", wrap=True))
    return section


def chips_section() -> Section:
    from app.ui.kit import Chip
    from app.ui.kit.chips import VARIANTS

    section = Section(10, "Chips and badges",
                      "Chip variants are semantic, not decorative — the colour is the "
                      "meaning. Fourteen in total and no more: a screen that needs a new "
                      "word reuses the nearest variant with its own text.")
    names = list(VARIANTS)
    library, jobs = names[:8], names[8:]

    def strip(variants) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        for name in variants:
            row.addWidget(Chip(name))
        row.addStretch()
        return row

    def named(variants, columns: int, notes: dict[str, str] | None = None) -> QGridLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(22)
        grid.setVerticalSpacing(12)
        for i, name in enumerate(variants):
            cell = QHBoxLayout()
            cell.setSpacing(9)
            cell.addWidget(Chip(name), 0, Qt.AlignVCenter)
            words = QVBoxLayout()
            words.setSpacing(1)
            words.addWidget(text(f"Chip.{name}", "type.monoSm", "text.lo"))
            if notes:
                words.addWidget(text(notes[name], "type.caption", "text.mid"))
            cell.addLayout(words, 1)
            grid.addLayout(cell, i // columns, i % columns)
        for column in range(columns):
            grid.setColumnStretch(column, 1)
        return grid

    section.body.addLayout(strip(library))
    section.body.addLayout(named(library, 4))
    section.body.addWidget(divider())

    states = QHBoxLayout()
    states.setSpacing(26)
    for state in ("default", "hover", "selected", "disabled"):
        chip = Chip("Duplicated")
        if state == "hover":
            chip.force_state = "hover"
        elif state == "selected":
            chip.set_selected(True)
        elif state == "disabled":
            chip.setEnabled(False)
        pair = QHBoxLayout()
        pair.setSpacing(9)
        pair.addWidget(chip)
        pair.addWidget(text(state, "type.monoSm", "text.lo"))
        states.addLayout(pair)
    own = QHBoxLayout()
    own.setSpacing(9)
    own.addWidget(Chip("Duplicated", "Already have"))
    own.addWidget(text('Chip("Duplicated", "Already have") — text apart from variant',
                       "type.monoSm", "text.lo"))
    states.addLayout(own)
    states.addStretch()
    section.body.addLayout(states)

    section.body.addSpacing(10)
    section.body.addWidget(overline("Job and file state — Creator and Cleaner"))
    section.body.addLayout(strip(jobs))
    section.body.addLayout(named(jobs, 3, {
        "Tagged": "Creator — file already carries tags",
        "NeedsTags": "Creator — blocks the build unless skipped",
        "AutoTagged": "Creator — tags guessed, not confirmed",
        "Copying": "Cleaner — job in flight",
        "Done": "Cleaner and Creator — finished item",
        "Failed": "Cleaner — job stopped, retry offered",
    }))
    return section


def panels_section() -> Section:
    from app.ui.kit import (Callout, CardTitle, GhostButton, GlassPanel, MetricStrip,
                            Overline, SecondaryButton)

    section = Section(11, "Panels",
                      "GlassPanel is the card: glass, a hairline edge, the sheen, elev.2. "
                      "A verdict changes only its edge. Overline, CardTitle, Callout and "
                      "MetricStrip are what goes inside.")
    tones = QHBoxLayout()
    tones.setSpacing(14)
    for tone, words in ((None, "default"), ("ok", "finished cleanly"),
                        ("warn", "finished with problems"), ("danger", "failed"),
                        ("accent", "the active tool")):
        panel = GlassPanel(tone=tone)
        inside = QVBoxLayout(panel)
        inside.setSpacing(6)
        inside.addWidget(Overline(f"tone={tone or 'none'}"))
        inside.addWidget(text(words, "type.bodySm", "text.mid"))
        panel.setFixedHeight(84)
        tones.addWidget(panel, 1)
    section.body.addLayout(tones)
    section.body.addSpacing(8)

    from app.ui.kit import IconDisc
    discs = QHBoxLayout()
    discs.setSpacing(14)
    for icon, tone in (("check", "ok"), ("warn", "warn"), ("stop", "warn"), ("warn", "danger"),
                       ("info", "neutral"), ("rotator", "accent")):
        discs.addWidget(IconDisc(icon, tone))
        discs.addWidget(text(f"IconDisc {icon} · {tone}", "type.monoSm", "text.lo"))
    discs.addStretch(1)
    section.body.addLayout(discs)
    section.body.addSpacing(8)

    row = QHBoxLayout()
    row.setSpacing(14)

    left = GlassPanel(tone="warn", padding="lg")
    column = QVBoxLayout(left)
    column.setSpacing(12)
    title = CardTitle("Run 38 finished with 2 problems")
    column.addWidget(title)
    column.addWidget(text("1 000 folders moved in, 998 returned. Two folders were in use "
                          "and stayed where they were.", "type.bodySm", "text.mid", wrap=True))
    column.addWidget(MetricStrip([(1000, "moved in"), (998, "returned"), (3, "duplicates"),
                                  (2, "failed", "danger")]))
    column.addWidget(Callout("Wallpaper Engine is still showing the old playlist. Rebuild it "
                             "from here or restart the app.", tone="danger"))
    column.addStretch()
    row.addWidget(left, 1)

    right = GlassPanel(padding="md")
    column = QVBoxLayout(right)
    column.setSpacing(11)
    head = CardTitle("The loop", "run 38 · started 13:41")
    head.add_action(GhostButton("Open Rotator →", size="sm"))
    column.addWidget(head)
    column.addWidget(Overline("Callouts"))
    column.addWidget(Callout("The Tracker is counting again — 201 on the playlist."))
    column.addWidget(Callout("Timestamps marked ~ were reconstructed after a restart.",
                             tone="info"))
    column.addWidget(Callout("Files are moved out of the source folder, not copied.",
                             tone="warn", title="Move empties the source folder"))
    stopped = Callout("Access denied writing to the destination. The folder is open in "
                      "Wallpaper Engine.", tone="danger", title="A job stopped after 1 item")
    stopped.add_action(SecondaryButton("Retry"))
    stopped.add_action(GhostButton("Skip", size="sm"))
    column.addWidget(stopped)
    column.addWidget(Callout("37 wallpapers created.", tone="ok"))
    linked = Callout(tone="info")
    linked.set_body("Run 65 ends this cycle with 90–95 wallpapers, not 200: the 90 left, and "
                    "favorites.", [("new", "New cycle instead…")])
    column.addWidget(linked)
    column.addWidget(Overline("MetricStrip, unruled"))
    column.addWidget(MetricStrip([(89, "new items seen"), (12, "subscribed", "info"),
                                  (4, "already had", "warn"), (2, "were yours", "ok")],
                                 ruled=False))
    row.addWidget(right, 1)
    section.body.addLayout(row)
    return section


# ---- data display: fabricated previews and a playlist --------------------------------------
#
# Nothing on these pages comes from this machine's library: the previews are
# gradients painted into a temp folder, and the playlist is made up. A grab
# can be published as it is.

_previews: list[str] = []
_preview_cache: Path | None = None


def synthetic_previews(count: int = 16) -> list[str]:
    """Wallpaper folders with a painted preview each, in a temp folder, read
    through a loader of their own that caches there too."""
    global _preview_cache
    if _previews:
        return _previews
    from PySide6.QtGui import QImage, QLinearGradient

    from app.ui.kit import thumbs

    root = Path(tempfile.mkdtemp(prefix="kit-preview-"))
    for i in range(count):
        folder = root / f"wallpaper_{i:02d}"
        folder.mkdir()
        # a third of them square, as many workshop previews are
        size = QSize(640, 640) if i % 3 == 0 else QSize(640, 360)
        image = QImage(size, QImage.Format_RGB32)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        grad = QLinearGradient(0, 0, size.width(), size.height())
        hue = (i * 0.137) % 1.0
        grad.setColorAt(0, QColor.fromHsvF(hue, 0.55, 0.62))
        grad.setColorAt(1, QColor.fromHsvF((hue + 0.18) % 1.0, 0.7, 0.22))
        painter.fillRect(image.rect(), QBrush(grad))
        painter.setPen(Qt.NoPen)
        for k in range(4):
            glow = QColor.fromHsvF((hue + 0.5) % 1.0, 0.4, 0.95)
            glow.setAlphaF(0.18 + 0.1 * k)
            painter.setBrush(glow)
            r = size.height() * (0.12 + 0.07 * k)
            painter.drawEllipse(QPointF(size.width() * (0.2 + 0.2 * k), size.height() * 0.62), r, r)
        painter.end()
        image.save(str(folder / ("preview.jpg" if i % 2 else "preview.png")))
        _previews.append(str(folder))
    _preview_cache = root / "cache"
    thumbs._shared = thumbs.ThumbLoader(QApplication.instance(), local_root=_preview_cache)
    return _previews


TITLE_WORDS = ("Harbour", "Lights", "Paper", "Cranes", "Tide", "Pine", "Mist", "Copper",
               "Field", "Glass", "River", "Moth", "Orbit", "Signal", "Quiet", "Ember", "Salt",
               "Cedar", "Velvet", "Dune", "Hollow", "Prism", "Linen", "Marble", "Fog")
AUTHORS = ("Marlow", "tidewright", "orbit_lab", "North Room", "Pale Harbour", "Lumen Six",
           "Ferro Works", "Quill", "ashgrove", "Studio Twelve")
KINDS = ("scene", "video", "web")
PLAYLIST_ROWS = 33_000
PLAYLIST_SHOWN = 4


def playlist_model():
    """A Tracker-like playlist of 33 000 made-up wallpapers: four already shown
    this cycle, the rest queued."""
    from datetime import datetime

    from app.ui.kit import Cell, Column, Group, TableModel
    from app.ui.kit import format as fmt

    previews = synthetic_previews()
    today = datetime.now()
    seen = [today.replace(hour=h, minute=m, second=0, microsecond=0)
            for h, m in ((13, 41), (12, 2), (11, 24), (10, 33))]

    class Playlist(TableModel):
        def cell(self, item, column):
            i, title, author, kind, shown = item
            if column == 0:
                return fmt.DASH if i < PLAYLIST_SHOWN else f"{i - PLAYLIST_SHOWN + 2:03d}"
            if column == 1:
                # a glyph before a cell's words: the Rotator's lock on [protected]
                return Cell(title, "text.lo", icon="lock") if i == PLAYLIST_SHOWN + 2 else title
            if column == 2:
                return author
            if column == 3:
                return kind
            if column == 4:
                return fmt.duration(shown, exact=False) if shown else fmt.DASH
            if i == 0:
                return Cell("on screen", "accent.hover", strong=True)
            return fmt.clock(seen[i]) if i < PLAYLIST_SHOWN else "queued"

        def sort_key(self, item, column):
            if column in (0, 4):
                return item[0] if column == 0 else item[4]
            return super().sort_key(item, column)

        def thumb_source(self, item):
            return previews[item[0] % len(previews)]

        def row_dimmed(self, item):
            return 0 < item[0] < PLAYLIST_SHOWN

        def row_tone(self, item):
            # a row marked in a hue: the Rotator's history marks the run just finished
            return "ok" if item[0] == PLAYLIST_SHOWN + 1 else None

    n = len(TITLE_WORDS)
    rows = [(i, f"{TITLE_WORDS[(i * 7) % n]} {TITLE_WORDS[(i * 3 + 5) % n]}",
             AUTHORS[i % len(AUTHORS)], KINDS[i % 3],
             ((i * 11) % 50 + 3) * 60 if i < PLAYLIST_SHOWN else None)
            for i in range(PLAYLIST_ROWS)]
    columns = [Column("#", 32, "right", mono=True, tone="text.lo"),
               Column("Wallpaper", None, thumb="row"),
               Column("Author", 88, font="type.label", tone="text.mid"),
               Column("Type", 48, font="type.monoXs", tone="text.lo"),
               Column("Shown", 52, "right", mono=True, tone="text.mid"),
               Column("State", 64, "right", mono=True, tone="text.lo", sortable=False)]
    groups = [Group("shown", "Already shown this cycle"), Group("queue", "Queue")]
    return Playlist(columns, rows, groups=groups,
                    group_of=lambda r: "shown" if r[0] < PLAYLIST_SHOWN else "queue")


# ---- 12 fields -----------------------------------------------------------------------------

# Folders every Windows 11 machine has, so a grab shows a found folder
# without showing anyone's own.
FOUND = r"C:\Windows\Web\Wallpaper"
FOUND_FILE = r"C:\Windows\win.ini"
FOUND_DEEP = r"C:\Windows\Web\Wallpaper\Windows"
MISSING = r"Z:\old_reserve"


def fields_section() -> Section:
    from app.ui.kit import PathField, TagSelect
    from app.ui.kit.tags import TagPopup

    section = Section(12, "Fields: folders and tags",
                      "A PathField is full while empty and compact once set: the path elided "
                      "from the left, a ✓ once a worker has found the folder, and red with "
                      "“folder not found” when it has not. It takes a folder dropped on it. "
                      "A TagSelect shows the chosen tags as pills and opens a grid of the 25.")
    table = StateTable(section, ("EMPTY", "SET (COMPACT)", "INVALID", "DISABLED", "FOCUS"))

    def field(path: str = "", *, editable: bool = True, width: int = 232):
        widget = PathField(path, placeholder=r"W:\wallpaper_reserve", editable=editable)
        widget.setFixedWidth(width)
        return widget

    table.add("PathField", "full when empty, compact when set",
              field(), field(FOUND), field(MISSING), in_state(field(), "disabled"),
              in_state(field(FOUND), "focus"))
    table.add("PathField read-only", "a page shows what Settings holds",
              field(FOUND, editable=False), field(FOUND_DEEP, editable=False, width=170),
              field(MISSING, editable=False), in_state(field(FOUND, editable=False), "disabled"))

    def file_field(path: str = ""):
        widget = PathField(path, placeholder="Choose config.json", kind="file",
                           file_filter="config.json (config.json)")
        widget.setFixedWidth(232)
        return widget

    table.add("PathField kind=file", "Wallpaper Engine's config.json",
              file_field(), file_field(FOUND_FILE), file_field(MISSING + r"\config.json"),
              in_state(file_field(FOUND_FILE), "disabled"))

    def tags(value=("Game", "Nature", "Girls"), *, per_file=False, batch=()):
        widget = TagSelect(per_file=per_file)
        if per_file:
            widget.set_batch_tags(batch)
        widget.set_value(None if value is None else list(value))
        widget.setFixedWidth(232)
        return widget

    section.body.addSpacing(10)
    selects = StateTable(section, ("CLOSED", "HOVER", "FOCUS", "DISABLED", "NONE CHOSEN"))
    selects.add("TagSelect", "pills · 3 / 25 · chevron",
                tags(), in_state(tags(), "hover"), in_state(tags(), "focus"),
                in_state(tags(), "disabled"), tags(()))
    batch = ("Game", "Nature")
    selects.add("TagSelect per file", "follows batch · own · none",
                tags(None, per_file=True, batch=batch),
                tags(("Anime", "Girls", "Music", "Retro", "Relaxing"), per_file=True, batch=batch),
                tags((), per_file=True, batch=batch))
    selects.add("TagSelect free text", "known count + custom tags",
                tags(("Game", "Cosmic", "Soft light")),
                tags(("Cosmic",), per_file=True, batch=batch))

    section.body.addSpacing(12)
    row = QHBoxLayout()
    row.setSpacing(40)
    for select, note in ((tags(), "Open: the hint, the 25 in four columns (the pointer on "
                                  "Landscape), Other tag… for free text, “3 selected” and Clear. "
                                  "surface.popup at elev.3."),
                         (tags(("Anime", "Cosmic"), per_file=True, batch=batch),
                          "Per file, three states first: follow the batch, own tags, or none. "
                          "Ticking a box or editing Other tag… while following starts an own "
                          "list from the batch's. Free text is comma separated.")):
        column = QVBoxLayout()
        column.setSpacing(6)
        in_state(select, "focus")
        column.addWidget(select)
        popup = TagPopup(select, embedded=True)
        if not select.per_file():
            popup.grid.set_hot(select.options().index("Landscape"))
        column.addWidget(popup)
        column.addStretch()
        row.addLayout(column)
        words = text(note, "type.bodySm", "text.mid", wrap=True)
        words.setFixedWidth(150)
        row.addWidget(words, 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)
    return section


# ---- 13 progress -----------------------------------------------------------------------------

def progress_section() -> Section:
    from app.ui.kit import ProgressBar, ProgressRing

    section = Section(13, "Progress",
                      "Both painted. A bar's fill eases to each new width over motion.slow; "
                      "the indeterminate sweep and the spinning ring run from the shared "
                      "clocks. Numbers under a bar say how many and what share, in the bar's "
                      "colour.")
    section.body.addWidget(overline("ProgressBar — determinate · indeterminate · error · success"))
    row = QHBoxLayout()
    row.setSpacing(22)
    for state, done in (("determinate", 412), ("indeterminate", 0), ("error", 620),
                        ("success", 1000)):
        bar = ProgressBar(caption=True)
        bar.set_value(done, 1000)
        bar.set_state(state)
        bar.setFixedWidth(208)
        row.addWidget(bar)
    row.addStretch()
    section.body.addLayout(row)

    section.body.addWidget(overline("Heights 3 · 4 · 5 · 6 · 8, and the other tones"))
    row = QHBoxLayout()
    row.setSpacing(22)
    for height in theme.PROGRESS_HEIGHTS:
        bar = ProgressBar(height=height)
        bar.set_value(412, 1000)
        bar.setFixedWidth(120)
        row.addLayout(_captioned(bar, f"{height}px", "accent"))
    for tone, note in (("muted", "follows its own order"), ("warn", "paused")):
        bar = ProgressBar(height=6, tone=tone)
        bar.set_value(4, 201)
        bar.setFixedWidth(120)
        row.addLayout(_captioned(bar, tone, note))
    row.addStretch()
    section.body.addLayout(row)

    section.body.addWidget(overline("ProgressRing — 58 · 52 · 34 · indeterminate · done"))
    row = QHBoxLayout()
    row.setSpacing(26)
    for size, done, total in ((58, 412, 1000), (52, 412, 1000), (34, 412, 1000), (58, 4, 201)):
        ring = ProgressRing(size)
        ring.set_value(done, total)
        row.addLayout(_captioned(ring, f"{size}px", f"{done} / {total}"))
    spinning = ProgressRing(34)
    spinning.set_indeterminate()
    row.addLayout(_captioned(spinning, "34px", "indeterminate"))
    done = ProgressRing(58)
    done.set_done()
    row.addLayout(_captioned(done, "58px", "done"))
    row.addWidget(text("stroke 4px · cap round · track surface.well", "type.monoSm", "text.lo"))
    row.addStretch()
    section.body.addLayout(row)
    return section


# ---- 14 cards ---------------------------------------------------------------------------------

def cards_section() -> Section:
    from datetime import datetime, timedelta

    from PySide6.QtWidgets import QMenu

    from app.ui.kit import MonitorCard, MonitorView, StatCard, ToolTile

    previews = synthetic_previews()
    section = Section(14, "Cards",
                      "A StatCard is one number: hover (a card that opens a page), loading, "
                      "and empty with the reason. A MonitorCard is filled from a MonitorView: "
                      "compact on the Overview, detailed in the Tracker, in the monitor's state. "
                      "A ToolTile is a tool of the loop on the Overview; the one whose job runs "
                      "is accented.")
    section.body.addWidget(overline("StatCard — default · hover · loading · empty · a tone"))
    row = QHBoxLayout()
    row.setSpacing(14)
    hovered = StatCard("Reserve", 33421, "8 204 not shown", clickable=True)
    hovered.force_state = "hover"
    loading = StatCard("Reserve", 33421, "8 204 not shown")
    loading.set_loading()
    linked = StatCard("Reserve", clickable=True)
    linked.set_empty("set the reserve folder in Settings", link=True)
    for card in (StatCard("Reserve", 33421, "8 204 not shown", clickable=True), hovered,
                 loading, StatCard("Duplicates set aside"),
                 StatCard("New since last review", 89, "from 12 authors · not reviewed",
                          tone="warn")):
        card.setFixedWidth(232)
        row.addWidget(card)
    row.addStretch()
    section.body.addLayout(row)
    row = QHBoxLayout()
    row.setSpacing(14)
    for card in (linked, StatCard("Playlist", "4 / 201", "Monitor1 leading · last known",
                                  tone="lo")):
        card.setFixedWidth(232)
        row.addWidget(card)
    row.addStretch()
    section.body.addWidget(overline("StatCard — empty with a link to where it is set · the last known"))
    section.body.addLayout(row)

    section.body.addWidget(overline("ToolTile — at rest · hover · active (its job runs) · no bar"))
    row = QHBoxLayout()
    row.setSpacing(9)
    rest = ToolTile("Tracker", "tracker")
    rest.set_status("Counting the playlist down")
    rest.set_progress(4 / 201)
    rest.set_meta("4 of 201 shown · ≈21 Sep")
    hover = ToolTile("Tracker", "tracker")
    hover.set_status("Counting the playlist down")
    hover.set_progress(4 / 201)
    hover.set_meta("4 of 201 shown · ≈21 Sep")
    hover.force_state = "hover"
    active = ToolTile("Rotator", "rotator")
    active.set_status("Step 2 of 4 — moving folders in", "accent")
    active.set_progress(0.41, "accent")
    active.set_meta("412 / 1 000 · ≈6 min left")
    active.set_active(True)
    waiting = ToolTile("Review", "review")
    waiting.set_status("12 authors waiting", "warn")
    waiting.set_meta("89 items since 13 Sep")
    for tile in (rest, hover, active, waiting):
        tile.setFixedWidth(232)
        row.addWidget(tile)
    row.addStretch()
    section.body.addLayout(row)

    now = datetime.now()
    started = (now - timedelta(days=6)).replace(hour=12, minute=44, second=0, microsecond=0)
    common = dict(resolution="2560×1440", title="Harbour Lights Loop", author="Marlow",
                  position=4, total=201, shown_for=14 * 60, remaining=26 * 60,
                  cycle_started=started, preview=previews[3])
    views = [MonitorView("Monitor1", "leading", author_chip="Known", **common),
             MonitorView("Monitor1", "summary", **common),
             MonitorView("Monitor1", "paused", author_chip="Known", **common),
             MonitorView("Monitor1", "disconnected", reconstructed=True,
                         last_seen=now.replace(hour=11, minute=2, second=0, microsecond=0),
                         **common)]
    section.body.addWidget(overline("MonitorCard compact — leading · summary · paused · disconnected"))
    row = QHBoxLayout()
    row.setSpacing(14)
    for view in views:
        card = MonitorCard(view)
        card.setFixedWidth(300)
        row.addWidget(card)
    row.addStretch()
    section.body.addLayout(row)

    section.body.addWidget(overline("MonitorCard detail — leading · paused · disconnected (~ rebuilt)"))
    row = QHBoxLayout()
    row.setSpacing(14)
    for view in (views[0], views[2], views[3]):
        card = MonitorCard(view, detail=True)
        card.set_menu(QMenu(card))
        card.setFixedWidth(330)
        row.addWidget(card, 0, Qt.AlignTop)
    second = MonitorCard(MonitorView("Monitor2", "summary", resolution="1920×1080",
                                     title="Night Platform", author="orbit_lab", position=2,
                                     total=201, shown_for=180, preview=previews[8],
                                     note="follows its own order · not counted for rotation"))
    second.setFixedWidth(330)
    row.addWidget(second, 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)

    # The Tracker's card keeps its LEADING badge while REMAINING says what the
    # timer is doing; a playlist shown to its end turns the card green.
    section.body.addWidget(overline(
        "MonitorCard detail — ≈ estimated · timer paused · Wallpaper Engine stopped · finished"))
    row = QHBoxLayout()
    row.setSpacing(14)
    leading = dict(common, author_chip="Known")
    for view in (MonitorView("Monitor1", "leading", remaining_approx=True, **leading),
                 MonitorView("Monitor1", "leading", timer="paused", **leading),
                 MonitorView("Monitor1", "leading", timer="stopped",
                             note="last known · Wallpaper Engine is not running",
                             **dict(leading, shown_for=None)),
                 MonitorView("Monitor1", "leading", **dict(leading, position=201))):
        card = MonitorCard(view, detail=True)
        card.set_menu(QMenu(card))
        card.setFixedWidth(330)
        row.addWidget(card, 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)
    return section


# ---- 15 tables ----------------------------------------------------------------------------------

def tables_section() -> Section:
    from PySide6.QtGui import QStandardItem, QStandardItemModel

    from app.ui.kit import (
        CheckCell, ChipCell, Column, Dropdown, GhostButton, GlassPanel, IconButton, ListRow, RowList,
        SegmentedControl, Table, TableBar, TableFooter, TableModel, TableSummary, TextInput,
        TagsCell, ThumbLoader,
    )
    from app.ui.kit import format as fmt
    from app.ui.kit.tables import LIST_ROW_ROLE, LIST_STATE_ROLE, list_row_height

    section = Section(15, "Tables and rows",
                      f"One delegate paints whole rows: zebra .025, hover surface.raised, "
                      f"selected accent.soft with the 2px accent edge; group headers; the "
                      f"sorted column's title in text.body with the accent chevron. Below, "
                      f"{fmt.count(PLAYLIST_ROWS)} made-up rows, virtualised: scroll it.")
    card = GlassPanel(padding="none")
    column = QVBoxLayout(card)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(0)
    bar = TableBar()
    search = TextInput(placeholder="Filter by title…", search=True)
    search.setFixedWidth(200)
    authors = Dropdown()
    authors.add_item("All authors")
    for name in AUTHORS[:4]:
        authors.add_item(name)
    authors.setFixedWidth(150)
    bar.add(search)
    bar.add(authors)
    bar.add(SegmentedControl(("Shown", "Queue")))
    bar.add_stretch()
    bar.add(IconButton("refresh", "Read the playlist again"))
    column.addWidget(bar)
    model = playlist_model()
    table = Table(loader=ThumbLoader(card, local_root=_preview_cache))
    table.setModel(model)
    table.sort_by(1)
    table.selectRow(model.row_of_item(0))
    column.addWidget(table, 1)
    footer = TableFooter(f"virtualised · {fmt.count(model.item_rows())} rows")
    footer.set_note("Wallpaper Engine decides the order — this is a read of its playlist")
    column.addWidget(footer)
    card.setFixedHeight(720)
    section.body.addWidget(card)
    first_queued = model.group_rows()[1] + 2
    section.hover_rows = [(table, first_queued)]    # drawn under the pointer in a grab

    section.body.addWidget(overline("Without thumbs: a summary strip, chips, a footer with actions"))
    files = GlassPanel(padding="none")
    column = QVBoxLayout(files)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(0)
    column.addWidget(TableSummary(["41 files", "3 need tags", "1.4 GB", r"D:\videos\clips"]))
    clips = [("harbour_dusk.mp4", "Nature", "3840×2160", 24, 182),
             ("pine_mist.mp4", "Nature, Cosmic", "2560×1440", 40, 142),
             ("tram_night_02.webm", None, "3840×2160", 18, 96),
             ("polar_sky.mp4", "Nature", "3840×2160", 72, 318),
             ("campfire_loop.mp4", "Game", "2560×1440", 30, 74),
             ("wet_street.mkv", None, "1920×1080", 52, 88)]

    class Clips(TableModel):
        def cell(self, item, c):
            name, tag, resolution, seconds, megabytes = item
            if c == 0:
                return CheckCell(name != "wet_street.mkv")
            if c == 2:
                return (TagsCell(tag.split(", "), "text.lo" if name == "harbour_dusk.mp4"
                                 else "text.body") if tag else ChipCell("NeedsTags"))
            if c == 4:
                return f"{seconds // 60}:{seconds % 60:02d}"
            if c == 5:
                return fmt.size(megabytes * 1024 ** 2)
            return item[c - 1]

    clip_table = Table()
    clip_table.setModel(Clips([Column("", theme.CHECK_BOX, "center", sortable=False),
                               Column("File", None, icon="video"), Column("Tag", 120),
                               Column("Resolution", 84, "right", mono=True),
                               Column("Length", 48, "right", mono=True),
                               Column("Size", 60, "right", mono=True, tone="text.mid")],
                              clips))
    clip_table.sort_by(4, Qt.DescendingOrder)
    clip_table.setFixedHeight(clip_table.horizontalHeader().sizeHint().height()
                              + len(clips) * clip_table.row_height())
    column.addWidget(clip_table)
    clip_footer = TableFooter("41 selected")
    clip_footer.add_action(GhostButton("Open source folder", icon="ext", size="sm"))
    column.addWidget(clip_footer)
    files.setFixedWidth(760)
    section.body.addWidget(files)

    from app.ui.kit import ProgressCell
    section.body.addWidget(overline("Per-file progress — waiting · working without a percentage · verified"))
    progress_table = Table()
    progress_table.setModel(TableModel([Column("File"), Column("Progress", theme.CREATOR_RESULT_COLUMNS[2])],
                                      [("Waiting", ProgressCell()),
                                       ("Making preview", ProgressCell(busy=True)),
                                       ("Verified", ProgressCell(1.0, "ok"))]))
    progress_table.set_spinning([1])
    progress_table.setFixedHeight(progress_table.horizontalHeader().sizeHint().height()
                                  + theme.CREATOR_READ_SKELETONS * progress_table.row_height())
    section.body.addWidget(progress_table)

    from app.ui.kit import SpinCell
    from PySide6.QtWidgets import QAbstractItemView
    section.body.addWidget(overline("Quantities — editable (F2) · disabled · minimum · maximum"))

    class Counts(TableModel):
        def flags(self, index):
            flags = super().flags(index)
            if index.isValid() and index.column() == 1 and self.item_at(index.row())[1].enabled:
                flags |= Qt.ItemIsEditable
            return flags

        def data(self, index, role=Qt.DisplayRole):
            if role == Qt.EditRole and index.column() == 1:
                return self.item_at(index.row())[1].value
            return super().data(index, role)

        def setData(self, index, value, role=Qt.EditRole):
            if role != Qt.EditRole or not self.flags(index) & Qt.ItemIsEditable:
                return False
            self.item_at(index.row())[1] = SpinCell(int(value))
            self.dataChanged.emit(index, index)
            return True

    counts = Table()
    counts.setModel(Counts([Column("State"), Column("Quantity", 96),
                            Column("Progress", None)],
                          [["Queued", SpinCell(3), ProgressCell()],
                           ["Copying", SpinCell(3, enabled=False), ProgressCell(.62, caption="62% · 148 MB/s")],
                           ["Minimum", SpinCell(1), ProgressCell(1, "ok", caption="took 2 min 08 s")],
                           ["Maximum", SpinCell(99_999), ProgressCell(.33, "danger", caption="1 of 3 · failed")]]))
    counts.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
    counts.setFixedHeight(counts.horizontalHeader().sizeHint().height() + 4 * counts.row_height())
    section.body.addWidget(counts)

    # Cells for work done from a row (the gallery's list): a title over a quieter line
    # (`Cell.sub`), a button that turns Accent on the row under the pointer (`ButtonCell`,
    # its click is `Table.button_clicked`), work under way with a turning ring (`BusyCell`
    # + `Table.set_spinning`), a disc (`DiscCell`) and a dash.
    section.body.addWidget(overline("Cells that act: Cell.sub · ButtonCell (Accent on the hovered "
                                    "row) · BusyCell · DiscCell"))
    from app.ui.kit import BusyCell, ButtonCell, Cell, DiscCell
    work = [("Copper Tide", "added 18 Sep", "New", ButtonCell("Subscribe")),
            ("Glass Orchard", "added 18 Sep", "New", ButtonCell("Subscribe")),
            ("Ember Window", "added 17 Sep", "New", BusyCell("Subscribing…")),
            ("Paper Meadow", "matches a folder in the reserve", "Duplicated",
             Cell(fmt.DASH, tone="text.lo")),
            ("Static Hollow", "added 16 Sep", "Subscribed", DiscCell("check", "info", "Subscribed"))]

    class Work(TableModel):
        def cell(self, item, c):
            title, sub, chip, action = item
            if c == 0:
                return Cell(title, sub=sub)
            if c == 1:
                return ChipCell(chip, "Already have" if chip == "Duplicated" else None)
            return action

        def row_dimmed(self, item):
            return item[2] == "Duplicated"

    work_panel = GlassPanel(padding="none")
    inside = QVBoxLayout(work_panel)
    inside.setContentsMargins(0, 0, 0, 0)
    work_table = Table()
    work_table.setModel(Work([Column("Wallpaper", None, font="type.body", tone="text.hi"),
                              Column("Mark", 104), Column("", 96, "right", sortable=False)],
                             work))
    work_table.set_row_height(52)
    work_table.set_spinning([2])
    work_table.setFixedHeight(work_table.horizontalHeader().sizeHint().height() + 5 * 52)
    inside.addWidget(work_table)
    work_panel.setFixedWidth(560)
    section.body.addWidget(work_panel)
    section.hover_rows.append((work_table, 0))

    # A row's actions as glyph buttons in one cell (`ButtonsCell`, the Tracker's playlist):
    # quiet in text.lo at rest, the IconButton's look on the hovered row; a slot left empty
    # keeps the others in line; a mark (`CellButton(mark=True)`) is a glyph that says
    # something and takes no click; a button can be off. A click is
    # `Table.action_clicked(row, column, key)`; each says what it does in its tool tip.
    section.body.addWidget(overline("Row actions: ButtonsCell — hovered row · empty slot · "
                                    "mark · off · warn mark"))
    from app.ui.kit import ButtonsCell, CellButton, buttons_width
    send = CellButton("copier", "copier", "Send to Copier")
    mark = CellButton("protect", "lock", "Mark [protected]…")
    acts = [("Harbour Lights", "", (send, mark)),
            ("Paper Moth", "", (send, None)),
            ("Cedar Linen", "", (send, CellButton("protected", "lock", "[protected]", mark=True,
                                                  tone="accent.hover"))),
            ("Glass River", "", (send, CellButton("protect", "lock", "Renaming…",
                                                  enabled=False))),
            ("Tide Pine", "playlist entry broken until the next rotation · renamed [protected]",
             (send, CellButton("protected", "lock", "Marked [protected] here", mark=True,
                               tone="warn")))]

    class Acts(TableModel):
        def cell(self, item, c):
            title, sub, buttons = item
            if c == 0:
                return Cell(title, sub=sub, sub_tone="warn")
            if c == 1:
                return "queued"
            return ButtonsCell(buttons)

    acts_panel = GlassPanel(padding="none")
    inside = QVBoxLayout(acts_panel)
    inside.setContentsMargins(0, 0, 0, 0)
    acts_table = Table()
    acts_table.setModel(Acts([Column("Wallpaper", None), Column("State", 64, "right", mono=True,
                                                                 tone="text.lo", sortable=False),
                              Column("", buttons_width(2), "right", sortable=False)], acts))
    acts_table.set_row_height(44)
    acts_table.setFixedHeight(acts_table.horizontalHeader().sizeHint().height() + 5 * 44)
    inside.addWidget(acts_table)
    acts_panel.setFixedWidth(560)
    section.body.addWidget(acts_panel)
    section.hover_rows.append((acts_table, 0))

    # How far each wallpaper is through the cycle (`StateCell`), its reset at the cell's end,
    # and the filters by state in the line over the table (`TableSummary.set_items`).
    section.body.addWidget(overline("StateCell and the filters over it — a filter on, one with the "
                                    "keyboard · hovered row · button off · not counted yet"))
    from app.ui.kit import StateCell
    from app.ui.kit.buttons import StateToggle
    reset = CellButton("reset", "refresh", "Reset this wallpaper")
    waits = CellButton("reset", "refresh", "Waits for run 65", enabled=False)
    cycle = [("Cedar Mist", StateCell("not", 0, "Not shown", "5 left")),
             ("Lantern Alley Loop", StateCell("partly", 0.35, "Partly", "13 left", reset)),
             ("Terminal Rain", StateCell("partly", 0.8, "Partly", "2 left", reset)),
             ("Deep Blue Drift", StateCell("used", 1, "Used up", "0 left", reset)),
             ("Quiet Harbor", StateCell("used", 1, "Used up", "0 left", waits)),
             ("Moss Signal", StateCell("unknown", 0, "Counting", fmt.DASH))]
    cycle_panel = GlassPanel(padding="none")
    inside = QVBoxLayout(cycle_panel)
    inside.setContentsMargins(0, 0, 0, 0)
    inside.setSpacing(0)
    counted = TableSummary()
    counted.set_items([f"{fmt.count(34200)} folders", "14.7 TB"],
                      [("not", "not", f"{fmt.count(21760)} not shown", "Show only these"),
                       ("partly", "partly", "150 partly", "Show only these"),
                       ("used", "used", f"{fmt.count(12290)} used up", "Show only these")])
    counted.pick("not")
    in_state(counted.findChildren(StateToggle)[1], "focus")
    inside.addWidget(counted)
    cycle_table = Table()
    cycle_table.setModel(TableModel([Column("Folder", None, font="type.folder", tone="text.hi"),
                                     Column("Remaining", 130)], cycle))
    cycle_table.set_row_height(48)
    cycle_table.setFixedHeight(cycle_table.horizontalHeader().sizeHint().height() + 6 * 48)
    inside.addWidget(cycle_table)
    uncounted = TableSummary()
    uncounted.set_items([f"{fmt.count(34200)} folders", "14.7 TB"],
                        [(state, "unknown", words, "Counting the cycle") for state, words in
                         (("not", "not shown"), ("partly", "partly"), ("used", "used up"))])
    uncounted.set_states_enabled(False)
    inside.addWidget(uncounted)
    cycle_panel.setFixedWidth(620)
    section.body.addWidget(cycle_panel)
    section.hover_rows.append((cycle_table, 1))

    section.body.addWidget(overline("ListRow — default · hover · selected · focus · disabled"))
    rows = QHBoxLayout()
    rows.setSpacing(14)
    holder = GlassPanel(padding="none")
    inside = QVBoxLayout(holder)
    inside.setContentsMargins(8, 8, 8, 8)
    view = RowList()
    items = QStandardItemModel(view)
    for state in ("default", "hover", "selected", "focus", "disabled"):
        item = QStandardItem()
        item.setData(ListRow("Paper Cranes at Dusk", "scene · 214 MB · added 18 Sep", thumb=True,
                             chips=(("New", None),), trailing="#1234567890"), LIST_ROW_ROLE)
        item.setData(state, LIST_STATE_ROLE)
        items.appendRow(item)
    view.setModel(items)
    view.setSpacing(1)
    view.setFixedSize(604, 5 * (list_row_height(ListRow("", "x", thumb=True)) + 2))
    inside.addWidget(view)
    rows.addWidget(holder)
    activity = GlassPanel(padding="none")
    inside = QVBoxLayout(activity)
    inside.setContentsMargins(6, 6, 6, 6)
    feed = RowList()
    events = QStandardItemModel(feed)
    for when, icon, title, meta, chips in (
            ("13:47", "rotator", "Moving folders into myprojects", "412 of 1 000 · run 38",
             (("Queued", None),)),
            ("13:46", "", "998 folders returned to the reserve",
             "2 could not be moved — still in use", (("Duplicated", None),)),
            ("12:44", "clock", "Playlist advanced to #4", "Harbour Lights Loop on Monitor1", ()),
            ("Fri 09:10", "review", "Review opened for 13–19 Sep", "12 authors · 89 new items",
             (("New", None),))):
        item = QStandardItem()
        item.setData(ListRow(title, meta, when=when, icon=icon,
                             icon_tone="accent" if icon == "rotator" else "text.mid",
                             chips=chips), LIST_ROW_ROLE)
        events.appendRow(item)
    feed.setModel(events)
    feed.setFixedSize(560, 4 * list_row_height(ListRow("", "x")))
    inside.addWidget(feed)
    rows.addWidget(activity, 0, Qt.AlignTop)
    rows.addStretch()
    section.body.addLayout(rows)

    # Review's author list: the chip on the title's line (`chips_inline`), the name the
    # database still has (`title_note`), a tick and the row set back once gone through.
    rows = QHBoxLayout()
    rows.setSpacing(14)
    authors = GlassPanel(padding="none")
    inside = QVBoxLayout(authors)
    inside.setContentsMargins(4, 4, 4, 4)
    names = RowList()
    people = QStandardItemModel(names)
    for title, meta, chip, note, done, tone in (
            ("Harbor Lights", "6 new · 2 subscribed", "Known", "", True, "text.lo"),
            ("Paper Kites", "14 new", "Known", "was Kites on Paper", False, "text.lo"),
            ("Copper Moth", "31 new · first time seen", "NewAuthor", "", False, "text.lo"),
            ("Second Story", "8 new · list incomplete", "Known", "", False, "warn")):
        item = QStandardItem()
        item.setData(ListRow(title, meta, thumb=True, thumb_size=theme.REVIEW_AVATAR,
                             chips=((chip, None),), chips_inline=True, title_note=note,
                             tick=done, dimmed=done, meta_tone=tone), LIST_ROW_ROLE)
        people.appendRow(item)
    names.setModel(people)
    names.setFixedSize(theme.REVIEW_SIDE - 8, 4 * list_row_height(ListRow("", "x", thumb=True)))
    inside.addWidget(names)
    rows.addWidget(authors, 0, Qt.AlignTop)
    rows.addStretch()
    section.body.addLayout(rows)
    return section


# ---- 16 empty states and steps ------------------------------------------------------------------

def empty_section() -> Section:
    from app.ui.kit import (
        AccentButton, ActivityLine, ConsoleExcerpt, EmptyState, GhostButton, GlassPanel,
        MetricStrip, SecondaryButton, SkeletonRows, StepList,
    )

    previews = synthetic_previews()
    section = Section(16, "Empty states, steps and activity",
                      "No page is ever a blank box. An EmptyState says why and what to do; its "
                      "tile takes the page's verdict. The drop zone is dashed. A StepList "
                      "walks a run; an ActivityLine names the one thing in hand.")

    def panel(widget: QWidget, tone=None, height: int = 470) -> GlassPanel:
        card = GlassPanel(tone=tone, padding="none")
        inside = QVBoxLayout(card)
        inside.setContentsMargins(40, 30, 40, 30)
        inside.addWidget(widget)
        card.setFixedHeight(height)
        return card

    grid = QGridLayout()
    grid.setSpacing(14)
    neutral = EmptyState("Nothing scanned since the last review",
                         "A scan checks all 118 authors you follow and lists what they have "
                         "published since the last review. It changes nothing on disk.",
                         icon="review", meta="last scan Friday 09:10 · 12 authors had new items")
    neutral.add_action(AccentButton("Scan for new items", size="lg"))
    grid.addWidget(panel(neutral), 0, 0)
    stopped = EmptyState("The scan stopped at author 34 of 118",
                         "Steam did not answer for 30 seconds. Nothing was changed — the 6 "
                         "authors already found are kept and the scan can carry on.",
                         icon="warn", tone="danger")
    stopped.add_content(ConsoleExcerpt([
        ("13:46:02", "error", "steamcommunity.com — timed out after 3 tries"),
        ("13:46:02", "info", "stopped at Copper Moth (34 / 118)")]))
    stopped.add_action(AccentButton("Carry on from author 34"))
    stopped.add_action(SecondaryButton("Start over"))
    stopped.add_action(GhostButton("Open log folder"))
    grid.addWidget(panel(stopped, "danger"), 0, 1)
    finished = EmptyState("Review finished",
                          "All 12 authors went through. 23 wallpapers were subscribed and are "
                          "downloading in Steam.", icon="check", tone="ok",
                          meta="last scan Friday 09:10 · 12 authors had new items")
    finished.add_content(MetricStrip([(89, "new items found"), (23, "subscribed", "info"),
                                      (2, "were yours", "ok")]))
    finished.add_action(SecondaryButton("Open review as a list"))
    grid.addWidget(panel(finished, "ok"), 1, 0)
    drop = EmptyState("Drop folders here, or paste a path",
                      "Drag wallpaper folders from Explorer, paste a folder path you copied, "
                      "or send a selection here from Review. Jobs queue up and run one after "
                      "another.", icon="copier", drop_zone=True)
    drop.add_action(AccentButton("Choose folders", size="lg"))
    drop.add_action(SecondaryButton("Paste path", icon="clipboard", key="Ctrl+V", size="lg"))
    grid.addWidget(panel(drop), 1, 1)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    section.body.addLayout(grid)

    row = QHBoxLayout()
    row.setSpacing(14)
    for title, steps in (
            ("The four steps — running", [
                ("Return the previous batch to the reserve", "998 returned · 2 left behind · 13:46",
                 "done"),
                ("Move 1 000 new folders in", "412 / 1 000 · ≈6 min left", "active"),
                ("Check for duplicates", "waiting"),
                ("Rebuild the playlist in Wallpaper Engine", "waiting")]),
            ("Finished with a problem", [
                ("Return the previous batch to the reserve", "998 returned · 13:46", "done"),
                ("Move 1 000 new folders in", "1 000 moved · 13:58", "done"),
                ("Check for duplicates", "3 set aside · 13:59", "done"),
                ("Rebuild the playlist in Wallpaper Engine", "Wallpaper Engine did not restart",
                 "failed")])):
        card = GlassPanel(padding="lg")
        inside = QVBoxLayout(card)
        inside.setSpacing(11)
        inside.addWidget(overline(title))
        inside.addWidget(StepList(steps))
        inside.addStretch()
        card.setFixedWidth(330)
        row.addWidget(card)
    card = GlassPanel(padding="lg")
    inside = QVBoxLayout(card)
    inside.setSpacing(11)
    inside.addWidget(overline("ActivityLine — spinner · thumb"))
    inside.addWidget(ActivityLine("1234567890 → myprojects"))
    with_thumb = ActivityLine("slow_tide-1234500001 → myprojects")
    with_thumb.set_thumb(previews[5])
    inside.addWidget(with_thumb)
    inside.addStretch()
    card.setFixedWidth(330)
    row.addWidget(card)
    row.addStretch()
    section.body.addLayout(row)
    row = QHBoxLayout()
    row.setSpacing(14)
    for title, live in (("SkeletonRows — filling", True), ("SkeletonRows — stopped", False)):
        card = GlassPanel(padding="lg")
        inside = QVBoxLayout(card)
        inside.setSpacing(11)
        inside.addWidget(overline(title))
        rows_ = SkeletonRows(live=live)
        rows_.setFixedHeight(4 * SkeletonRows.row_height())
        inside.addWidget(rows_)
        inside.addStretch()
        card.setFixedWidth(240)
        row.addWidget(card)
    row.addStretch()
    section.body.addLayout(row)
    return section


# ---- 17 feedback ----------------------------------------------------------------------------

LOG_SAMPLE = (
    ("13:41:02", "start", "Run 39 · 1 000 folders from W:\\wallpaper_reserve"),
    ("13:41:03", "step", "Closing Wallpaper Engine"),
    ("13:41:05", "step", "Returning the previous batch to the reserve"),
    ("13:43:12", "moved", "1234500998 → W:\\wallpaper_reserve"),
    ("13:43:12", "skip", "1234500999 is in use by Wallpaper Engine; left where it is"),
    ("13:43:13", "moved", "1234501000 → W:\\wallpaper_reserve"),
    ("13:46:40", "done", "998 returned · 2 left behind"),
    ("13:46:41", "step", "Moving 1 000 new folders in"),
    ("13:46:41", "moved", "1234567890 → myprojects"),
    ("13:46:42", "dupe", "1234567891 is already in myprojects; set aside"),
    ("13:46:42", "moved", "1234567892 → myprojects"),
    ("13:46:43", "fail", "1234567893: access denied writing to myprojects\\1234567893\\scene.pkg"),
    ("13:46:43", "moved", "1234567894 → myprojects"),
    ("13:46:44", "info", "412 of 1 000 moved · ≈6 min left"),
)


def _log(*, live: bool, expanded: bool, file: str = "rotator.log"):
    from app.ui.kit import LogPanel

    panel = LogPanel("Log", file=file, expanded=expanded, on_open_folder=lambda: None)
    panel.extend(LOG_SAMPLE)
    panel.set_live(live)
    return panel


SAFE_ROWS = [(f"12345{n:05d}", "no project.json · empty") for n in (11, 12, 27, 40, 58, 63, 71, 84, 96)]
MEDIA_ROWS = [("harbour_dusk_wip", "no project.json · holds 3 videos", 214 * 1024 ** 2),
              ("1234509912", "no project.json · holds scene.pkg", 38 * 1024 ** 2),
              ("old_tests", "no project.json · holds 12 images", 3 * 1024 ** 2)]


def confirm_destructive(parent=None, *, embedded: bool = False):
    from app.ui.kit import CheckGroup, CheckRow, ConfirmDialog

    return ConfirmDialog(
        "Delete 9 unusable folders?",
        "Wallpaper Engine identifies a wallpaper by its project.json, so it can never list "
        "these. Deleting is permanent: only the ticked folders are removed.",
        parent, destructive=True, icon="trash", embedded=embedded,
        groups=[CheckGroup("Safe to delete", [CheckRow(name, why, 0) for name, why in SAFE_ROWS],
                           tone="ok"),
                CheckGroup("Hold media — look first",
                           [CheckRow(name, why, size) for name, why, size in MEDIA_ROWS],
                           tone="warn", initially_checked=False)],
        confirm_text=lambda rows: f"Delete {len(rows)} permanently",
        actions=[("Open folder", lambda: None)])


def confirm_neutral(parent=None, *, embedded: bool = False):
    from app.ui.kit import ConfirmDialog

    return ConfirmDialog(
        "Start rotation 39?",
        "The Rotator does this, in this order. Nothing else on disk changes, and the run "
        "can be stopped between any two folders.",
        parent, icon="rotator", embedded=embedded, confirm_text="Start rotation",
        steps=[("Close Wallpaper Engine", "it is showing on 2 monitors"),
               ("Return the previous batch to the reserve", "1 000 folders → W:\\wallpaper_reserve"),
               ("Move 1 000 new folders in", "drawn at random from 8 204 not shown"),
               ("Rebuild the playlist and start Wallpaper Engine again", "")])


def confirm_written(parent=None, *, embedded: bool = False):
    from app.ui.kit import ConfirmDialog

    lines = [f"create {name} (765611980001000{n:02d})"
             for n, name in enumerate(("Copper Moth", "Fable Grove", "Orchard Loop"), 1)]
    lines += [f"update {name} (765611980001001{n:02d}): visited: 2026-09-13 → 2026-09-30"
              for n, name in enumerate(("Harbor Lights", "Moss & Ember", "Paper Kites",
                                        "Northwind", "Glasswork", "Tidepool", "Quiet Static",
                                        "Low Tide", "Second Story", "Ivy Hall", "Rain Desk",
                                        "Kettle Hum", "Slow Bloom", "North Pier"), 1)]
    return ConfirmDialog(
        "Write the review to the authors database?",
        "3 authors to create, 14 visit dates to move, 0 names to bring up to date. It is "
        "written in one go — all of it or none — and backed up straight after.",
        parent, icon="review", embedded=embedded, confirm_text="Write to the database",
        lines=lines, safe_default=True,
        note=("warn", "1 of these comes from a list read without a Steam key. Steam leaves "
                      "mature wallpapers out of those, and moving the visit date past them "
                      "means they will not be offered later."))


def review_form(parent=None, *, embedded: bool = False):
    from app.ui.kit import Dropdown, FormDialog, SpinBox, TextInput, Toggle

    form = FormDialog("Review settings", parent, icon="review", embedded=embedded,
                      body="What a scan reads, and the Steam key Review asks Steam with.")
    source = Dropdown()
    for option, count in (("new", 3366), ("all", 12547), ("filter", 836)):
        source.add_item(option, count=count)
    form.add_row("Review source", source, note="The Wallpaper Engine folder a scan reads the authors from.")
    form.add_row("New items per author, at most", SpinBox(minimum=1, maximum=500, value=40))
    key = TextInput("", placeholder="32 characters from steamcommunity.com/dev/apikey")
    form.add_row("Steam Web API key", key,
                 note="Kept encrypted for this Windows account.",
                 check=lambda f: (None if len(f.text().strip()) in (0, 32)
                                  else "a key is 32 characters"))
    form.add_row("After a scan", Toggle("Open the Review when it finds new items", checked=True))
    return form


class _Stage(QWidget):
    """A stand-in for a page, for toasts to stack over."""

    def __init__(self, height: int):
        super().__init__()
        self.setFixedHeight(height)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        box = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setBrush(theme.color("surface.subtle"))
        painter.setPen(QPen(theme.color("border.hairline"), 1))
        painter.drawRoundedRect(box, theme.R_LG, theme.R_LG)
        painter.setPen(theme.color("text.lo"))
        painter.setFont(theme.font("type.monoSm"))
        painter.drawText(box.adjusted(16, 14, -16, -14), Qt.AlignLeft | Qt.AlignTop,
                         "the page's content — toasts stack over its bottom-right corner, "
                         "and every click outside them reaches it")


def feedback_section() -> Section:
    from app.ui.kit import (
        GhostButton, GlassPanel, SecondaryButton, StatusLine, ToastHost,
    )

    section = Section(17, "Feedback",
                      "What reports work and what asks before acting. The log opens over "
                      "motion.slow; a toast rises in over 180 ms and goes after 6 s, except "
                      "danger; the status line says what runs now; dialogs appear at once, "
                      "over a scrim, and name exactly what they will do.")

    section.body.addWidget(overline("LogPanel — expanded, live · collapsed, with its problems"))
    row = QHBoxLayout()
    row.setSpacing(14)
    live = _log(live=True, expanded=True)
    row.addWidget(live, 3, Qt.AlignTop)
    closed = _log(live=False, expanded=False, file="copier.log")
    row.addWidget(closed, 2, Qt.AlignTop)
    section.body.addLayout(row)

    section.body.addWidget(overline("LogPanel filling a column (Overview) — collapsed, the newest "
                                    "lines · open"))
    row = QHBoxLayout()
    row.setSpacing(14)
    for expanded in (False, True):
        holder = QWidget()
        holder.setFixedSize(306, 260)
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 0, 0)
        glance = _log(live=True, expanded=expanded)
        glance.set_file("rotator/2026-09-19.log", writing=False)
        glance.set_fill(True)
        column.addWidget(glance)
        row.addWidget(holder, 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)

    section.body.addWidget(overline("Toast — ok · info · warn · danger, stacked over a page"))
    stage = _Stage(318)
    host = ToastHost(stage)
    for words, variant, action in (
            ("37 wallpapers created in myprojects.", "ok", "Open folder"),
            ("The Tracker is counting again: 201 on the playlist.", "info", None),
            ("2 folders were in use and stayed in the reserve.", "warn", "Open log"),
            ("The rotation stopped: access denied writing to myprojects.", "danger", "Open log")):
        host.show_toast(words, variant, action=action, on_action=lambda: None, timeout=None)
    section.body.addWidget(stage)
    fire = QHBoxLayout()
    fire.setSpacing(10)
    for variant in ("ok", "info", "warn", "danger"):
        button = SecondaryButton(f"Fire {variant}", size="sm")
        button.clicked.connect(lambda _=False, v=variant: host.show_toast(
            {"ok": "Copied 12 folders.", "info": "A scan is due today.",
             "warn": "3 duplicates were set aside.",
             "danger": "Steam did not answer for 30 seconds."}[v], v,
            action="Undo" if v == "ok" else None, on_action=lambda: None))
        fire.addWidget(button)
    fire.addWidget(text("in the app only; a window that is hidden hands this to the tray",
                        "type.monoSm", "text.lo"))
    fire.addStretch()
    section.body.addLayout(fire)

    section.body.addWidget(overline("StatusLine — running · idle · ok · warn · error, then one cycling"))
    lines = GlassPanel(padding="none")
    column = QVBoxLayout(lines)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(0)
    running, idle, ok, warn, error, cycling = (StatusLine() for _ in range(6))
    running.set_running("Rotator · step 3 of 4 — moving 1 000 folders into myprojects", 412, 1000,
                        on_show=lambda: None)
    idle.set_idle("Nothing running · last run finished 13:52")
    ok.set_ok("Run 39 finished cleanly · Moved 1000, returned 998")
    warn.set_warn("Run 38 finished with problems · 2 folders could not be moved", "See problems",
                  lambda: None)
    error.set_error("The rotation stopped: access denied writing to myprojects", "Open log",
                    lambda: None)
    for line in (running, idle, ok, warn, error, cycling):
        column.addWidget(line)
    section.body.addWidget(lines)
    states = [lambda n: cycling.set_running("Copying · harbour_dusk.mp4", n, 41,
                                            on_show=lambda: None),
              lambda n: cycling.set_ok("Copying 41 folders finished cleanly · 123 of 123 copies made"),
              lambda n: cycling.set_warn("Copied with 3 skipped", "Show", lambda: None),
              lambda n: cycling.set_error("Copier stopped: the destination is full", "Open log",
                                          lambda: None)]
    step = {"i": 0}

    def cycle() -> None:
        i = step["i"]
        states[(i // 6) % 4](min(41, (i % 6) * 8 + 1))
        step["i"] = i + 1

    cycle()
    if not GRAB:
        clock = QTimer(section)
        clock.timeout.connect(cycle)
        clock.start(700)
        feed = QTimer(section)
        lines_fed = {"n": 0}

        def more() -> None:
            n = lines_fed["n"] = lines_fed["n"] + 1
            kind = "dupe" if n % 11 == 0 else "moved"
            live.append(None, kind, f"12345{67894 + n:05d} → myprojects")

        feed.timeout.connect(more)
        feed.start(900)

    section.body.addWidget(overline("ConfirmDialog and FormDialog — the buttons open them over "
                                    "this window"))
    opens = QHBoxLayout()
    opens.setSpacing(10)
    for words, make in (("Destructive confirmation", confirm_destructive),
                        ("Neutral confirmation", confirm_neutral),
                        ("A plan, Cancel first", confirm_written), ("Form", review_form)):
        button = GhostButton(words, outlined=True)
        button.clicked.connect(lambda _=False, m=make, b=button: m(b.window()).ask())
        opens.addWidget(button)
    opens.addStretch()
    section.body.addLayout(opens)
    row = QHBoxLayout()
    row.setSpacing(40)
    row.addWidget(confirm_destructive(embedded=True), 0, Qt.AlignTop)
    row.addWidget(confirm_neutral(embedded=True), 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)
    row = QHBoxLayout()
    row.setSpacing(40)
    row.addWidget(confirm_written(embedded=True), 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)
    row = QHBoxLayout()
    row.setSpacing(40)
    row.addWidget(review_form(embedded=True), 0, Qt.AlignTop)
    note = text("Destructive: Cancel is the default and has focus when it opens; the Danger "
                "button follows the ticks and is off with none. A group's box ticks or clears "
                "all of it, including the rows folded under “N more like these”. Esc cancels "
                "either kind. A plan lists its first 14 lines and how many more; with a "
                "note that makes it one to think twice about, Cancel is the default there "
                "too. A form's Save stays off until every field is right, and a field says "
                "what is wrong once it has been touched.",
                "type.bodySm", "text.mid", wrap=True)
    note.setFixedWidth(420)
    row.addWidget(note, 0, Qt.AlignTop)
    row.addStretch()
    section.body.addLayout(row)
    return section


# ---- 18 the frame ---------------------------------------------------------------------------

def shell_section() -> Section:
    from app.ui.kit import GhostButton, NavItem, NavState, PageHeader, Sidebar, TitleBar

    section = Section(18, "The frame",
                      "The title bar, the sidebar and the page header: they never move. A nav "
                      "item says what its page is doing — a bar and a percentage, a count and a "
                      "mini bar, a warn badge, or a word — and in the rail, below 1200 px, a "
                      "dot stands for the bar and the badge.")
    states = (
        ("Overview", "overview", NavState(), "nothing"),
        ("Rotator", "rotator", NavState.progress(412, 1000), "progress"),
        ("Tracker", "tracker", NavState.count(4, 201), "count"),
        ("Review", "review", NavState.badge(12), "badge"),
        ("Creator", "creator", NavState.status("idle"), "status"),
        ("Rotator", "rotator", NavState.status("ready · run 39", below=True), "status below"),
        ("Rotator", "rotator", NavState.status("clean · run 39", "ok", below=True), "ok"),
        ("Rotator", "rotator", NavState.status("2 problems", "warn", below=True), "warn"),
    )
    table = StateTable(section, ("DEFAULT", "HOVER", "SELECTED", "FOCUS", "RAIL"))

    def item(name: str, glyph: str, state: NavState, how: str | None = None,
             rail: bool = False) -> NavItem:
        widget = NavItem(name.casefold(), name, glyph)
        widget.set_state(state)
        if rail:
            widget.set_rail(True)
        else:
            widget.setFixedWidth(theme.SIDEBAR_ITEMS)
        if how == "selected":
            widget.set_selected(True)
        elif how:
            in_state(widget, how)
        return widget

    for name, glyph, state, note in states:
        table.add("NavItem", note, item(name, glyph, state), item(name, glyph, state, "hover"),
                  item(name, glyph, state, "selected"), item(name, glyph, state, "focus"),
                  item(name, glyph, state, "selected" if note == "progress" else None, rail=True))

    section.body.addSpacing(8)
    row = QHBoxLayout()
    row.setSpacing(28)
    for rail in (False, True):
        sidebar = Sidebar()
        sidebar.add_section("The loop")
        for key, name, state in (("overview", "Overview", NavState()),
                                 ("rotator", "Rotator", NavState.progress(412, 1000)),
                                 ("tracker", "Tracker", NavState.count(4, 201)),
                                 ("review", "Review", NavState.badge(12))):
            sidebar.add_item(key, name, key).set_state(state)
        sidebar.add_section("Utilities")
        for key, name in (("cleaner", "Cleaner"), ("creator", "Creator")):
            sidebar.add_item(key, name, key).set_state(NavState.status("idle"))
        sidebar.add_item("settings", "Settings", "settings", footer=True)
        sidebar.next_in_loop.set_text(f"197 left on Monitor1 — rotate again ≈21{chr(0xA0)}Sep")
        sidebar.set_current("rotator")
        sidebar.set_rail(rail)
        sidebar.setFixedHeight(560)
        row.addWidget(sidebar, 0, Qt.AlignTop)

    column = QVBoxLayout()
    column.setSpacing(18)
    bar = TitleBar("Toolkit")
    bar.setFixedWidth(760)
    column.addWidget(bar)
    header = PageHeader()
    header.setFixedWidth(760)
    header.set_title("Rotator")
    header.set_subtitle("Nothing running · last run finished 13:58")
    header.set_actions([GhostButton("Run history", outlined=True)])
    column.addWidget(header)
    caption = text("Caption buttons: 42 × 32, the glyph in text.lo; close turns danger.solid "
                   "under the pointer. Maximise belongs to Windows (its snap layouts).",
                   "type.bodySm", "text.mid", wrap=True)
    caption.setFixedWidth(760)
    column.addWidget(caption)
    buttons = QHBoxLayout()
    buttons.setSpacing(18)
    from app.ui.kit import CaptionButton
    for kind, how in (("minimise", "hover"), ("maximise", None), ("maximise", "hover"),
                      ("close", "hover"), ("close", "pressed")):
        button = in_state(CaptionButton(kind), how)
        if kind == "maximise" and how is None:
            button.set_maximised(True)
        buttons.addWidget(button)
    buttons.addStretch()
    column.addLayout(buttons)
    column.addStretch()
    row.addLayout(column)
    row.addStretch()
    section.body.addLayout(row)
    return section


class SampleWindow(QWidget):
    """A page of the app, made up, for a dialog to open over in a grab."""

    def __init__(self):
        super().__init__()
        from app.ui.kit import GlassPanel, StatusLine, StepList

        kit_base.declare(self)
        self.resize(1180, 760)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        page = QVBoxLayout()
        page.setContentsMargins(28, 24, 28, 20)
        page.setSpacing(14)
        page.addWidget(text("Rotator", "type.h2", "text.hi"))
        card = GlassPanel(padding="lg")
        inside = QVBoxLayout(card)
        inside.addWidget(overline("The four steps"))
        inside.addWidget(StepList([("Return the previous batch to the reserve", "waiting"),
                                   ("Move 1 000 new folders in", "waiting"),
                                   ("Check for duplicates", "waiting"),
                                   ("Rebuild the playlist in Wallpaper Engine", "waiting")]))
        page.addWidget(card)
        page.addWidget(_log(live=False, expanded=False))
        page.addStretch()
        column.addLayout(page, 1)
        status = StatusLine()
        status.set_idle("Nothing running · last run finished 13:52")
        column.addWidget(status)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        theme.paint_app_background(painter, self.rect())
        kit_base.paint(painter, self, event.rect())


DIALOG_GRABS = {"confirm-neutral": confirm_neutral, "confirm-destructive": confirm_destructive,
                "confirm-written": confirm_written, "form": review_form}


def grab_dialogs(folder: Path) -> list[Path]:
    """Each dialog open over a sample page, as the window would show it."""
    folder.mkdir(parents=True, exist_ok=True)
    window = SampleWindow()
    window.show()
    QApplication.processEvents()
    saved = []
    for name, make in DIALOG_GRABS.items():
        dialog = make(window)
        dialog.show()
        QApplication.processEvents()
        wait(80)
        image = window.grab().toImage()
        painter = QPainter(image)
        painter.drawPixmap(dialog.geometry().topLeft() - window.geometry().topLeft(), dialog.grab())
        painter.end()
        target = folder / f"{name}.png"
        image.save(str(target))
        saved.append(target)
        dialog.done(0)
    return saved


# ---- the page -------------------------------------------------------------------------

# ---- 19 the favorite's mark --------------------------------------------------------------------

def marks_section() -> Section:
    from app.ui.kit import Cell, Column, GlassPanel, MarkCell, Table, TableModel, ThumbGrid

    section = Section(19, "The favorite's mark",
                      "A heart between the preview and the name (MarkCell), and the row lit from "
                      "it: 28 px that take a click of their own, or Ctrl+D. Each state has a shape "
                      "of its own; the heart over the column sorts. Click one: adding spreads the "
                      "light in 340 ms, removing lets go in 160.")
    previews = synthetic_previews()

    class Marked(TableModel):
        def cell(self, item, c):
            title, mark, note = item
            if c == len(self.columns) - 2:
                return MarkCell(title, "text.hi" if note == "on screen" else None, mark=mark,
                                icon="lock" if note == "[protected]" else None,
                                sub="the playlist entry is stale" if note == "stale" else "")
            if c == len(self.columns) - 1:
                return Cell(note, "accent.hover", strong=True) if note == "on screen" else note
            return f"{self.items().index(item) + 1:03d}"

        def mark_key(self, item):
            return None if item[1] == "unknown" else item[1].endswith("on")

        def thumb_source(self, item):
            return previews[self.items().index(item) % len(previews)]

        def row_dimmed(self, item):
            return item[2] == "shown"

    def toggled(view, model):
        def toggle(row, *_):
            item = model.item_at(row)
            on = not model.mark_key(item)
            item[1] = "on" if on else "off"
            view.play_mark(row, "add" if on else "remove")
        return toggle

    def filled(table, model, height):
        panel = GlassPanel(padding="none")
        inside = QVBoxLayout(panel)
        inside.setContentsMargins(0, 0, 0, 0)
        table.setModel(model)
        table.setFixedHeight(height)
        inside.addWidget(table)
        section.body.addWidget(panel)

    name = Column("Folder", None, thumb="rowxs", font="type.folder", mark=True)
    states = Marked([name, Column("", 110, mono=True, tone="text.mid")],
                    [["Paper Lanterns", "on", "on"], ["Harbour Pine", "off", "off"],
                     ["Tram Window", "on", "on, hovered"], ["Quiet Moth", "unknown", "unknown"], ["Prism Quiet", "saving-on", "saving-on"],
                     ["Cedar Mist", "saving-off", "saving-off"], ["Red Signal", "refused-on", "refused-on"],
                     ["Low Orbit", "refused-off", "refused-off"], ["Night Bus", "on", "[protected]"],
                     ["Slow Ferry", "on", "stale"]])
    table = Table()
    filled(table, states, table.horizontalHeader().sizeHint().height()
           + len(states.items()) * (theme.THUMB["rowxs"][1] + 2 * theme.TABLE_ROW_PAD))
    table.action_clicked.connect(toggled(table, states))
    section.hover_rows = [(table, 2)]

    section.body.addWidget(overline("Over the rows that have a look of their own · sorted by the mark"))
    playlist = Marked([Column("#", 32, "right", mono=True, tone="text.lo"), name,
                       Column("State", 110, "right", mono=True, tone="text.mid")],
                      [["Prism Quiet", "on", "on screen"], ["Harbour Pine", "off", "queued"],
                       ["Low Orbit", "on", "shown"], ["Cedar Mist", "off", "shown"],
                       ["Ember Station", "on", "queued"]])
    playlist.sort_by_mark()
    tracker = Table()
    filled(tracker, playlist, tracker.horizontalHeader().sizeHint().height()
           + len(playlist.items()) * (theme.THUMB["rowxs"][1] + 2 * theme.TABLE_ROW_PAD))
    tracker.selectRow(0)
    tracker.action_clicked.connect(toggled(tracker, playlist))

    section.body.addWidget(overline("On a ThumbGrid's cards"))
    cards = Marked([name, Column("State")],
                   [["Prism Quiet", "on", "on screen"], ["Harbour Pine", "off", "queued"],
                    ["Low Orbit", "on", "shown"], ["Quiet Moth", "unknown", "queued"]])
    grid = ThumbGrid(0, (1,))
    grid.setModel(cards)
    grid.setCurrentIndex(cards.index(0, 0))
    grid.setFixedHeight(theme.THUMB["row"][1] + 70)
    grid.mark_clicked.connect(toggled(grid, cards))
    section.body.addWidget(grid)
    return section


# Every section, in the design system's order. Kit steps add theirs here.
SECTIONS = {
    "color": color_section,
    "type": type_section,
    "space": space_section,
    "motion": motion_section,
    "icons": icons_section,
    "controls": controls_section,
    "buttons": buttons_section,
    "inputs": inputs_section,
    "selection": selection_section,
    "chips": chips_section,
    "panels": panels_section,
    "fields": fields_section,
    "progress": progress_section,
    "cards": cards_section,
    "tables": tables_section,
    "empty": empty_section,
    "feedback": feedback_section,
    "shell": shell_section,
    "marks": marks_section,
}


def build_page(names) -> tuple[Page, dict[str, Section]]:
    page = Page()
    page.setFixedWidth(PAGE_WIDTH)
    column = QVBoxLayout(page)
    column.setContentsMargins(*PAGE_PADDING)
    column.setSpacing(0)
    if len(names) > 1:
        column.addWidget(text("Toolkit Design System", "type.h1", "text.hi"))
        column.addWidget(text("drawn by app/theme.py and app/ui/kit", "type.monoSm", "text.lo"))
    built = {}
    for name in names:
        section = SECTIONS[name]()
        built[name] = section
        column.addWidget(section)
    column.addStretch()
    page.adjustSize()
    return page, built


def settle(page: Page) -> None:
    """Size the page again once it is on screen. Widgets take the stylesheet
    when they are first shown, which can change their size; measured before
    that, the page comes out short and Qt squeezes the rows to fit."""
    QApplication.processEvents()
    page.resize(PAGE_WIDTH, page.layout().totalHeightForWidth(PAGE_WIDTH))
    QApplication.processEvents()


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def await_thumbs(page: QWidget, limit_ms: int = 5000) -> None:
    """Wait until every thumbnail the page asked for has been read."""
    from PySide6.QtCore import QElapsedTimer

    from app.ui.kit import ThumbLoader

    clock = QElapsedTimer()
    clock.start()
    loaders = page.findChildren(ThumbLoader) + QApplication.instance().findChildren(ThumbLoader)
    while clock.elapsed() < limit_ms:
        wait(120)
        if all(loader.local_pool.activeThreadCount() == 0 for loader in loaders):
            wait(120)             # the last arrivals, queued to this thread
            return


def grab(which: str, out: Path) -> list[Path]:
    """Save one section (or all of them, into a folder) as the design crops them."""
    names = list(SECTIONS) if which == "all" else [which]
    page, built = build_page(names)
    page.show()
    page.setFocus()               # no control starts with focus it was not given
    settle(page)
    wait(300)                     # let the loops reach a frame worth seeing
    await_thumbs(page)
    for section in built.values():
        for table, row in section.hover_rows:
            table._hover_to(row)
    QApplication.processEvents()
    saved = []
    for name, section in built.items():
        target = out / f"{name}.png" if which == "all" else out
        target.parent.mkdir(parents=True, exist_ok=True)
        page.grab(section.geometry()).save(str(target))
        saved.append(target)
    return saved


def main() -> int:
    app = QApplication(sys.argv)
    theme.apply(app)

    args = sys.argv[1:]
    if GRAB:
        i = args.index("--grab")
        try:
            which, out = args[i + 1], Path(args[i + 2])
        except IndexError:
            print("usage: kit_preview.py --grab <section|all> <out.png|folder>")
            return 2
        if which == "dialogs":
            for path in grab_dialogs(out):
                print(f"saved {path}")
            return 0
        if which != "all" and which not in SECTIONS:
            print(f"no section {which!r}; there are: {', '.join(SECTIONS)}, and dialogs")
            return 2
        for path in grab(which, out):
            print(f"saved {path}")
        return 0

    page, _ = build_page(list(SECTIONS))
    scroll = QScrollArea()
    scroll.setWindowTitle("Kit preview")
    scroll.setWidget(page)
    scroll.setWidgetResizable(False)
    scroll.setAlignment(Qt.AlignHCenter)
    scroll.setStyleSheet(f"QScrollArea {{ background: {theme.css('bg.solid')}; }}")
    scroll.resize(PAGE_WIDTH + 24, 900)
    scroll.show()
    page.setFocus()
    settle(page)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
