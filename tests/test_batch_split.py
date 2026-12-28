"""The split of a batch: two edges to drag, two fields, and what they come to.

Run it directly (needs Qt, but no windows on screen):

    .venv\\Scripts\\python.exe tests\\test_batch_split.py

A BatchSplit shows what it is given and says what was asked for; here a small
owner stands in for the Rotator's page and gives the new split back at once.
The glide is watched over real time.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# Before any app module: the data folder resolves when they are imported.
os.environ["WALLPAPER_TOOLKIT_DATA"] = tempfile.mkdtemp(prefix="wallpaper_batch_split_test_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Offscreen Qt has no fonts of its own, and what fits is part of what is tested.
os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QEventLoop, QPoint, QPointF, Qt, QTimer    # noqa: E402
from PySide6.QtGui import QAccessible, QWheelEvent                     # noqa: E402
from PySide6.QtTest import QTest                                       # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QPushButton, QVBoxLayout, QWidget  # noqa: E402

app = QApplication(sys.argv)

from app import animations, theme                                      # noqa: E402
from app.engines.rotator.config import Config                          # noqa: E402
from app.engines.rotator.core import Tally, split_batch                       # noqa: E402
from app.ui.kit import BatchSplit                                      # noqa: E402
from tallies import tally_of                                           # noqa: E402

theme.apply(app)
animations.ENABLED = True
results: list[bool] = []
FAV, MULT = "favorite", "multiplier"
POOLS = {"available": 38012, "favorites": 4765, "multiplied": 295, "both": 0}


def check(label: str, condition: bool) -> None:
    results.append(bool(condition))
    print(("PASS " if condition else "FAIL ") + label)


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


class Owner(QWidget):
    """What the Rotator's page does with a BatchSplit, without the page."""

    def __init__(self, width: int = 302, **settings):
        super().__init__()
        self.config = Config(count=200)
        self.pools, self.said = dict(POOLS), []
        self.panel = BatchSplit()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.panel)
        self.panel.share_changed.connect(self.take)
        self.setGeometry(400, 400, width, 140)
        self.put(**settings)
        self.show()
        wait(30)

    def take(self, which: str, value: int, unit: str) -> None:
        self.said.append((which, value, unit))
        self.put(**{f"{which}_share": value, f"{which}_unit": unit})

    def put(self, pools=None, **settings) -> None:
        for name, value in settings.items():
            setattr(self.config, name, value)
        self.pools.update(pools or {})
        self.panel.set_split(split_batch(self.config, tally_of(**self.pools)), self.config)

    def row(self, which: str) -> tuple[str, str]:
        return self.panel.outcome(which), self.panel.caption(which)

    def reset(self) -> None:
        self.said.clear()


def typed(owner: Owner, which: str, text: str) -> None:
    field = owner.panel.field(which)
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, text)


def at(owner: Owner, share: float) -> QPoint:
    bar = owner.panel.bar
    return QPoint(round(bar.x_of(share)), bar.height() // 2)


NB = "\u00a0"
print("-- what it shows --")
one = Owner()
panel = one.panel
check("10 % and 10 % of 200", one.row(FAV) == ("= 20", "")
      and one.row(MULT) == ("= 20", "") and panel.bar.words() == "160 from the rest")
check("nothing is said by showing it", one.said == [])
check("the edges stand at 10 % and 90 %", panel.bar.edges() == (0.1, 0.9))
one.put(count=50)
check("the batch from 200 to 50 gives 5, 5 and 40", panel.outcome(FAV) == "= 5"
      and panel.outcome(MULT) == "= 5" and panel.bar.words() == "40 from the rest")
one.put(count=200, favorite_share=70, multiplier_share=50)
check("70 % and 50 %: favorites first, and room for 60 only",
      one.row(FAV)[0] == "= 140" and one.row(MULT) == ("= 60", "room for 60 only")
      and panel.warns(MULT) and not panel.warns(FAV) and panel.bar.words() == "")
one.put(favorite_share=100)
check("no room left at all", one.row(MULT) == ("= 0", "no room left"))
one.put(multiplier_share=100)
check("100 % and 100 %", one.row(FAV)[0] == "= 200" and one.row(MULT)[0] == "= 0")
one.put(favorite_share=0, multiplier_share=0)
check("0 and 0 reserve nothing, and are no warning",
      one.row(FAV) == ("= 0", "") and one.row(MULT)[0] == "= 0"
      and not panel.warns(FAV) and not panel.warns(MULT)
      and panel.bar.words() == "200 from the rest" and panel.field(FAV).text() == "0")
one.put({"favorites": 12, "multiplied": 0}, favorite_share=10, multiplier_share=10)
check("too few to fill a share", one.row(FAV) == ("= 12", "only 12 in reserve") and panel.warns(FAV)
      and one.row(MULT) == ("= 0", "no Remaining left") and panel.warns(MULT))
one.put({"favorites": 10, "multiplied": 22, "both": 10}, favorite_share=5)
check("a Multiplier share that depends on which favorites are drawn is a floor, not \"only\"",
      one.row(MULT) == ("≥ 12", "") and not panel.warns(MULT)
      and panel.bar.words() == "up to 178 from the rest")
one.put({"available": 1, "favorites": 1, "multiplied": 1, "both": 1}, count=1, favorite_share=10)
check("a batch of 1", one.row(FAV)[0] == "= 1" and one.row(MULT) == ("= 0", "no room left"))
one.put({"available": 30, "favorites": 9, "multiplied": 4, "both": 0}, count=200)
check("a short batch: the shares are of the 200 asked for, not of the 30 there are",
      one.row(FAV) == ("= 9", "only 9 in reserve") and one.row(MULT) == ("= 4", "only 4 left")
      and panel.bar.words() == "17 from the rest" and panel.bar.edges()[0] == 0.1)
short = Tally({(False, "not", False): 50, (False, "not", True): 10, (True, "not", True): 5,
               (True, "partly", False): 20, (True, "partly", True): 5, (False, "used", True): 4000}, 0, 0)
one.panel.set_split(split_batch(one.config, short), one.config)
check(f"a short batch whose size depends on the draw is a range ({panel.bar.words()})",
      panel.bar.words() == "50–55 from the rest")
one.reset()
panel._turn(FAV, "number")
check("and turned into a number, 10 % is 20 of them", one.said == [(FAV, 20, "number")])
one.put(POOLS, count=200, favorite_share=10, favorite_unit="percent")
panel.set_split(split_batch(one.config, tally_of(**one.pools)), one.config, counted=False)
check("before the folders are counted, the shares as asked and no counts",
      one.row(FAV) == ("= 20", "") and one.row(MULT) == ("= 20", "") and panel.bar.words() == "")
panel.set_split(split_batch(one.config, tally_of(**{**POOLS, "favorites": 0})), one.config, problem=True)
check("favorites that cannot be read are not \"none in reserve\"",
      one.row(FAV) == ("= 0", "cannot be read") and panel.warns(FAV))
one.put()

print("-- typing --")
one.reset()
typed(one, FAV, "25")
check("each step of the typing is a share",
      one.said == [(FAV, 2, "percent"), (FAV, 25, "percent")] and panel.outcome(FAV) == "= 50")
typed(one, FAV, "150")
check("above the limit it is held to it, in the field too",
      one.said[-1] == (FAV, 100, "percent") and panel.field(FAV).text() == "100")
typed(one, FAV, "30")
one.reset()
panel.field(FAV).selectAll()
QTest.keyClick(panel.field(FAV), Qt.Key_Backspace)
one.put(count=201)
check("an empty field is not 0, and is not filled in again meanwhile",
      one.said == [] and panel.field(FAV).text() == "" and panel.outcome(FAV) == "= 61")
panel.field(MULT).setFocus()
check("until it is left", one.said == [(FAV, 0, "percent")] and panel.field(FAV).text() == "0")
one.put(count=200, favorite_share=10)
one.reset()
panel.field(MULT).setFocus()
QTest.keyClick(panel.field(MULT), Qt.Key_Up)
QTest.keyClick(panel.field(MULT), Qt.Key_PageUp)
check("the arrow and Page keys step it", one.said == [(MULT, 11, "percent"), (MULT, 21, "percent")])
one.put(multiplier_share=10)
one.reset()
wheel = QWheelEvent(QPointF(5, 5), panel.field(FAV).mapToGlobal(QPointF(5, 5)), QPoint(), QPoint(0, 120),
                    Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
app.sendEvent(panel.field(FAV), wheel)
check("the wheel over a field scrolls the panel and changes no share", one.said == [])

for odd in ("-", "+", "a", "%", ".", ","):
    typed(one, FAV, odd)
check("only digits can be typed", panel.field(FAV).text() == "10" and one.said == [])

print("-- the unit --")
one.reset()
panel.unit(FAV).set_current_index(1)
check("10 % of 200 becomes 20 wallpapers", one.said == [(FAV, 20, "number")]
      and panel.field(FAV).text() == "20" and panel.outcome(FAV) == "= 20")
panel.unit(FAV).set_current_index(0)
check("and 10 % again", one.said[-1] == (FAV, 10, "percent") and panel.outcome(FAV) == "= 20")
one.put(favorite_share=61, favorite_unit="number")
panel.unit(FAV).set_current_index(0)
check("a number that is no whole percent takes the next above", panel.outcome(FAV) == "= 62"
      and one.config.favorite_share == 31)
one.put(count=1000, favorite_share=1, favorite_unit="number")
panel.unit(FAV).set_current_index(0)
check("and never turns into 0", one.config.favorite_share == 1)
one.put(count=200, favorite_share=500, favorite_unit="number")
check("a number saved for a larger batch is shown as it is",
      panel.field(FAV).text() == "500" and panel.outcome(FAV) == "= 200")
typed(one, FAV, "999")
check("a typed one is held to the batch", one.config.favorite_share <= 500
      and panel.outcome(FAV) == "= 200")
one.put(favorite_share=10, favorite_unit="percent")

print("-- the pointer --")
bar = panel.bar


def there(owner: Owner) -> None:
    """The glide at its end, without waiting for it."""
    if owner.panel.bar.gliding():
        owner.panel.bar._glide.setCurrentTime(animations.SLOW)


def near(drawn: float, share: float) -> bool:
    """Within the pixel a pointer is on."""
    return abs(drawn - share) <= 1 / bar.width()


def press(owner: Owner, x) -> None:
    x = x if isinstance(x, QPoint) else at(owner, x)
    QTest.mousePress(owner.panel.bar, Qt.LeftButton, pos=x)


def move(owner: Owner, x) -> None:
    QTest.mouseMove(owner.panel.bar, x if isinstance(x, QPoint) else at(owner, x))


def release(owner: Owner, x) -> None:
    x = x if isinstance(x, QPoint) else at(owner, x)
    QTest.mouseRelease(owner.panel.bar, Qt.LeftButton, pos=x)


one.reset()
there(one)
press(one, 0.3)
check("a press beside the edges takes the nearer one there, at once",
      one.said == [(FAV, 30, "percent")] and near(bar.drawn()[0], 0.3) and panel.dragging())
move(one, 0.42)
check("the edge is under the pointer with no delay", near(bar.drawn()[0], 0.42) and not bar.gliding())
move(one, 0.5)
release(one, 0.5)
check("let go, it stays there", one.said[-1] == (FAV, 50, "percent") and not panel.dragging()
      and bar.edges()[0] == 0.5)
there(one)
press(one, 0.95)
move(one, 0.2)
check("the Multiplier's edge keeps under the pointer where there is no room for more",
      near(bar.drawn()[1], 0.2) and one.config.multiplier_share == 50)
release(one, 0.2)
check("and eases back to the favorites when it is let go", bar.gliding() and bar.edges() == (0.5, 0.5))
there(one)
check("it is there", bar.drawn() == (0.5, 0.5))
press(one, 0.4)
move(one, QPoint(-500, 5))
release(one, QPoint(-500, 5))
check("with both in one place, the side it is pressed on decides; and it ends at 0",
      one.config.favorite_share == 0 and one.config.multiplier_share == 50)

for pools, why in (({"favorites": 5}, "too few favorites"), ({"favorites": 0}, "none readable")):
    one.put({**POOLS, **pools}, favorite_share=10, multiplier_share=10)
    there(one)
    press(one, 0.3)
    move(one, 0.97)
    check(f"{why}: the favorites' edge is under the pointer past the Multiplier's too",
          near(bar.drawn()[0], 0.97) and bar.edges()[0] == 0.9)
    release(one, 0.97)
    there(one)
    check("and goes back to what is possible", bar.drawn()[0] == 0.9)

one.put(POOLS, favorite_share=10, multiplier_share=90)
there(one)
one.reset()
for off in (-3, 0, 3):              # both edges are here, the Multiplier's asked for more
    press(one, at(one, 0.1) + QPoint(off, 0))
    move(one, at(one, 0.1) + QPoint(off, 0))
    release(one, at(one, 0.1) + QPoint(off, 0))
one.put(multiplier_share=10)
there(one)
for off in (-3, 0, 3):
    press(one, at(one, 0.9) + QPoint(off, 0))
    release(one, at(one, 0.9) + QPoint(off, 0))
check("a click on an edge changes nothing, wherever on it", one.said == [])
press(one, at(one, 0.1) + QPoint(3, 0))
move(one, at(one, 0.3) + QPoint(3, 0))
check("dragged from there, it keeps its place under the pointer", near(bar.drawn()[0], 0.3)
      and one.said[-1] == (FAV, 30, "percent"))
release(one, at(one, 0.3) + QPoint(3, 0))
one.put(favorite_share=100, multiplier_share=0)
there(one)
press(one, at(one, 1.0) + QPoint(2, 0))
move(one, at(one, 0.6) + QPoint(2, 0))
release(one, at(one, 0.6) + QPoint(2, 0))
check("all favorites: the edge at the end can be taken back", one.config.favorite_share == 60)

one.put(favorite_share=30, multiplier_share=10)
there(one)
panel.field(FAV).setFocus()
panel.field(FAV).selectAll()
QTest.keyClick(panel.field(FAV), Qt.Key_Backspace)
dragging: list = []
panel.share_changed.connect(lambda which, *_: dragging.append((which, panel.dragging())))
press(one, 0.9)
release(one, 0.9)
check("a field left empty for the other edge is 0, and was not part of the drag",
      one.config.favorite_share == 0 and dragging == [(FAV, False)])

one.put(favorite_share=10, favorite_unit="number", multiplier_share=10)
there(one)
press(one, 0.25)
panel.hide()
check("hidden while an edge is held, it lets go", not panel.dragging() and not bar.gliding()
      and one.config.favorite_share == 50)
panel.show()
QTest.mousePress(bar, Qt.RightButton, pos=at(one, 0.6))
check("only the left button takes an edge", not panel.dragging())
QTest.mouseRelease(bar, Qt.RightButton, pos=at(one, 0.6))

print("-- the keyboard --")
one.put(favorite_share=10, favorite_unit="percent")
one.reset()
edge = panel.edge(FAV)
edge.setFocus(Qt.TabFocusReason)
for key in (Qt.Key_Right, Qt.Key_PageUp, Qt.Key_Left, Qt.Key_PageDown, Qt.Key_End, Qt.Key_Home):
    QTest.keyClick(edge, key)
check("the favorites' edge: arrows 1, Page 10, End and Home",
      [value for _, value, _ in one.said] == [11, 21, 20, 10, 100, 0])
one.put(favorite_share=40, multiplier_share=10)
one.reset()
edge = panel.edge(MULT)
edge.setFocus(Qt.TabFocusReason)
for key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_End, Qt.Key_End):
    QTest.keyClick(edge, key)
check("the Multiplier's goes the way the arrow points, and no further than its room",
      [value for _, value, _ in one.said] == [11, 10, 11, 10, 20, 60])
one.put(multiplier_share=90)
one.reset()
QTest.keyClick(edge, Qt.Key_Left)
check("asked for more than its room, it cannot go further", one.said == [])
QTest.keyClick(edge, Qt.Key_Right)
check("and goes back from where it is", one.said == [(MULT, 59, "percent")])
spoken = QAccessible.queryAccessibleInterface(edge)
value = spoken.valueInterface()
check("a screen reader hears its name, value and range",
      spoken.role() == QAccessible.Slider
      and "With a Multiplier" in spoken.text(QAccessible.Name)
      and "percent" in spoken.text(QAccessible.Name)
      and (value.currentValue(), value.minimumValue(), value.maximumValue()) == (59, 0, 100))
one.reset()
value.setCurrentValue(33)
check("a value it sets changes the share", one.said == [(MULT, 33, "percent")])
value.setCurrentValue(95)
check("no further than there is room, and the slider says so",
      one.config.multiplier_share == 60 and edge.value() == 60)
one.reset()
value.setCurrentValue(80)
check("nor where it is there already", one.said == [] and edge.value() == 60)
check("and of the fields and units", panel.field(FAV).accessibleName() == "Favorites: how many"
      and panel.unit(MULT).accessibleName() == "With a Multiplier: unit"
      and "room" not in panel.field(FAV).accessibleDescription())

question = QDialog()
go = QPushButton("Start run")
go.setDefault(True)
go.clicked.connect(question.accept)
inside = BatchSplit()
column = QVBoxLayout(question)
column.addWidget(inside)
column.addWidget(go)
inside.set_split(split_batch(one.config, tally_of(**POOLS)), one.config)
question.show()
for widget in (inside.field(FAV), inside.unit(FAV), inside.edge(FAV)):
    widget.setFocus()
    QTest.keyClick(widget, Qt.Key_Return)
check("Enter in it does not press a dialog's default button", question.isVisible())
question.close()

print("-- the glide --")


two = Owner(favorite_share=10, multiplier_share=10)
glide = two.panel.bar._glide
check("the first split is there at once", two.panel.bar.drawn() == (0.1, 0.9))
two.put(favorite_share=50)
start = two.panel.bar.drawn()[0]
glide.setCurrentTime(60)
way = two.panel.bar.drawn()[0]
glide.setCurrentTime(animations.SLOW)
check(f"10 to 50 begins at 10, is part-way after 60 ms ({way:.2f}) and there after 220",
      start == 0.1 and 0.1 < way < 0.5 and two.panel.bar.drawn()[0] == 0.5
      and glide.duration() == animations.SLOW == 220 and glide.easingCurve() == animations.ease())
check("the numbers do not wait for it", two.panel.outcome(FAV) == "= 100")
two.put(favorite_share=10)
glide.setCurrentTime(40)
before = two.panel.bar.drawn()[0]
two.put(favorite_share=30)
check(f"a change on the way starts from the drawn place ({before:.2f})",
      0.1 < before < 0.5 and two.panel.bar.drawn()[0] == before)
glide.setCurrentTime(60)
before = two.panel.bar.drawn()[0]
two.put()
check("the same split again does not disturb it",
      two.panel.bar.gliding() and two.panel.bar.drawn()[0] == before)
there(two)
check("and it ends where it should", two.panel.bar.drawn()[0] == 0.3)
two.put(favorite_share=80)
glide.setCurrentTime(40)
press(two, 0.1)
check("an edge taken during a glide is under the pointer at once",
      near(two.panel.bar.drawn()[0], 0.1) and not two.panel.bar.gliding())
release(two, 0.1)
two.put(favorite_share=60)
glide.setCurrentTime(40)
on_the_way = two.panel.bar.drawn()[0]
press(two, on_the_way)
release(two, on_the_way)
check("a click on an edge on its way changes nothing, and it goes on",
      two.config.favorite_share == 60 and two.panel.bar.gliding())
app.processEvents()         # what the change itself repainted
painted: list = []
others: list = []
real_paint = type(two.panel.bar).paintEvent
two.panel.bar.paintEvent = lambda event: painted.append(1) or real_paint(two.panel.bar, event)
two.panel._rows[MULT].paintEvent = lambda event: others.append(1)
for ms in (80, 120, 160):
    glide.setCurrentTime(ms)
    two.panel.bar.repaint()
check(f"a step of the glide repaints the bar and no row ({len(painted)}, {len(others)})",
      len(painted) >= 3 and others == [])
two.panel.hide()
two.put(favorite_share=50)
check("hidden, it does not glide", two.panel.bar.drawn()[0] == 0.5)
two.panel.show()
animations.ENABLED = False
two.put(favorite_share=20)
check("nor with motion off", two.panel.bar.drawn()[0] == 0.2)
press(two, 0.95)
move(two, 0.1)
release(two, 0.1)
check("nor when an edge goes back", two.panel.bar.drawn() == (0.2, 0.2))
animations.ENABLED = True

print("-- looks --")
check("the words on the two ends are legible, and the edges stand out",
      all(theme.contrast(theme.color("text.onAccent"), theme.color(part)) >= 4.5
          for part in ("favorite.light", "accent.hover"))
      and all(theme.contrast(theme.color("text.hi"), theme.composite("surface.raised", ground)) >= 4.5
              for ground in (theme.panel_ground(), theme.color("bg.solid")))
      and theme.contrast(theme.color("favorite.light"), theme.panel_ground()) >= 3
      and theme.contrast(theme.color("accent.hover"), theme.panel_ground()) >= 3)
big = Owner(count=100_000, favorite_unit="number", favorite_share=100_000)
field = big.panel.field(FAV)
check("a batch of 100 000 fits its field and the panel",
      field.fontMetrics().horizontalAdvance(field.text()) + 10 <= field.width()
      and big.panel.minimumSizeHint().width() <= 302)
# The part that draws the digits, not only the box: Qt 6.12 made it 1 px wide.
small = Owner(favorite_unit="number", favorite_share=5, multiplier_unit="number", multiplier_share=5)
check("the digits have room inside the field, and it has no arrows",
      all(f.lineEdit().width() >= f.fontMetrics().horizontalAdvance(f.text()) + 4
          and f.lineEdit().geometry().center().x() in range(f.width() // 2 - 2, f.width() // 2 + 3)
          for f in (big.panel.field(FAV), small.panel.field(FAV), small.panel.field(MULT))))

print(f"\n{'PASSED' if all(results) else 'FAILED'} {sum(results)}/{len(results)}")
sys.exit(0 if all(results) else 1)
