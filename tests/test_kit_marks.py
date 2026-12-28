"""The favorite mark: MarkCell in a Table, the same mark on a ThumbGrid's cards.

Run it directly (needs Qt, but no windows on screen):

    .venv\\Scripts\\python.exe tests\\test_kit_marks.py

What must hold: every state has a shape of its own, colour aside; a press on
the heart is a press on the heart and never on the row; adding and removing
play for a moment, over the mark's cell alone, on a timer that then stops, and
not at all with motion off; sorting by the mark keeps the order the rows had
and gives way to a column's title. And the other mark of a row, how far a
wallpaper is through the cycle (`state_pixmap`): a shape for each state too,
and few pictures for the many shares.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import (                                                   # noqa: E402
    QElapsedTimer, QEvent, QEventLoop, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer,
)
from PySide6.QtGui import QColor, QHelpEvent, QImage, QPainter, QPixmap        # noqa: E402
from PySide6.QtTest import QTest                                               # noqa: E402
from PySide6.QtWidgets import QApplication, QToolTip, QVBoxLayout, QWidget     # noqa: E402

app = QApplication(sys.argv)

from app import animations, theme                                              # noqa: E402

theme.apply(app)
animations.ENABLED = True

from app.ui.kit import Cell, Column, Group, MarkCell, Table, TableModel, ThumbGrid  # noqa: E402
from app.ui.kit import marks                                                   # noqa: E402

results: list[bool] = []


def check(label: str, condition: bool) -> None:
    results.append(bool(condition))
    print(("PASS " if condition else "FAIL ") + label)


def raises(fn, error=Exception) -> bool:
    try:
        fn()
    except error:
        return True
    return False


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_for(condition, ms: int = 3000) -> bool:
    clock = QElapsedTimer()
    clock.start()
    while clock.elapsed() < ms:
        if condition():
            return True
        wait(10)
    return condition()


def shape(image: QImage) -> bytes:
    """What a picture draws, whatever its colours: each pixel's coverage."""
    return bytes(image.convertToFormat(QImage.Format_Alpha8).constBits())


def grab(widget, rect: QRect | None = None) -> QImage:
    return (widget.grab(rect) if rect is not None else widget.grab()).toImage()


STATES = ("off", "on", "unknown", "saving-on", "saving-off", "refused-on", "refused-off")

print("-- the pictures --")
check("the states are the service's", set(STATES) <= set(marks.STATES))
for dpr in (1.0, 1.5):
    looks = {state: shape(marks.mark_pixmap(state, "default", dpr).toImage()) for state in STATES}
    check(f"every state has a shape of its own with colour taken away, at {dpr:g}x",
          len(set(looks.values())) == len(STATES))
check("a mark is 28 px, and drawn once",
      marks.mark_pixmap("on", "default", 1.5).deviceIndependentSize().width() == 28
      and marks.mark_pixmap("on", "default", 1.5) is marks.mark_pixmap("on", "default", 1.5))
check("hover and a press show on it, but not on one that takes no click",
      len({shape(marks.mark_pixmap("off", look, 1.0).toImage())
           for look in ("default", "hover", "pressed")}) == 3
      and shape(marks.mark_pixmap("unknown", "hover", 1.0).toImage())
      == shape(marks.mark_pixmap("unknown", "default", 1.0).toImage()))
check("an unknown state is refused at once", raises(lambda: MarkCell("x", mark="maybe"), ValueError))
for how in ("add", "remove", "refused"):
    frames = marks.frames(how, 28, 1.5)
    check(f"{how} has its frames ready, made once",
          len(frames) >= 8 and marks.frames(how, 28, 1.5) is frames
          and len({f.cacheKey() for f in frames}) == len(frames)
          and all(not f.isNull() and f.devicePixelRatio() == 1.5 for f in frames))


class Host(QWidget):
    """Away from the offscreen pointer at (0, 0), which would hover a row."""

    def __init__(self, width: int, height: int):
        super().__init__()
        self.move(400, 300)
        self.resize(width, height)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)

    def paintEvent(self, event) -> None:
        QPainter(self).fillRect(self.rect(), theme.color("bg.solid"))


class Rows(TableModel):
    def cell(self, item, column):
        if column == 0:
            return MarkCell(item["name"], mark=item["mark"], icon=item.get("icon"),
                            sub=item.get("sub", ""), mark_tip=item.get("tip", ""))
        return str(item["size"])

    def mark_key(self, item):
        mark = item["mark"]
        return None if mark == "unknown" else mark.endswith("on")

    def sort_key(self, item, column):
        return item["name"] if column == 0 else item["size"]

    def thumb_source(self, item):
        return item.get("folder")

    def row_dimmed(self, item):
        return item.get("dim", False)


COLUMNS = [Column("Wallpaper", None, thumb="rowxs", mark=True), Column("Size", 90, "right")]


def rows(*states) -> list[dict]:
    return [{"name": f"Harbour {i}", "mark": s, "size": (7 * i) % 5} for i, s in enumerate(states)]


class Clicks:
    """Everything a view says about clicks."""

    def __init__(self, view):
        self.said: list = []
        for name in ("clicked", "pressed", "doubleClicked", "activated"):
            getattr(view, name).connect(lambda index, n=name: self.said.append((n, index.row())))
        for name in ("action_clicked", "mark_clicked", "button_clicked", "item_clicked"):
            if hasattr(view, name):
                getattr(view, name).connect(lambda *a, n=name: self.said.append((n, *a)))

    def take(self) -> list:
        said, self.said = self.said, []
        return said


def double_click(widget, pos: QPoint) -> None:
    """Both presses of it, each with its release, as Windows sends them."""
    QTest.mouseClick(widget, Qt.LeftButton, pos=pos)
    QTest.mouseDClick(widget, Qt.LeftButton, pos=pos)
    QTest.mouseRelease(widget, Qt.LeftButton, pos=pos)


class Repaints(QObject):
    def __init__(self, viewport):
        super().__init__(viewport)
        self.areas: list[QRect] = []
        viewport.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Paint:
            self.areas.append(event.rect())
        return False


host = Host(620, 520)
model = Rows(COLUMNS, rows("off", "on", "unknown", "off", "on"))
host.column.addWidget(table := Table())
table.setModel(model)
host.show()
host.activateWindow()
app.processEvents()
view = table.viewport()


def mark_at(row: int) -> QPoint:
    """The middle of a row's mark: after the thumb, before the words."""
    side = theme.THUMB["rowxs"][0]
    x = table.column_spans()[0][0] + side + theme.MARK_GAP[0] + theme.MARK / 2
    return QPoint(round(x), table.rowViewportPosition(row) + table.rowHeight(row) // 2)


print("-- a click --")
clicks = Clicks(table)
QTest.mouseClick(view, Qt.LeftButton, pos=mark_at(1))
check("a click on the mark says favorite, and nothing of the row",
      clicks.take() == [("action_clicked", 1, 0, "favorite")] and not table.selected_items())
for dx in (-13, 13):
    QTest.mouseClick(view, Qt.LeftButton, pos=mark_at(0) + QPoint(dx, dx))
check("all 28 px of it take the click", len(clicks.take()) == 2)
QTest.mouseClick(view, Qt.LeftButton, pos=mark_at(1) + QPoint(20, 0))
said = clicks.take()
check("a click beside it is the row's", ("clicked", 1) in said
      and not any(s[0] == "action_clicked" for s in said))
QTest.mousePress(view, Qt.LeftButton, pos=mark_at(0))
check("it acts on release", clicks.take() == [])
QTest.mouseRelease(view, Qt.LeftButton, pos=mark_at(0) + QPoint(60, 0))
check("a release elsewhere is no click", clicks.take() == [])
double_click(view, mark_at(3))
check("a double-click presses it twice and does not activate the row",
      clicks.take() == [("action_clicked", 3, 0, "favorite")] * 2)
chosen = table.selected_items()
double_click(view, mark_at(2))
check("an unknown mark takes no click, and hands none to the row",
      clicks.take() == [] and table.selected_items() == chosen)
QTest.mouseMove(view, mark_at(0))
check("the hand shows over a mark", view.cursor().shape() == Qt.PointingHandCursor)
QTest.mouseMove(view, mark_at(2))
check("but not over an unknown one", view.cursor().shape() == Qt.ArrowCursor)


def tip_at(widget, pos) -> str:
    QToolTip.hideText()
    app.sendEvent(widget, QHelpEvent(QEvent.ToolTip, pos, widget.mapToGlobal(pos)))
    return QToolTip.text()


model.items()[3]["tip"] = "Kept by the Toolkit"
check("the tool tip says what a click does, or the page's own words",
      [tip_at(view, mark_at(r)) for r in (0, 1, 3)]
      == ["Add to favorites", "Remove from favorites", "Kept by the Toolkit"]
      and "not known" in tip_at(view, mark_at(2)).lower())
check("and what became of a change", marks.tip("saving-on") == marks.tip("saving-off") == "Saving to Steam…"
      and marks.tip("refused-on") == marks.tip("refused-off")
      == "Steam refused the last change. Click to try again")
QTest.mouseMove(view, mark_at(0))
model.set_rows(model.items())
check("a model reset takes the hand away", view.cursor().shape() == Qt.ArrowCursor)

print("-- Ctrl+D --")
table.setFocus()
table.setCurrentIndex(model.index(1, 0))
clicks.take()
QTest.keyClick(table, Qt.Key_D, Qt.ControlModifier)
check("Ctrl+D presses the current row's mark",
      clicks.take() == [("action_clicked", 1, 0, "favorite")])
table.setCurrentIndex(model.index(2, 0))
clicks.take()
QTest.keyClick(table, Qt.Key_D, Qt.ControlModifier)
check("not an unknown one", clicks.take() == [])

print("-- what it says --")
spoken = [model.data(model.index(r, 0), Qt.AccessibleTextRole) for r in range(3)]
check(f"a screen reader hears which it is {spoken}",
      spoken[0] == "Harbour 0, not a favorite" and spoken[1] == "Harbour 1, favorite"
      and "not known" in spoken[2])
check("the cell's own text stays the name", model.data(model.index(1, 0)) == "Harbour 1")

print("-- the row --")
QTest.mouseMove(view, QPoint(610, 500))
table._hover_to(-1)
table._set_hot_button(None)
table.clearSelection()
table.setCurrentIndex(model.index(-1, -1))
app.processEvents()
tiles = table._delegate.tiles
lit = grab(view)
made = tiles.drawn
model.items()[1]["mark"] = "off"
view.update()
app.processEvents()
dark = grab(view)
check("a tile is drawn again when only the mark changes", tiles.drawn == made + 1 and dark != lit)


def differs(a: QImage, b: QImage, rect: QRect) -> bool:
    return a.copy(rect) != b.copy(rect)


top, tall = table.rowViewportPosition(1), table.rowHeight(1)
second = table.columnViewportPosition(1)
check("a favorite lights its own cell from edge to edge and no other",
      differs(lit, dark, QRect(0, top, 8, tall))
      and not differs(lit, dark, QRect(second, top, view.width() - second, tall))
      and not differs(lit, dark, QRect(0, 0, view.width(), top)))


def left_of_words(image: QImage, row: int) -> int:
    """The first column past the mark with ink of the name in it."""
    y0 = table.rowViewportPosition(row) + 30
    start = mark_at(row).x() + theme.MARK // 2 + 1
    for x in range(start, start + 60):
        if max(image.pixelColor(x, y).alpha() for y in range(y0, y0 + 24)) > 150:
            return x
    return -1


edges = set()
for state in STATES:
    model.items()[1]["mark"] = state
    view.update()
    app.processEvents()
    edges.add(left_of_words(grab(view), 1))
check(f"the words start at one place in every state {edges}", len(edges) == 1 and -1 not in edges)
model.items()[1]["mark"] = "on"
view.update()
app.processEvents()
plain = grab(view)
model.items()[1].update(icon="lock", sub="gone from the playlist")
view.update()
app.processEvents()
check("the lock and the second line draw beside it", grab(view) != plain)
model.items()[1].update(icon=None, sub="")
for change in ("selected", "dimmed", "hovered"):
    pictures = []
    for state in ("off", "on"):
        model.items()[1].update(mark=state, dim=change == "dimmed")
        if change == "selected":
            table.selectRow(1)
        table._hover_to(1 if change == "hovered" else -1)
        view.update()
        app.processEvents()
        pictures.append(grab(view, QRect(mark_at(1).x() + 40, top + 4, 60, tall - 8)))
        table.clearSelection()
    check(f"the wash shows on a {change} row", pictures[0] != pictures[1])
table._hover_to(-1)
model.items()[1]["dim"] = False
frame = QPixmap(72, 72)
frame.fill(Qt.white)
edge = []
for state in ("off", "on"):
    model.items()[1].update(mark=state, folder="made-up")
    table._frame_images["made-up"] = frame      # as a playing GIF leaves it
    view.update()
    app.processEvents()
    edge.append(grab(view).pixelColor(13, top + tall // 2))
check("a favorite's preview keeps its edge while a GIF plays in it", edge[0] != edge[1]
      and edge[1] == theme.color("favorite"))
table._frame_images.clear()

wash = marks.wash_pixmap(400, 64, theme.MARK_WASH, 0, 1.0).toImage()
off_by = []
for x in range(4, 400, 12):
    at = (x + 0.5) / 400
    ideal = 255 * (0.2 - 0.05 * at / 0.45 if at < 0.45 else 0.15 * (1 - at) / 0.55)
    off_by.append(abs(sum(wash.pixelColor(x, y).alpha() for y in range(64)) / 64 - ideal))
check(f"the light has no steps: a column is on average what it should be (off by {max(off_by):.2f})",
      max(off_by) < 0.35)
check("and it is made once for its size",
      marks.wash_pixmap(400, 64, theme.MARK_WASH, 0, 1.0)
      is marks.wash_pixmap(400, 64, theme.MARK_WASH, 0, 1.0))

table._hover_to(0)
model.items()[0]["mark"] = "on"
view.update()
app.processEvents()
as_tile = host.grab().toImage()
table.set_spinning([0])
app.processEvents()
spun = host.grab().toImage()
table.set_spinning([])
table._hover_to(-1)
model.items()[0]["mark"] = "off"
apart = max(abs(a - b) for x in range(0, 500, 7) for a, b in zip(
    as_tile.pixelColor(x, 3).getRgb(), spun.pixelColor(x, 3).getRgb()))
check(f"a lit row drawn straight on the view keeps what lies under it (off by {apart})", apart <= 3)

print("-- motion --")
model.set_rows(rows("off", "on", "unknown", "off", "on"))
app.processEvents()
still = grab(view)
table._settle.stop()
watch = Repaints(view)
player = table._marks
model.items()[0]["mark"] = "on"
table.play_mark(0, "add")
check("adding starts the timer", player.running)
wait(120)
half = grab(view)
check("half-way, the row is neither what it was nor what it will be", half != still)
seen_running = player.running
check("the timer stops by itself", seen_running and wait_for(lambda: not player.running, 1500))
app.processEvents()
cell = QRect(0, 0, second, table.rowHeight(0))
watch.areas = [a for a in watch.areas if a != view.rect()]      # the grabs above
check(f"and only the mark's cell was repainted ({len(watch.areas)} times)",
      len(watch.areas) >= 4 and all(cell.contains(a) for a in watch.areas))
landed = grab(view)
view.update()
app.processEvents()
check("it lands on the row as it is drawn at rest", landed == grab(view) and landed != half)

model.items()[0]["mark"] = "off"
clock = QElapsedTimer()
clock.start()
table.play_mark(0, "remove")
wait_for(lambda: not player.running)
took = clock.elapsed()
check(f"removing is the quicker of the two ({took} ms)", took < animations.MARK_ADD)
check("and leaves the row as it was", grab(view) == still)
check("a way of playing nobody drew is refused", raises(lambda: table.play_mark(0, "spin"), KeyError))

faint = QPixmap(60, 15)
faint.setDevicePixelRatio(1.5)
faint.fill(QColor(200, 0, 0, 100))
mixed = marks.blend(faint, faint, QRectF(0, 0, 40, 10), QPointF(400, 5), "remove", 80.0).toImage()
check("a translucent ground stays as faint while one look turns into the other",
      abs(mixed.pixelColor(20, 5).alpha() - 100) <= 2 and mixed.devicePixelRatio() == 1.5)

def jump(image: QImage, y: int, start: int, end: int) -> int:
    """The greatest step from one pixel to the next along a line."""
    line = [image.pixelColor(x, y).alpha() for x in range(start, end)]
    return max(abs(a - b) for a, b in zip(line, line[1:]))


plain, light = (QPixmap(500, 40) for _ in range(2))
plain.fill(Qt.transparent)
light.fill(QColor(255, 134, 176, 51))
steps = [jump(marks.blend(plain, light, QRectF(-30, 0, 530, 40), QPointF(100, 20), "add", ms).toImage(),
              2, 0, 500) for ms in (16, 48, 96, 160, 240)]
check(f"the light spreads with a soft front, not an edge {steps}", max(steps) <= 3)

for state in ("refused-off", "refused-on"):
    model.items()[0]["mark"] = state
    view.update()
    app.processEvents()
    rest = grab(view)
    table.play_mark(0, "refused")
    wait(90)
    check(f"{state}: the heart shakes", player.running and grab(view) != rest)
    check("and comes to rest", wait_for(lambda: not player.running, 1000) and grab(view) == rest)
model.items()[0]["mark"] = "off"

table.play_mark(0, "add")
model.set_rows(rows("on", "on", "unknown", "off", "on"))
check("a model reset ends it", not player.running)
long = Rows(COLUMNS, rows(*["off"] * 60))
table.setModel(long)
app.processEvents()
table.play_mark(0, "add")
table.verticalScrollBar().setValue(table.verticalScrollBar().maximum())
check("a row scrolled away ends it", wait_for(lambda: not player.running, 100))
table.play_mark(0, "add")
check("and one off screen never starts", not player.running)
table.play_mark(999, "add")
check("nor one that is not there", not player.running)
table.verticalScrollBar().setValue(0)
table.play_mark(0, "add")
host.hide()
check("a hidden table plays nothing", not player.running)
host.show()
app.processEvents()

animations.ENABLED = False
watch.areas.clear()
table.play_mark(0, "add")
started = player.running
app.processEvents()
check("with motion off no timer starts, and the cell is still repainted",
      not started and bool(watch.areas))
animations.ENABLED = True

print("-- sorting --")


def names(m) -> list[int]:
    return [int(m.item_at(r)["name"].split()[1]) for r in range(m.rowCount()) if m.item_at(r)]


table.setModel(model)
model.set_rows(rows("off", "on", "unknown", "off", "on"))      # sizes 0 2 4 1 3
model.sort_by_mark(Qt.AscendingOrder)
check("by the mark, favorites come first and the unknown before the rest",
      names(model) == [1, 4, 2, 0, 3] and model.mark_order() == Qt.AscendingOrder)
model.sort_by_mark(Qt.DescendingOrder)
check("the other way, last, and each mark keeps the order it had", names(model) == [0, 3, 2, 1, 4])
model.sort(1, Qt.DescendingOrder)
check("a column's sort takes over", names(model) == [2, 4, 1, 3, 0] and model.mark_order() is None)
model.sort_by_mark(Qt.AscendingOrder)
check("the column's order stays within each mark",
      names(model) == [4, 1, 2, 3, 0] and model.sort_column() == -1)
model.items()[3]["mark"] = "on"
check("a changed mark moves no row", names(model) == [4, 1, 2, 3, 0])
table.setCurrentIndex(model.index(model.row_of_item(1), 0))
model.items()[1]["size"] = 99
check("the column that orders each mark is still told", model.sorted_within() == 1)
table.resort()
check("asked to, the rows are put in order again by what they say now, the selection kept",
      names(model) == [1, 4, 3, 2, 0] and model.mark_order() == Qt.AscendingOrder
      and [i["name"] for i in table.selected_items()] == ["Harbour 1"])
grouped = Rows(COLUMNS, rows("off", "on", "off", "on"),
               groups=[Group("a", "Shown"), Group("b", "Queue")],
               group_of=lambda r: "a" if r["name"] in ("Harbour 0", "Harbour 1") else "b")
grouped.sort_by_mark(Qt.AscendingOrder)
check("groups stay groups", grouped.group_rows() == [0, 3] and names(grouped) == [1, 0, 3, 2])

model.set_rows(rows("off", "on", "unknown", "off", "on"))
model.sort(-1)
app.processEvents()
header = table.horizontalHeader()
heart = QPoint(mark_at(0).x(), header.height() // 2)
title = QPoint(round(table.column_spans()[0][0]) + 5, header.height() // 2)
table.setCurrentIndex(model.index(model.row_of_item(3), 0))
quiet = grab(header.viewport())
QTest.mouseClick(header.viewport(), Qt.LeftButton, pos=heart)
check("the header's heart sorts favorites first, the selection kept",
      names(model) == [1, 4, 2, 0, 3] and [i["name"] for i in table.selected_items()] == ["Harbour 3"]
      and model.item_at(table.currentIndex().row())["name"] == "Harbour 3")
check("and lights up", grab(header.viewport()) != quiet)
QTest.mouseClick(header.viewport(), Qt.LeftButton, pos=heart)
check("again, favorites last", names(model) == [0, 3, 2, 1, 4])
QTest.mouseClick(header.viewport(), Qt.LeftButton, pos=title)
check("the column's title sorts by the column", model.sort_column() == 0
      and model.mark_order() is None and names(model) == [0, 1, 2, 3, 4])
check("the heart says what it does", tip_at(header.viewport(), heart) == "Sort by favorite")
numbered = Rows([Column("#", 40, natural=True), COLUMNS[0]], [])
numbered_table = Table()
numbered_table.setModel(numbered)
numbered.sort_by_mark(Qt.AscendingOrder)
numbered_table._header_clicked(0)
check("the column that is the order given undoes a sort by the mark", numbered.mark_order() is None)

print("-- a list with nothing in it --")
for view in (Table(), ThumbGrid(0)):
    nothing = Rows(COLUMNS, [])
    view.setModel(nothing)
    view.resize(420, 300)
    blank = grab(view)
    nothing.empty_text = "No folder matches this filter."
    said = grab(view)
    nothing.set_rows(rows("on"))
    grab(view)              # the grid lays its cards out as it is first drawn
    app.processEvents()
    full = grab(view)
    nothing.empty_text = ""
    check(f"an empty {type(view).__name__} says why, and one with rows does not",
          said != blank and grab(view) == full)

print("-- a big preview, scrolled sideways --")
theme.THUMB["row"] = (250, 250, 8)
wide = Rows([Column("Size", 300), Column("Wallpaper", None, thumb="row", min_width=420, mark=True)],
            rows("off", "on"))
wide.cell = lambda item, c: MarkCell(item["name"], mark=item["mark"]) if c else "7"
wide_host = Host(520, 560)
wide_host.column.addWidget(wide_table := Table())
wide_table.setModel(wide)
host.hide()
wide_host.show()
app.processEvents()
wide_table.horizontalScrollBar().setValue(wide_table.horizontalScrollBar().maximum())
app.processEvents()
shifted = wide_table.horizontalScrollBar().value()
content = 300 + theme.TABLE_PAD + theme.TABLE_GAP // 2 + theme.TABLE_GAP - theme.TABLE_GAP // 2
at = QPoint(round(content + 250 + theme.MARK_GAP[0] + theme.MARK / 2 - shifted), 131)
clicks = Clicks(wide_table)
QTest.mouseClick(wide_table.viewport(), Qt.LeftButton, pos=at)
check(f"the click finds the heart beside a 250 px preview, scrolled {shifted} px",
      shifted > 0 and clicks.take() == [("action_clicked", 0, 1, "favorite")])
picture = grab(wide_table.viewport())
check("which is drawn there", picture.pixelColor(at + QPoint(0, 6)).alpha() > 100
      or picture.pixelColor(at + QPoint(0, 5)).alpha() > 100)
wide.items()[0]["mark"] = "on"
wide_table.play_mark(0, "add")
wait(60)
grab(wide_table.viewport())
check("and it plays there", wide_table._marks.running)
wide_host.hide()

print("-- the grid --")
host.hide()             # it lies under the grid, and would get the pointer
theme.THUMB["row"] = (120, 120, 8)
model.sort(-1)
model.set_rows(rows("off", "on", "unknown", "off"))
grid_host = Host(620, 420)
grid = ThumbGrid(0, (1,))
grid.setModel(model)
grid_host.column.addWidget(grid)
grid_host.show()
app.processEvents()
gview = grid.viewport()
clicks = Clicks(grid)


def card_mark(row: int) -> QPoint:
    return grid.mark_box(row).center().toPoint()


QTest.mouseClick(gview, Qt.LeftButton, pos=card_mark(1))
check("a click on a card's mark says so, and nothing of the card",
      clicks.take() == [("mark_clicked", 1)] and not grid.selectedIndexes())
double_click(gview, card_mark(0))
check("a double-click presses it twice", clicks.take() == [("mark_clicked", 0)] * 2)
double_click(gview, card_mark(2))
check("an unknown one takes none", clicks.take() == [])
QTest.mouseClick(gview, Qt.LeftButton, pos=card_mark(1) - QPoint(0, 60))
said = clicks.take()
check("a click on the picture is the card's", any(s[0] == "item_clicked" for s in said)
      and not any(s[0] == "mark_clicked" for s in said))
check("its tool tip", tip_at(gview, card_mark(0)) == "Add to favorites")
QTest.mouseMove(gview, card_mark(0))
check("its hand", gview.cursor().shape() == Qt.PointingHandCursor)
QTest.mouseMove(gview, QPoint(600, 410))
check("and back to the arrow", gview.cursor().shape() == Qt.ArrowCursor)
grid.clearSelection()
app.processEvents()
dark = grab(gview)
model.items()[0]["mark"] = "on"
gview.update()
app.processEvents()
lit = grab(gview)
card = grid.visualRect(model.index(0, 0))
check("a favorite's card is lit under its picture, and no other card changes",
      differs(dark, lit, card)
      and not differs(dark, lit, QRect(card.right() + 2, 0, 400, card.height())))
grid._settle.stop()
watch = Repaints(gview)
grid.play_mark(0, "add")
check("a card's mark plays", grid._marks.running)
check("and stops by itself, over that card alone",
      wait_for(lambda: not grid._marks.running, 1500) and (app.processEvents() or True)
      and len(watch.areas) >= 4 and all(card.contains(a) for a in watch.areas))
check("landing on the card as it is drawn at rest", grab(gview) == lit)
model.items()[0]["mark"] = "refused-off"
gview.update()
app.processEvents()
rest = grab(gview)
grid.play_mark(0, "refused")
wait(90)
check("a refused change shakes the card's heart", grid._marks.running and grab(gview) != rest)
check("and comes to rest too", wait_for(lambda: not grid._marks.running, 1000)
      and grab(gview) == rest)
grid._set_hot_mark(0)
grid.play_mark(0, "remove")
model.set_rows(rows("on", "on"))
check("the hand goes with the model's reset", gview.cursor().shape() == Qt.ArrowCursor)
check("a model reset ends it there too", not grid._marks.running)
animations.ENABLED = False
grid.play_mark(0, "add")
check("with motion off no timer starts", not grid._marks.running)
animations.ENABLED = True


class Plain(Rows):
    def cell(self, item, column):
        return Cell(item["name"]) if column == 0 else ""


unmarked = ThumbGrid(0)
unmarked.setModel(Plain(COLUMNS, rows("on")))
check("a grid without marks has none to click", unmarked.mark_box(0) is None)

print("-- a state of the cycle --")


def grey(state: str, share: float, dpr: float, under: str | None = None) -> bytes:
    """The mark on a panel's row, in greys: what is left of it without colour."""
    mark = marks.state_pixmap(state, share, dpr)
    ground = theme.panel_ground()
    image = QImage(mark.size(), QImage.Format_RGB32)
    image.setDevicePixelRatio(dpr)
    image.fill(theme.composite(under, ground) if under else ground)
    painter = QPainter(image)
    painter.drawPixmap(0, 0, mark)
    painter.end()
    return bytes(image.convertToFormat(QImage.Format_Grayscale8).constBits())


CYCLE = ("not", "partly", "used", "unknown")
check("the states are the cycle's", marks.CYCLE_STATES == CYCLE)
for dpr in (1.0, 1.5):
    inks = [shape(marks.state_pixmap(s, 0.5, dpr).toImage()) for s in CYCLE]
    greys = [grey(s, 0.5, dpr) for s in CYCLE]
    apart = min(sum(abs(a - b) > 40 for a, b in zip(one, other))
                for i, one in enumerate(greys) for other in greys[i + 1:])
    check(f"every one has a shape of its own with colour taken away, at {dpr:g}x "
          f"({apart} pixels apart at least)", len(set(inks)) == 4 and apart >= 8 * dpr)
check("a mark is 14 px, sharp at the screen's scale, and drawn once",
      marks.state_pixmap("used", 1, 1.5).size().width() == 21
      and marks.state_pixmap("used", 1, 1.5).deviceIndependentSize().width() == theme.STATE_MARK == 14
      and marks.state_pixmap("used", 1, 1.5) is marks.state_pixmap("used", 1, 1.5))
check("only a partly drawn one shows its share",
      all(marks.state_pixmap(s, 0.1, 1.0) is marks.state_pixmap(s, 0.9, 1.0)
          for s in ("not", "used", "unknown"))
      and grey("partly", 0.3, 1.0) != grey("partly", 0.7, 1.0))
arcs = {marks.state_pixmap("partly", n / 1000, 1.0).cacheKey() for n in range(-10, 1011)}
check(f"a thousand shares are a few pictures ({len(arcs)})", 10 <= len(arcs) <= 24)
check("one drawn of a thousand still shows, and one left of them is not a closed ring",
      grey("partly", 0.001, 2.0) != grey("not", 0, 2.0)
      and marks.state_pixmap("partly", 0.999, 2.0).toImage().pixelColor(10, 2)
      != marks.state_pixmap("partly", 0.5, 2.0).toImage().pixelColor(18, 14))
quarter = marks.state_pixmap("partly", 0.25, 2.0).toImage()
check("it fills from the top, clockwise",
      quarter.pixelColor(21, 7).blue() > 200 and quarter.pixelColor(7, 21).blue() < 200)
low = min(theme.contrast(theme.color(tone), theme.composite(fill, theme.panel_ground()))
          for tone in ("text.lo", "accent.hover")
          for fill in ("surface.zebra", "surface.raised", "accent.soft"))
check(f"its line and its arc are 3:1 or better on every row ({low:.2f})", low >= 3)
check("an unknown state of it is refused", raises(lambda: marks.state_pixmap("half", 0, 1.0), ValueError))

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
