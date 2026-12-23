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
import time
from pathlib import Path

# Before any app module: the data folder resolves when they are imported.
os.environ["WALLPAPER_TOOLKIT_DATA"] = tempfile.mkdtemp(prefix="wallpaper_batch_split_test_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QEventLoop, QPoint, QPointF, Qt, QTimer    # noqa: E402
from PySide6.QtGui import QAccessible, QWheelEvent                     # noqa: E402
from PySide6.QtTest import QTest                                       # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QPushButton, QVBoxLayout, QWidget  # noqa: E402

app = QApplication(sys.argv)

from app import animations, theme                                      # noqa: E402
from app.engines.rotator.config import Config                          # noqa: E402
from app.engines.rotator.core import split_batch                       # noqa: E402
from app.ui.kit import BatchSplit                                      # noqa: E402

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
        self.pools, self.said, self.saved = dict(POOLS), [], []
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
        if not self.panel.dragging():
            self.saved.append((which, value, unit))
        self.put(**{f"{which}_share": value, f"{which}_unit": unit})

    def put(self, pools=None, **settings) -> None:
        for name, value in settings.items():
            setattr(self.config, name, value)
        self.pools.update(pools or {})
        self.panel.set_split(split_batch(self.config, **self.pools), self.config)

    def row(self, which: str) -> tuple[str, str]:
        return self.panel.outcome(which), self.panel.caption(which)

    def reset(self) -> None:
        self.said.clear()
        self.saved.clear()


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
check("10 % and 10 % of 200", one.row(FAV) == ("= 20", f"4{NB}765 with quota")
      and one.row(MULT) == ("= 20", "295 with quota") and panel.bar.words() == "160 from the rest")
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
      one.row(FAV) == ("= 0", f"4{NB}765 with quota") and one.row(MULT)[0] == "= 0"
      and not panel.warns(FAV) and not panel.warns(MULT)
      and panel.bar.words() == "200 from the rest" and panel.field(FAV).text() == "0")
one.put({"favorites": 12, "multiplied": 0}, favorite_share=10, multiplier_share=10)
check("too few to fill a share", one.row(FAV) == ("= 12", "only 12 left") and panel.warns(FAV)
      and one.row(MULT) == ("= 0", "none with quota") and panel.warns(MULT))
one.put({"favorites": 10, "multiplied": 22, "both": 10}, favorite_share=5)
check("a Multiplier share that depends on which favorites are drawn is a floor, not \"only\"",
      one.row(MULT) == ("≥ 12", "22 with quota") and not panel.warns(MULT)
      and panel.bar.words() == "up to 178 from the rest")
one.put({"available": 1, "favorites": 1, "multiplied": 1, "both": 0}, count=1, favorite_share=10)
check("a batch of 1", one.row(FAV)[0] == "= 1" and one.row(MULT) == ("= 0", "no room left"))
one.put(POOLS, count=200)
panel.set_split(split_batch(one.config, **one.pools), one.config, counted=False)
check("before the folders are counted, the shares as asked and no counts",
      one.row(FAV) == ("= 20", "") and one.row(MULT) == ("= 20", ""))
panel.set_split(split_batch(one.config, **{**POOLS, "favorites": 0}), one.config, problem=True)
check("favorites that cannot be read are not \"none with quota\"",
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
one.reset()
wait(300)
QTest.mousePress(bar, Qt.LeftButton, pos=at(one, 0.3))
check("a press takes the nearer edge there, at once",
      one.said == [(FAV, 30, "percent")] and bar.drawn()[0] == 0.3 and panel.dragging())
QTest.mouseMove(bar, at(one, 0.42))
check("the edge is under the pointer with no delay", bar.drawn()[0] == 0.42)
QTest.mouseMove(bar, at(one, 0.5))
check("and nothing is to be saved yet", one.saved == [])
QTest.mouseRelease(bar, Qt.LeftButton, pos=at(one, 0.5))
check("letting go says it once more, to save", one.saved == [(FAV, 50, "percent")]
      and not panel.dragging())
QTest.mousePress(bar, Qt.LeftButton, pos=at(one, 0.95))
QTest.mouseMove(bar, at(one, 0.2))
QTest.mouseRelease(bar, Qt.LeftButton, pos=at(one, 0.2))
check("the Multiplier's edge stops at the favorites", one.config.multiplier_share == 50
      and bar.edges() == (0.5, 0.5))
QTest.mousePress(bar, Qt.LeftButton, pos=at(one, 0.4))
QTest.mouseMove(bar, QPoint(-500, 5))
QTest.mouseRelease(bar, Qt.LeftButton, pos=QPoint(-500, 5))
check("with both in one place, the side it is pressed on decides; and it ends at 0",
      one.config.favorite_share == 0 and one.config.multiplier_share == 50)
one.put(favorite_share=10, favorite_unit="number", multiplier_share=10)
one.reset()
QTest.mousePress(bar, Qt.LeftButton, pos=at(one, 0.25))
panel.hide()
check("hidden while an edge is held, it lets go and saves",
      one.saved == [(FAV, 50, "number")] and not panel.dragging())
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
      [value for _, value, _ in one.said] == [11, 21, 20, 10, 100, 0] and one.said == one.saved)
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
inside.set_split(split_batch(one.config, **POOLS), one.config)
question.show()
for widget in (inside.field(FAV), inside.unit(FAV), inside.edge(FAV)):
    widget.setFocus()
    QTest.keyClick(widget, Qt.Key_Return)
check("Enter in it does not press a dialog's default button", question.isVisible())
question.close()

print("-- the glide --")


def glide(owner: Owner, **settings) -> list[float]:
    """The favorites' edge as drawn, at once, about 60 ms on and 300 ms on."""
    owner.put(**settings)
    seen = [owner.panel.bar.drawn()[0]]
    for ms in (60, 240):
        wait(ms)
        seen.append(owner.panel.bar.drawn()[0])
    return seen


two = Owner(favorite_share=10, multiplier_share=10)
check("the first split is there at once", two.panel.bar.drawn() == (0.1, 0.9))
start, way, end = glide(two, favorite_share=50)
check(f"10 to 50 is part-way after 60 ms and there after 300 ({way:.2f})",
      start == 0.1 and 0.1 < way < 0.5 and end == 0.5)
check("the numbers do not wait for it", two.panel.outcome(FAV) == "= 100")
two.put(favorite_share=10)
wait(40)
before = two.panel.bar.drawn()[0]
two.put(favorite_share=30)
check(f"a change on the way starts from the drawn place ({before:.2f})",
      0.1 < before < 0.5 and two.panel.bar.drawn()[0] == before)
two.put()
two.put(count=200)
wait(300)
check("and ends where it should", two.panel.bar.drawn()[0] == 0.3)
two.put(favorite_share=90)
wait(30)
QTest.mousePress(two.panel.bar, Qt.LeftButton, pos=at(two, 0.2))
check("an edge taken during a glide is under the pointer at once",
      two.panel.bar.drawn()[0] == two.panel.bar.edges()[0]
      and not two.panel.bar.gliding())
QTest.mouseRelease(two.panel.bar, Qt.LeftButton, pos=at(two, 0.2))
painted: list = []
real_paint = type(two.panel.bar).paintEvent
two.panel.bar.paintEvent = lambda event: painted.append(1) or real_paint(two.panel.bar, event)
two.put(favorite_share=5, multiplier_share=5)
wait(300)
check(f"it is drawn in several steps ({len(painted)})", len(painted) >= 4)
two.panel.hide()
two.put(favorite_share=60)
check("hidden, it does not glide", two.panel.bar.drawn()[0] == 0.6)
two.panel.show()
animations.ENABLED = False
two.put(favorite_share=20)
check("nor with motion off", two.panel.bar.drawn()[0] == 0.2)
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
started = time.perf_counter()
for n in range(100):
    big.put(favorite_share=n)
check(f"a step of a drag costs {(time.perf_counter() - started) * 10:.2f} ms (under 5)",
      time.perf_counter() - started < 0.5)

print(f"\n{'PASSED' if all(results) else 'FAILED'} {sum(results)}/{len(results)}")
sys.exit(0 if all(results) else 1)
