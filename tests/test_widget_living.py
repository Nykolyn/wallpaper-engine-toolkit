"""The widget's living glass: the light that travels in it, when it moves, what a
tick costs in calls, and that words and heart stay readable at every place of it.

Nothing here waits for a clock: `Living` and the timer's own slot are driven by hand.
"""
from __future__ import annotations

import os
import sys
import tempfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
os.environ["WALLPAPER_TOOLKIT_DATA"] = tempfile.mkdtemp(prefix="widget_living_")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QPoint, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolButton, QWidget  # noqa: E402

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


# ---- the picture of the light ---------------------------------------------------------

for family in ("favorite", "plain"):
    strip = glass.tide(family, "strip", 176, 1.0).toImage()
    edge = strip.width() - 1
    steps = [abs(strip.pixelColor(x, 5).red() - strip.pixelColor((x + 1) % strip.width(), 5).red())
             + abs(strip.pixelColor(x, 5).green() - strip.pixelColor((x + 1) % strip.width(), 5).green())
             for x in range(strip.width())]
    check(f"{family}: the strip has no seam where it repeats", steps[edge] <= max(steps[:edge]))
    check(f"{family}: the light is opaque, so only its strength says how much of it shows",
          not glass.tide(family, "strip", 176, 1.0).hasAlphaChannel())
check("the two families are different pictures",
      glass.tide("favorite", "strip", 176, 1.0).toImage() != glass.tide("plain", "strip", 176, 1.0).toImage())
check("a picture is made once", glass.tide("plain", "cone", 144, 1.5) is glass.tide("plain", "cone", 144, 1.5))
for size in range(200, 200 + 3 * glass.KEPT):
    glass.tide("plain", "strip", size, 1.0)
check("and the ones no longer used are let go", glass.tide.cache_info().currsize <= glass.KEPT)

# ---- the clock --------------------------------------------------------------------------

living = glass.Living()
living.settle(True)
start = living.phase
for _ in range(1400):
    living.advance(10, True)
check("a loop is 14 seconds", min(abs(living.phase - start), 1 - abs(living.phase - start)) < 1e-6)
living.advance(3_600_000, True)
check("an hour asleep is one short step, not a jump", living.phase < .02)

phase, steps, spent = living.phase, [], 0
while living.advance(animations.TIDE_TICK, False):
    steps.append((living.phase - phase) % 1)
    phase, spent = living.phase, spent + animations.TIDE_TICK
check("it comes to rest within three seconds", 0 < spent <= 3000 and living.strength == 0)
check("and slows without a jump: each step is no longer than the one before",
      all(b <= a + 1e-9 for a, b in zip(steps, steps[1:])) and steps[0] <= animations.TIDE_TICK / 14000 + 1e-9)
resting = living.phase
check("at rest it does not move", living.advance(83, False) is False and living.phase == resting)
living.advance(83, True)
check("it starts again from where it stopped, slowly", 0 < (living.phase - resting) % 1 < 83 / 14000 / 10)

# ---- the painted glass --------------------------------------------------------------------



def apart(a, b):
    """The largest difference between two pictures, in steps of 255."""
    return max(abs(x - y) for x, y in zip(bytes(a.constBits()), bytes(b.constBits())))


for design in DESIGNS:
    for favorite in ("on", "off"):
        desk = Desk(design, favorite=favorite)
        row = desk.widget.rows[0]
        shots = []
        for at in (0.0, 1.0, .25, .5):
            row.living.phase = at
            shots.append(desk.image())
        check(f"{design} {favorite}: the end of a loop is its beginning ({apart(shots[0], shots[1])})", apart(shots[0], shots[1]) <= 4)
        check(f"{design} {favorite}: and in between the light is elsewhere", min(apart(shots[0], shots[2]), apart(shots[2], shots[3])) > 20)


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

# ---- when the timer runs ----------------------------------------------------------------

desk = Desk().show()
light = desk.widget._light
check("playing with a known timer: it runs, at about 12 a second", light.isActive() and light.interval() == 83)
desk.clocks["Monitor1"].paused = True
desk.tell()
check("paused: it runs on while the light eases to a stop", light.isActive())
for _ in range(40):
    desk.widget._advance(83)
check("and then stops", not light.isActive() and desk.widget.rows[0].living.strength == 0)
resting = desk.widget.rows[0].living.phase
desk.clocks["Monitor1"].paused = False
desk.tell()
check("playing again: it runs again, from the same place",
      light.isActive() and desk.widget.rows[0].living.phase == resting)
desk.widget.hide()
check("hidden: nothing runs", not light.isActive())
desk.tell()
check("nor does a reading start it", not light.isActive())
desk.widget.show()
app.processEvents()
check("shown again: it runs", light.isActive())
for name, change in (("unknown timer", dict(known=False)), ("Wallpaper Engine away", dict(active=False))):
    still = Desk()
    for key, value in change.items():
        setattr(still.clocks["Monitor1"], key, value)
    still.tell()
    still.show()
    check(f"{name}: it never starts", not still.widget._light.isActive()
          and still.widget.rows[0].living.strength == 0)
    still.widget.close()
finished = Desk()
finished.readings[0].seen = 201
finished.tell()
finished.show()
check("finished: it never starts", not finished.widget._light.isActive())
finished.widget.close()
with patch.object(animations, "ENABLED", False):
    still = Desk().show()
    row = still.widget.rows[0]
    check("Windows' animations off: the light is on and stands still",
          not still.widget._light.isActive() and row.living.strength == 1)
    still.favorite = "off"
    still.tell()
    check("and a changed favorite is there at once", row._change is None)
    still.widget.close()
desk.widget.close()

pair = Desk(mode="expanded", monitors=2)
first, second = (row.living.phase for row in pair.widget.rows)
check("two monitors are half a loop apart", abs(abs(first - second) - .5) < 1e-9)
alone = drawing.DesktopWidget(pair.widget.settings, profile_key="Monitor2")
alone.render(pair.readings, pair.clocks, pair.readings[0], monitors=("Monitor1", "Monitor2"))
check("also when each has a widget of its own", alone.rows[0].monitor == "Monitor2"
      and alone.rows[0].living.phase == .5)

# ---- a tick draws pictures only ------------------------------------------------------------

DRAWN = ("drawText", "drawPath", "fillPath", "drawRoundedRect", "drawEllipse", "drawArc")
for design in DESIGNS:
    for mode, monitors in (("compact", 1), ("expanded", 2)):
        desk = Desk(design, mode, 176, monitors)
        desk.widget.show()
        app.processEvents()
        calls = Counter()

        def counted(name, real):
            def call(painter, *args):
                calls[name] += 1
                return real(painter, *args)
            return call

        before = [row.living.phase for row in desk.widget.rows]
        with patch.multiple(QPainter, **{name: counted(name, getattr(QPainter, name)) for name in DRAWN}):
            desk.widget._advance(83)
            desk.widget.repaint()
            app.processEvents()
        check(f"{design} {mode}: a tick moves the light and draws no text and no shape again ({dict(calls)})",
              not calls and before != [row.living.phase for row in desk.widget.rows])
        desk.widget.close()

# ---- nothing outside the lenses ----------------------------------------------------------------

for design in DESIGNS:
    for size in SIZES:
        reach = QPainterPath()
        reach.setFillRule(Qt.WindingFill)
        grow = size * glass.SHADOW * 1.3
        for rect, radius in glass.outlines(design, size):
            reach.addRoundedRect(rect.adjusted(-grow, -grow, grow, grow), radius + grow, radius + grow)
        lens = glass.lens_path(design, size)
        desk = Desk(design, size=size)
        row, clean, edges = desk.widget.rows[0], True, set()
        for at in (0, .3, .7):
            row.living.phase = at
            image = desk.image()
            outside = [(x, y) for x in range(size) for y in range(size)
                       if not lens.intersects(QRectF(x - 1, y - 1, 3, 3))]
            edges.add(tuple(image.pixel(x, y) for x, y in outside))
            clean &= all(image.pixelColor(x, y).alpha() == 0 for x, y in outside
                         if not reach.intersects(QRectF(x, y, 1, 1)))
        check(f"{design} {size}: outside the lenses and their shadow the widget is transparent", clean)
        check(f"{design} {size}: the light never leaves the lenses", len(edges) == 1)

# ---- the fill's edge ------------------------------------------------------------------------------

for favorite in ("on", "off"):
    desk = Desk(favorite=favorite)
    row = desk.widget.rows[0]
    back, front = glass.lenses(144)
    least = 99.0
    for step in range(24):
        row.living.phase = step / 24
        image = desk.over("#808080")
        for rect, share, y in ((back, 88 / 201, back.top() + back.height() * .47),
                               (front, .425, front.bottom() - front.height() * .12)):
            edge = rect.left() + rect.width() * share
            sides = [image.pixelColor(round(edge + d), round(y)) for d in (-3, 3)]
            least = min(least, sides[0].lightnessF() * 100 - sides[1].lightnessF() * 100)
    check(f"{favorite}: the fill is lighter than the rest at every place of the light ({least:.1f} points)",
          least >= 5)

# ---- readable at every place of the light -----------------------------------------------------------

BLACK = QColor(Qt.black)
DESKTOPS = ("#ffffff", "#000000", "#ff2d55", "#808080")
draw_text = drawing._text
lowest = {}


def measure(design, mode, size, favorite, phases=24, change=None):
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
    for step in range(phases):
        row.living.phase = step / phases
        for desktop in DESKTOPS:
            row._ink = drawing.QPixmap()                    # the glass alone, under the words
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
                (words, value), heart = measure(design, mode, 112, favorite, 24 if change is nearly else 6, change)
                check(f"{name} {design} {mode} {favorite}: text {words:.2f} ({value}), heart {heart:.2f}",
                      words >= 4.5 and heart >= 3)
for favorite in ("on", "off"):
    # A playlist finishes under a light still at its full strength.
    with patch.object(glass.Living, "strength", 1.0):
        (words, value), heart = measure("rectangles", "compact", 144, favorite, 24, done)
    check(f"finishing rectangles {favorite}: text {words:.2f} ({value}), heart {heart:.2f}", words >= 4.5 and heart >= 3)
for favorite in ("saving-on", "saving-off", "refused-on", "refused-off"):
    for design in DESIGNS:
        (words, value), heart = measure(design, "compact", 112, favorite, 6)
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
check("added: the light grows from the heart, on the timer at its quick pace",
      row._change is not None and row._change.kind == "add" and desk.widget._light.interval() < 20)
start = desk.image()
desk.widget._advance(200)
middle = desk.image()
desk.widget._advance(190)
check("for 380 ms", row._change is None and desk.widget._light.interval() == 83)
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
check("another wallpaper: a quiet cross-fade", row._change.kind == "quiet")
desk.widget._advance(300)
check("of 400 ms", row._change is not None)
desk.widget._advance(110)
check("and over", row._change is None)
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
    """The light's stopwatch, turned by hand."""

    def __init__(self):
        self.ms = 0

    def start(self):
        self.ms = 0

    def restart(self):
        passed, self.ms = self.ms, 0
        return passed


desk = Desk(favorite="on").show()
clock = desk.widget._light_clock = Clock()
clock.ms = 80                       # most of a slow tick has gone by
desk.favorite = "off"
desk.tell()
clock.ms += 5
desk.widget._light.timeout.emit()
check("a change counts from its own beginning, not from the last slow tick",
      desk.widget.rows[0]._change.ms == 5)
desk.widget.close()

for design in DESIGNS:
    for first, then in (("on", "off"), ("off", "on")):
        for at in (60, 120, 170):
            desk = Desk(design, favorite=then).show()
            desk.widget._light.stop()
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
settled = Desk(favorite="on")
settled.widget.rows[0].living.phase = row.living.phase
check("shown again: the widget is in its new state", row.living.strength == 1 and row._change is None
      and desk.image() == settled.image())
desk.clocks["Monitor1"].paused = True
desk.tell()
desk.widget._advance(83)
desk.widget.hide()
check("and a light that was slowing down is at rest", row.living.strength == 0)
desk.widget.close()

for design in DESIGNS:
    desk = Desk(design, size=176)
    desk.image()
    check(f"{design}: a tick repaints a pixel past the lens, for a scale that is not whole",
          QRectF(desk.widget.rows[0]._glass.area).contains(
              glass.lens_path(design, 176, .5).boundingRect().adjusted(-1, -1, 1, 1)))

desk = Desk(mode="expanded")
button = desk.widget.rows[0].pause_button
for name, look in (("at rest", lambda on: None), ("held", button.setDown), ("off", lambda on: button.setEnabled(not on))):
    look(True)
    ours = button.grab().toImage()
    with patch.object(drawing._PlayerButton, "paintEvent", QToolButton.paintEvent):
        same = apart(ours, button.grab().toImage()) <= 1
    look(False)
    check(f"a prepared player button looks like a painted one, {name}", same)

check("the widget keeps toolkit UI imports out of the tracker", "app.ui" not in sys.modules)
from app.ui.kit import icons  # noqa: E402

check("the heart is the kit's", f'd="{glass.HEART}"' in icons._BODIES["heart"]
      and f'd="{glass.HEART}"' in icons._BODIES["heartFull"])
print(f"\n{sum(checks)}/{len(checks)} passed")
raise SystemExit(0 if all(checks) else 1)
