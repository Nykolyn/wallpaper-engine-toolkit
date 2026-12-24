"""The favorite on the desktop widget: a heart, and nothing else, says it; the glass is
the same for every wallpaper and stands still, and every word stays readable.

Nothing here waits for a clock: the timer's own slot is driven by hand.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
os.environ["WALLPAPER_TOOLKIT_DATA"] = tempfile.mkdtemp(prefix="widget_marks_")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QPoint, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from app import animations, desktop_widget as drawing, theme, widget_glass as glass  # noqa: E402
from app.engines.wallpaper_timer import Countdown  # noqa: E402
from app.settings import Settings  # noqa: E402

app = QApplication.instance() or QApplication([])
theme.apply(app, styled=False)
animations.ENABLED = True           # whatever this machine's Windows says
checks = []


def check(label, condition):
    checks.append(bool(condition))
    print(("PASS " if condition else "FAIL ") + label)


SIZES = (112, 144, 176)
DESIGNS = ("rectangles", "rings")


def reading(monitor="Monitor1", current="X:/a.mp4", seen=88):
    return SimpleNamespace(monitor=monitor, playlist="evening", seen=seen, total=201,
                           percent=seen * 100 // 201, current=current, current_title="Paper Lanterns")


class Desk:
    """A widget with made-up monitors, whose favorites are given to its rows."""

    def __init__(self, design="rectangles", mode="compact", size=144, monitors=1, favorite="on"):
        settings = Settings({"widget": {"profiles": {"default": {"design": design, "mode": mode, "size": size}}}})
        settings.save()                 # a widget closed before has written its place there
        self.widget = drawing.DesktopWidget(settings)
        self.readings = [reading(f"Monitor{n + 1}") for n in range(monitors)]
        self.clocks = {p.monitor: Countdown(p.monitor, 600, running=255, known=True) for p in self.readings}
        self.favorite = favorite
        self.tell()

    def tell(self, clicked=True):
        """`clicked`: a new favorite was asked for on these rows' own hearts."""
        for row in self.widget.rows:
            row.asked = clicked
        self.widget.render(self.readings, self.clocks, self.readings[0],
                           favorites={p.monitor: (f"X:/workshop/content/431960/{p.monitor[-1]}", self.favorite, "")
                                      for p in self.readings})

    def show(self):
        self.widget.show()
        app.processEvents()
        return self

    def image(self):
        return self.widget.grab().toImage().convertToFormat(QImage.Format_ARGB32_Premultiplied)

    def over(self, colour):
        """The widget over a desktop of one colour."""
        image = QImage(self.widget.size(), QImage.Format_RGB32)
        image.fill(QColor(colour))
        QWidget.render(self.widget, image, QPoint(), QRegion(), QWidget.DrawChildren)
        return image


# ---- the painted glass --------------------------------------------------------------------

def apart(a, b):
    """The largest difference between two pictures, in steps of 255."""
    return max(abs(x - y) for x, y in zip(bytes(a.constBits()), bytes(b.constBits())))


def shape(state, design, size):
    """The widget without any colour."""
    desk = Desk(design, size=size, favorite=state)
    return desk.image().convertToFormat(QImage.Format_Grayscale8)


def differing(a, b, box):
    return sum(abs(a.pixelColor(x, y).red() - b.pixelColor(x, y).red()) > 40
               for x in range(box.left(), box.right()) for y in range(box.top(), box.bottom()))


for design in DESIGNS:
    for size in SIZES:
        spot, side = glass.heart_at(design, size), size * .13
        box = QRectF(spot.x() - side / 2, spot.y() - side / 2, side, side).toAlignedRect()
        on, off, unknown, refused = (shape(s, design, size) for s in ("on", "off", "unknown", "refused-off"))
        check(f"{design} {size}: the hearts differ in shape, without their colour",
              min(differing(on, off, box), differing(off, unknown, box), differing(off, refused, box)) >= 4)

# ---- it stands still ----------------------------------------------------------------------

for design in DESIGNS:
    for mode in ("compact", "expanded"):
        for favorite in ("on", "off", "unknown"):
            desk = Desk(design, mode, favorite=favorite, monitors=1 if mode == "compact" else 2).show()
            before, painted = desk.image(), []
            with patch.object(drawing.MonitorRow, "paintEvent", lambda row, event: painted.append(row)):
                for _ in range(40):
                    desk.widget._advance(83)
                app.processEvents()
            check(f"{design} {mode} {favorite}: while it plays no timer runs and nothing is painted again",
                  not desk.widget._motion.isActive() and not painted and desk.image() == before)
            desk.widget.close()
with patch.object(animations, "ENABLED", False):
    still = Desk().show()
    still.favorite = "off"
    still.tell()
    check("Windows' animations off: a changed favorite is there at once",
          still.widget.rows[0]._change is None and not still.widget._motion.isActive())
    still.widget.close()

for design in DESIGNS:
    for mode in ("compact", "expanded"):
        images = []
        for favorite in ("on", "off", "unknown"):
            desk = Desk(design, mode, favorite=favorite)
            heart = desk.widget.rows[0].heart
            image = desk.image()
            painter = QPainter(image)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(heart.rect().translated(heart.mapTo(desk.widget, QPoint())), Qt.black)
            painter.end()
            images.append(image)
        check(f"{design} {mode}: a favorite, another and one not known differ by the heart alone",
              images[0] == images[1] == images[2])

# ---- nothing outside the lenses ----------------------------------------------------------------

for design in DESIGNS:
    for size in SIZES:
        reach = QPainterPath()
        reach.setFillRule(Qt.WindingFill)
        grow = size * glass.SHADOW * 1.3
        for rect, radius in glass.outlines(design, size):
            reach.addRoundedRect(rect.adjusted(-grow, -grow, grow, grow), radius + grow, radius + grow)
        image = Desk(design, size=size).image()
        clean = all(image.pixelColor(x, y).alpha() == 0 for x in range(size) for y in range(size)
                    if not reach.intersects(QRectF(x, y, 1, 1)))
        check(f"{design} {size}: outside the lenses and their shadow the widget is transparent", clean)

# ---- the fill's edge ------------------------------------------------------------------------------

for favorite in ("on", "off"):
    desk = Desk(favorite=favorite)
    back, front = glass.lenses(144)
    least = 99.0
    image = desk.over("#808080")
    for rect, share, y in ((back, 88 / 201, back.top() + back.height() * .47),
                           (front, .425, front.bottom() - front.height() * .12)):
        edge = rect.left() + rect.width() * share
        sides = [image.pixelColor(round(edge + d), round(y)) for d in (-3, 3)]
        least = min(least, sides[0].lightnessF() * 100 - sides[1].lightnessF() * 100)
    check(f"{favorite}: the fill is lighter than the rest ({least:.1f} points)",
          least >= 5)

# ---- readable on any desktop -----------------------------------------------------------

BLACK = QColor(Qt.black)
DESKTOPS = ("#ffffff", "#000000", "#ff2d55", "#808080")
draw_text = drawing._text


def measure(design, mode, size, favorite, change=None):
    """(lowest contrast of a text, lowest of the heart) over the four desktops."""
    desk = Desk(design, mode, size, 1, favorite)
    if change:
        change(desk)
        desk.tell()
    row, painted = desk.widget.rows[0], []

    def record(painter, rect, value, token, colour="text.mid", *args, **kwargs):
        # Where its letters are, from drawing it once more by itself.
        alone = QImage(desk.widget.size(), QImage.Format_ARGB32_Premultiplied)
        alone.fill(Qt.transparent)
        other = QPainter(alone)
        other.setTransform(painter.transform())
        other.translate(row.mapTo(desk.widget, QPoint()))
        draw_text(other, rect, value, token, colour, *args, **kwargs)
        other.end()
        letters = [(x, y) for y in range(alone.height()) for x in range(alone.width())
                   if alone.pixelColor(x, y).alpha() > 60]
        painted.append((value, letters[::3], theme.color(colour) if isinstance(colour, str) else colour))
        return draw_text(painter, rect, value, token, colour, *args, **kwargs)

    row.forget()
    with patch.object(drawing, "_text", record):
        desk.image()
    top = row.mapTo(desk.widget, QPoint())
    words, heart = (99.0, ""), 99.0
    spot = glass.heart_at(design, size) if mode == "compact" else glass.ROW_HEART
    side = (size * .13 if mode == "compact" else glass.ROW_GLYPH) / 16
    ink = row._ink
    for desktop in DESKTOPS:
        row._ink = drawing.QPixmap()                        # the glass alone, under the words
        bare = desk.over(desktop)
        row._ink = ink
        for value, letters, colour in painted:
            ground = max((bare.pixelColor(x, y) for x, y in letters), key=lambda c: theme.contrast(c, BLACK))
            words = min(words, (theme.contrast(colour, ground), value))
        whole = desk.over(desktop)
        # Across the heart's left edge: its line, and the dark edge outside it.
        y = round(top.y() + spot.y() + (6 - 8) * side)
        across = [whole.pixelColor(round(top.x() + spot.x() + (u / 4 - 8) * side), y) for u in range(-6, 14)]
        light = max(range(len(across)), key=lambda n: theme.contrast(across[n], BLACK))
        heart = min(heart, max(theme.contrast(across[light], c) for c in across[:light + 1]))
    return words, heart


for design in DESIGNS:
    for mode, size in (("compact", 112), ("compact", 144), ("compact", 176), ("expanded", 144)):
        for favorite in ("on", "off", "unknown"):
            (words, value), heart = measure(design, mode, size, favorite)
            check(f"{design} {mode} {size} {favorite}: text {words:.2f} ({value}), heart {heart:.2f}",
                  words >= 4.5 and heart >= 3)


def paused(desk):
    desk.clocks["Monitor1"].paused = True


def done(desk):
    desk.readings[0].seen, desk.readings[0].percent = 201, 100


def unknown(desk):
    desk.clocks["Monitor1"].known = False


def pointed(desk):
    desk.widget.rows[0].heart.setAttribute(Qt.WA_UnderMouse)


def nearly(desk):
    """Every word on a filled part."""
    desk.readings[0].seen, desk.readings[0].percent = 200, 99
    desk.clocks["Monitor1"].running = 597


for name, change in (("nearly full", nearly), ("paused", paused), ("finished", done), ("timer unknown", unknown),
                     ("pointer over", pointed)):
    for design in DESIGNS:
        for mode in ("compact", "expanded"):
            for favorite in ("on", "off"):
                (words, value), heart = measure(design, mode, 112, favorite, change)
                check(f"{name} {design} {mode} {favorite}: text {words:.2f} ({value}), heart {heart:.2f}",
                      words >= 4.5 and heart >= 3)
for favorite in ("saving-on", "saving-off", "refused-on", "refused-off"):
    for design in DESIGNS:
        (words, value), heart = measure(design, "compact", 112, favorite)
        check(f"{design} {favorite}: text {words:.2f} ({value}), heart {heart:.2f}", words >= 4.5 and heart >= 3)

# ---- what is said, and the change -------------------------------------------------------------------

for design in DESIGNS:
    for state, said in (("saving-on", {"Saving…"}), ("refused-off", {"Steam", "refused"}), ("on", set())):
        for mode in ("compact", "expanded"):
            desk = Desk(design, mode, favorite=state)
            painted = []
            desk.widget.rows[0].forget()
            with patch.object(drawing, "_text", lambda p, rect, value, *a, **k: painted.append(value)):
                desk.image()
            words = set(" ".join(painted).split())
            check(f"{design} {mode} {state}: the refusal and the wait are said in words", said <= words
                  and ("refused" in words) == (state == "refused-off"))
for design in DESIGNS:
    for size in SIZES:
        painted = []
        desk = Desk(design, size=size, favorite="saving-on")
        desk.widget.rows[0].forget()
        with patch.object(drawing, "_text", lambda p, rect, value, token, *a, **k: painted.append(
                (rect.height(), QFontMetricsF(theme.font(token) if isinstance(token, str) else token).height()))):
            desk.image()
        check(f"{design} {size}: no letter is cut off below", all(room >= needed for room, needed in painted))
row = Desk(favorite="unknown").widget.rows[0]
check("the state is told to a screen reader", "favorite not known yet" in row.accessibleDescription())

desk = Desk(favorite="off").show()
row = desk.widget.rows[0]
desk.favorite = "on"
desk.tell()
check("added: the heart fills, on the timer",
      row._change is not None and row._change.kind == "add" and desk.widget._motion.isActive())
start = desk.image()
desk.widget._advance(120)
middle = desk.image()
desk.widget._advance(125)
check("for 240 ms, and then the timer stops", row._change is None and not desk.widget._motion.isActive())
check("through pictures between the two", start != middle != desk.image())
desk.favorite = "off"
desk.tell()
kind = row._change.kind
desk.widget._advance(200)
check("removed: in half the time", kind == "remove" and row._change is None)
desk.favorite = "saving-on"
desk.tell()
desk.widget._advance(500)
desk.favorite = "refused-off"
desk.tell()
check("refused: it goes back", row._change.kind == "refused")
desk.widget._advance(500)
desk.readings[0].current = "X:/b.mp4"
desk.favorite = "on"
desk.tell()
check("another wallpaper, and that one a favorite: a quiet cross-fade", row._change.kind == "quiet")
desk.widget._advance(300)
check("of 400 ms", row._change is not None)
desk.widget._advance(110)
check("and over", row._change is None)
desk.readings[0].current = "X:/c.mp4"
desk.tell()
check("another favorite: nothing to show", row._change is None and not desk.widget._motion.isActive())
desk.widget.close()

for was, now in (("on", "off"), ("off", "on"), ("saving-on", "refused-off")):
    desk = Desk(favorite=was).show()
    desk.favorite = now
    desk.tell(clicked=False)
    check(f"{was} to {now}, clicked in another widget or in the window: a quiet cross-fade",
          desk.widget.rows[0]._change.kind == "quiet")
    desk.widget.close()

desk = Desk(mode="expanded", monitors=2, favorite="off").show()
rows = desk.widget.rows
folder = "X:/both"


def both(state):
    desk.widget.render(desk.readings, desk.clocks, desk.readings[0],
                       favorites={p.monitor: (folder, state, "") for p in desk.readings})
    return [row._change and row._change.kind for row in rows]


def ended():
    desk.widget._advance(250)
    desk.widget._advance(250)


for row in rows:
    row.asked = False
both("off")
ended()
desk.widget.favorite_requested.connect(desk.widget.play_favorite)       # the tray's part
desk.widget._ask_favorite(folder, "Monitor2", True)
check("two monitors with one wallpaper: only the heart that was clicked plays", both("saving-on") == ["quiet", "add"])
ended()
desk.widget.play_favorite(folder)
check("also when Steam refuses", both("refused-off") == ["quiet", "refused"])
ended()
check("the next change, made elsewhere, is quiet in both", both("on") == ["quiet", "quiet"])
desk.widget.close()

for design in DESIGNS:
    for mode in ("compact", "expanded"):
        for state in ("on", "off", "unknown"):
            desk = Desk(design, mode, favorite=state)
            heart = desk.widget.rows[0].heart
            plain = desk.image()
            heart.setAttribute(Qt.WA_UnderMouse)
            over = desk.image()
            box = heart.rect().translated(heart.mapTo(desk.widget, QPoint()))
            for image in (plain, over):         # apart from the heart's own place
                painter = QPainter(image)
                painter.setCompositionMode(QPainter.CompositionMode_Clear)
                painter.fillRect(box.adjusted(-1, -1, 1, 1), Qt.black)
                painter.end()
            heart.setAttribute(Qt.WA_UnderMouse, False)
            check(f"{design} {mode} {state}: the pointer lights the place around the heart, if it takes a click",
                  plain == over and (desk.image() != (heart.setAttribute(Qt.WA_UnderMouse), desk.image())[1])
                  == (state != "unknown"))

# The keyboard's ring, or a click, takes nothing from the heart.
for design in DESIGNS:
    spot, side = glass.heart_at(design, 144), 144 * .13
    box = QRectF(spot.x() - side / 2, spot.y() - side / 2, side, side).toAlignedRect()
    for state in ("off", "unknown", "on", "refused-off", "refused-on"):
        desk = Desk(design, favorite=state)
        plain = desk.image()
        with patch.object(drawing.MonitorRow, "hasFocus", lambda row: True):
            focused = desk.image()
        check(f"{design} {state}: the heart is the same with the focus ring",
              plain != focused and plain.copy(box) == focused.copy(box))


class Clock:
    """The change's stopwatch, turned by hand."""

    def __init__(self):
        self.ms = 0

    def start(self):
        self.ms = 0

    def restart(self):
        passed, self.ms = self.ms, 0
        return passed


desk = Desk(favorite="on").show()
clock = desk.widget._motion_clock = Clock()
clock.ms = 80                       # since the last change
desk.favorite = "off"
desk.tell()
clock.ms += 5
desk.widget._motion.timeout.emit()
check("a change counts from its own beginning", desk.widget.rows[0]._change.ms == 5)
desk.widget.close()

for design in DESIGNS:
    for first, then in (("on", "off"), ("off", "on")):
        for at in (60, 120, 170):
            desk = Desk(design, favorite=then).show()
            desk.widget._motion.stop()
            desk.favorite = first
            desk.tell()
            desk.image()
            desk.widget.rows[0].advance(at)
            last = desk.image()
            desk.favorite = then
            desk.tell()
            step = apart(last, desk.image())
            check(f"{design}: {first} taken back after {at} ms goes on from what is seen ({step})", step <= 6)
            desk.widget.close()

desk = Desk(favorite="off").show()
row = desk.widget.rows[0]
desk.favorite = "on"
desk.tell()
desk.widget._advance(60)
desk.widget.hide()
check("hidden in the middle of a change: the change and its picture are gone", row._change is None)
desk.widget.show()
app.processEvents()
check("shown again: the widget is in its new state",
      row._change is None and not desk.widget._motion.isActive() and desk.image() == Desk(favorite="on").image())
desk.widget.close()

check("the widget keeps toolkit UI imports out of the tracker", "app.ui" not in sys.modules)
from app.ui.kit import icons  # noqa: E402

check("the heart is the kit's", f'd="{glass.HEART}"' in icons._BODIES["heart"]
      and f'd="{glass.HEART}"' in icons._BODIES["heartFull"])
print(f"\n{sum(checks)}/{len(checks)} passed")
raise SystemExit(0 if all(checks) else 1)
