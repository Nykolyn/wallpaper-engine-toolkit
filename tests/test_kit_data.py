"""The kit's data display: formats, fields, tags, progress, cards, tables, thumbs.

Run it directly (needs Qt, but no windows on screen):

    .venv\\Scripts\\python.exe tests\\test_kit_data.py

Beyond drawing every class in its states, it holds the rules that matter on
this machine: every number written one way (`33 421`, `1.1 GB`, `≈6 min
left`, `~12:44`), a folder checked off the GUI thread and answered by signal,
a per-clip TagSelect's three states, a MonitorView mapped to the words a card
shows, a 33 000-row model that builds in well under 100 ms and a table that
paints only the rows on screen, thumbnails asked for only for those rows,
kept on disk by path and time, and not one file-system call on the GUI
thread while a table of thumbs and a folder field are shown.
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# The labels carry ≈ and →, which a Windows console's code page (cp1252 on CI)
# cannot print; a check must not fail for the way its name is shown.
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QElapsedTimer, QEventLoop, QMimeData, QPointF, QRect, QSize, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QDropEvent, QImage, QPainter                  # noqa: E402
from PySide6.QtTest import QTest                                               # noqa: E402
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget                # noqa: E402

app = QApplication(sys.argv)

from app import animations, theme                                              # noqa: E402

theme.apply(app)
animations.ENABLED = True

from app.engines import creator                                                # noqa: E402
from app.ui import kit                                                         # noqa: E402
from app.ui.kit import (                                                       # noqa: E402
    ActivityLine, Cell, CheckCell, ChipCell, Column, Dropdown, EmptyState, Group, MonitorCard, MonitorView,
    PathField, ProgressBar, ProgressRing, StatCard, StepList, Table, TableFooter, TableModel,
    TableSummary, TagsCell, TagSelect, Thumb, ThumbLoader, ToolTile,
)
from app.ui.kit import base, thumbs                                            # noqa: E402
from app.ui.kit import format as fmt                                           # noqa: E402
from app.ui.kit.tags import TagPopup                                           # noqa: E402
from app.ui.kit.tables import SelectCell, check_pixmap, tags_pixmap             # noqa: E402

NB = chr(0xA0)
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


def wait_for(condition, ms: int = 5000) -> bool:
    clock = QElapsedTimer()
    clock.start()
    while clock.elapsed() < ms:
        if condition():
            return True
        wait(20)
    return condition()


class Host(QWidget):
    """A surface like the app's, away from the offscreen pointer at (0, 0)."""

    def __init__(self, width: int = 900, height: int = 600):
        super().__init__()
        base.declare(self)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(24, 24, 24, 24)
        self.setGeometry(400, 400, width, height)

    def paintEvent(self, event) -> None:        # noqa: N802 - Qt's name
        painter = QPainter(self)
        theme.paint_app_background(painter, self.rect())
        base.paint(painter, self, event.rect())


def drawn(widget: QWidget) -> bool:
    image = widget.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    if image.isNull() or image.width() == 0:
        return False
    first = image.pixelColor(0, 0)
    step = max(1, image.width() // 40)
    return any(image.pixelColor(x, y) != first
               for x in range(0, image.width(), step) for y in range(image.height()))


scratch = Path(tempfile.mkdtemp(prefix="kit-data-"))


def solid_image(path: Path, colour: str, size=QSize(64, 36)) -> None:
    image = QImage(size, QImage.Format_RGB32)
    image.fill(QColor(colour))
    image.save(str(path))


# ---- format ---------------------------------------------------------------------------------

check("counts group thousands with a no-break space",
      fmt.count(0) == "0" and fmt.count(1000) == f"1{NB}000"
      and fmt.count(33421) == f"33{NB}421" and fmt.count(1_234_567) == f"1{NB}234{NB}567")
check("and a count can carry its noun", fmt.counted(1, "folder") == "1 folder"
      and fmt.counted(33421, "folder") == f"33{NB}421 folders"
      and fmt.counted(2, "copy", "copies") == "2 copies")
MB, GB, TB = 1024 ** 2, 1024 ** 3, 1024 ** 4
check("sizes are whole below a gigabyte",
      fmt.size(0) == "0 B" and fmt.size(512) == "512 B" and fmt.size(1024) == "1 KB"
      and fmt.size(214 * MB) == "214 MB")
check("and carry one decimal from GB up",
      fmt.size(1.1 * GB) == "1.1 GB" and fmt.size(4.2 * TB) == "4.2 TB")
check("a size that rounds up to the next unit is written in it",
      fmt.size(1023.7 * MB) == "1.0 GB" and fmt.size(1023.96 * GB) == "1.0 TB")
check("durations: seconds, minutes and seconds under ten minutes, minutes after",
      fmt.duration(0) == "0 s" and fmt.duration(42) == "42 s"
      and fmt.duration(252) == "4 min 12 s" and fmt.duration(240) == "4 min"
      and fmt.duration(840) == "14 min" and fmt.duration(960) == "16 min")
check("hours and days",
      fmt.duration(3599) == "1 h" and fmt.duration(7500) == "2 h 5 min"
      and fmt.duration(3 * 86400 + 4 * 3600) == "3 d 4 h")
check("time left is an estimate, never to the second",
      fmt.left(372) == "≈6 min left" and fmt.left(30) == "≈30 s left")
check("estimates are marked ≈, once",
      fmt.approx("21 Sep") == "≈21 Sep" and fmt.approx("≈21 Sep") == "≈21 Sep")
check("reconstructed times are marked ~",
      fmt.reconstructed("12:44") == "~12:44"
      and fmt.reconstructed(datetime(2026, 9, 19, 12, 44)) == "~12:44")
check("and the mark comes back off for a painter",
      fmt.split_qualifier("≈6 min") == ("≈", "6 min")
      and fmt.split_qualifier("~12:44") == ("~", "12:44")
      and fmt.split_qualifier("6 min") == ("", "6 min"))
NOW = datetime(2026, 9, 25, 15, 0)              # a Friday
check("a table writes a moment as day, month and time",
      fmt.date_table(datetime(2026, 9, 19, 12, 44), NOW) == "19 Sep 12:44")
check("with the year when it is not this one",
      fmt.date_table(datetime(2025, 7, 3, 8, 5), NOW) == "3 Jul 2025 08:05")
check("recent activity today is just the time",
      fmt.date_activity(datetime(2026, 9, 25, 13, 47), NOW) == "13:47")
check("this week, the weekday and the time",
      fmt.date_activity(datetime(2026, 9, 24, 21, 32), NOW) == "Thu 21:32"
      and fmt.date_activity(datetime(2026, 9, 19, 9, 10), NOW) == "Sat 09:10")
check("older than that, the table's form",
      fmt.date_activity(datetime(2026, 9, 12, 9, 10), NOW) == "12 Sep 09:10")
check("the page header's long form",
      fmt.date_long(datetime(2026, 9, 19, 13, 44)) == "Saturday 19 September, 13:44")
check("an expected day is an estimate",
      fmt.estimate_day(datetime(2026, 9, 21, 9, 10), NOW) == "≈21 Sep")
check("a timestamp reads the same as its datetime",
      fmt.clock(datetime(2026, 9, 19, 12, 44).timestamp()) == "12:44")
check("ratios: card, nav and prose",
      fmt.ratio(4, 201) == "4 / 201" and fmt.ratio(4, 201, "nav") == "4/201"
      and fmt.ratio(412, 1000, "prose") == f"412 of 1{NB}000"
      and raises(lambda: fmt.ratio(1, 2, "fancy"), ValueError))
check("a percentage is honest at both ends",
      fmt.percent(4, 201) == "2%" and fmt.percent(412, 1000) == "41%"
      and fmt.percent(999, 1000) == "99%" and fmt.percent(1, 1000) == "1%"
      and fmt.percent(1000, 1000) == "100%" and fmt.percent(0, 10) == "0%"
      and fmt.percent(0, 0) == "0%")
check("the kit's grouped() is format.count", base.grouped(33421) == fmt.count(33421))


# ---- PathField -------------------------------------------------------------------------------

host = Host()
there = scratch / "reserve"
there.mkdir()
field = PathField(placeholder="Choose a folder")
field.setFixedWidth(300)
host.column.addWidget(field)
host.show()
answers: list = []
field.validity_changed.connect(answers.append)
chosen: list = []
field.path_changed.connect(chosen.append)
check("an empty PathField is the full field with Browse…",
      field.variant() == "empty" and field.valid() is None and field.path_state() == "empty")
field.set_path(there)
check("a new path shows at once, without a verdict yet",
      field.path() == str(there) and field.valid() is None and field.variant() == "compact")
check("the verdict arrives by signal, from a worker",
      wait_for(lambda: field.valid() is True) and answers[-1] is True)
check("a folder that is there is compact, and a path set from code is not the user's choice",
      field.variant() == "compact" and chosen == [])
plain = field.height()
field.set_path(scratch / "gone")
check("a folder that is not there is invalid",
      wait_for(lambda: field.valid() is False) and field.variant() == "invalid")
check("and makes room for its message", field.height() == plain + theme.FIELD_ERROR_HEIGHT)
field.set_path(scratch / "gone-too")
field.set_path(there)
check("an answer for a path since replaced is dropped",
      wait_for(lambda: field.valid() is True) and field.path() == str(there))
wait(200)
check("and a late answer does not overwrite it", field.valid() is True)
mime = QMimeData()
mime.setUrls([QUrl.fromLocalFile(str(there))])
field.dropEvent(QDropEvent(QPointF(10, 10), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
check("a folder dropped on it is the user's choice", chosen == [os.path.normpath(str(there))])
field.set_path("")
field._edit.setText(str(there))
field._edit.editingFinished.emit()
check("so is a path typed into the empty field", chosen[-1] == str(there)
      and wait_for(lambda: field.valid() is True))
field.setEnabled(False)
check("a disabled PathField still draws", drawn(field))
field.setEnabled(True)
named = PathField(str(there), editable=False, name_only=True)
check("a field can show the folder's own name, the path in its tool tip",
      named.shown_text() == there.name and named.toolTip() == str(there) == named.path())
readonly = PathField(str(there), editable=False)
check("a read-only one has no button to change it", not readonly._change.isVisibleTo(readonly))


# ---- TagSelect -------------------------------------------------------------------------------

tags = TagSelect()
check("the tags are the Creator's own list, not a copy", tags.options() is creator.WE_TAGS
      and len(tags.options()) == 25)
changes: list = []
tags.changed.connect(lambda: changes.append(tags.value()))
check("a batch select starts with none", tags.value() == [] and tags.count_text() == "0 / 25")
for tag in ("Game", "Nature", "Girls"):
    tags.toggle(tag)
check("ticked tags keep the order they were ticked in",
      tags.value() == ["Game", "Nature", "Girls"] and tags.count_text() == "3 / 25")
tags.toggle("Nature")
check("ticking one again takes it off", tags.value() == ["Game", "Girls"])
check("every change is said", len(changes) == 4)
tags.clear()
check("Clear leaves none", tags.value() == [] and tags.mode() == "none")
tags.set_value(["Anime", "Anime", " Retro ", None])
check("a value is cleaned as the engine cleans it", tags.value() == ["Anime", "Retro"])

clip = TagSelect(per_file=True)
clip.set_batch_tags(["Game", "Nature"])
check("a clip follows the batch until told otherwise",
      clip.value() is None and clip.mode() == "batch" and clip.tags() == ["Game", "Nature"]
      and clip.count_text() == "batch")
clip.toggle("Anime")
check("ticking a box starts its own list from the batch's",
      clip.value() == ["Game", "Nature", "Anime"] and clip.mode() == "own")
clip.set_batch_tags(["Music"])
check("which the batch no longer moves", clip.tags() == ["Game", "Nature", "Anime"])
for tag in ("Game", "Nature", "Anime"):
    clip.toggle(tag)
check("unticking the last leaves it at none, not back on the batch",
      clip.value() == [] and clip.mode() == "none" and clip.count_text() == "none")
clip.follow_batch()
check("Follow batch goes back", clip.value() is None and clip.tags() == ["Music"])
clip.set_mode("own")
check("choosing Own tags starts from the batch's",
      clip.value() == ["Music"] and clip.mode() == "own")
clip.set_mode("none")
check("choosing None is none", clip.value() == [])
check("an unknown mode is refused", raises(lambda: clip.set_mode("some"), ValueError))
popup = TagPopup(clip, embedded=True)
check("a per-file popup offers the three states first",
      popup.modes is not None and popup.modes.labels() == ["Follow batch", "Own tags", "None"])
popup.modes.set_current_index(0)
check("and choosing one there moves the select", clip.mode() == "batch")
clip.toggle("Retro")
check("a popup follows its select's changes", popup.modes.current_index() == 1)
batch_popup = TagPopup(tags, embedded=True)
check("a batch popup has no modes, and lays the 25 out in four columns",
      batch_popup.modes is None
      and batch_popup.grid.cell_rect(4).top() > batch_popup.grid.cell_rect(3).top()
      and batch_popup.grid.cell_rect(1).left() > batch_popup.grid.cell_rect(0).left())
host.column.addWidget(batch_popup)
batch_popup.grid.setFocus()
batch_popup.grid.set_hot(0)
QTest.keyClick(batch_popup.grid, Qt.Key_Right)
QTest.keyClick(batch_popup.grid, Qt.Key_Space)
check("the keyboard moves through the grid and ticks", tags.value() == ["Anime", "Retro", "Animal"])
check("the footer counts them", batch_popup._selected.text() == "3 selected")
batch_popup.clear_button.click()
check("and Clear there clears", tags.value() == [])
check("a TagSelect draws closed and open", drawn(tags) and drawn(batch_popup))

tags.set_value(["Game", "Cinematic", "Nature"])
tags.set_other_tags([" Cinematic ", "Dreamscape", "Dreamscape", None, " "])
check("free-text tags are cleaned and preserve the order of existing choices",
      tags.value() == ["Game", "Cinematic", "Nature", "Dreamscape"]
      and tags.other_tags() == ["Cinematic", "Dreamscape"])
check("the built-in count distinguishes additional free-text tags",
      tags.count_text() == "2 / 25 +2" and tags.selected_text() == "4 selected")
check("the popup shows existing free-text tags and the Other tag placeholder",
      batch_popup.other.text() == "Cinematic, Dreamscape"
      and batch_popup.other.placeholderText() == "Other tag…"
      and batch_popup.other.accessibleName() == "Other tags, comma separated")
batch_popup.other.setFocus()
batch_popup.other.selectAll()
QTest.keyClicks(batch_popup.other, "Cosmic, Soft light, ")
check("typing custom tags updates the value without rewriting the input mid-edit",
      tags.value() == ["Game", "Nature", "Cosmic", "Soft light"]
      and batch_popup.other.text() == "Cosmic, Soft light, ")
QTest.keyClick(batch_popup.other, Qt.Key_Return)
check("finishing the edit settles the cleaned custom text",
      batch_popup.other.text() == "Cosmic, Soft light")
batch_popup.clear_button.click()
check("Clear clears the custom field too", tags.value() == [] and batch_popup.other.text() == "")
clip.set_batch_tags(["Game", "Cosmic"])
clip.follow_batch()
clip.set_other_tags(["Ambient"])
check("editing custom tags while following the batch starts an own list",
      clip.value() == ["Game", "Ambient"] and clip.mode() == "own")
clip.set_batch_tags(["Nature"])
check("the new own custom tags no longer follow batch changes",
      clip.tags() == ["Game", "Ambient"])
clip.set_value(["Ambient"])
clip.set_other_tags([])
check("removing the last custom tag means no tags, not follow batch",
      clip.value() == [] and clip.mode() == "none")
clip.follow_batch()
check("Follow batch restores the batch after a custom edit",
      clip.value() is None and clip.tags() == ["Nature"] and popup.other.text() == "")


# ---- progress -----------------------------------------------------------------------------------

bar = ProgressBar(caption=True)
bar.set_value(412, 1000)
check("a hidden bar lands at once", abs(bar.shown_fraction() - 0.412) < 1e-9)
check("its caption is the count and the share", bar.caption() == (f"412 / 1{NB}000", "41%"))
bar.set_state("error")
bar.set_value(620, 1000)
check("an error bar is danger and says where it stopped",
      bar.colour_token() == "danger" and bar.caption()[0] == f"stopped at 620 / 1{NB}000")
bar.set_state("success")
check("success fills it in ok", bar.fraction() == 1.0 and bar.colour_token() == "ok")
check("a bar's height is one of the design's",
      raises(lambda: ProgressBar(height=7), ValueError)
      and all(ProgressBar(height=h).height() == h for h in theme.PROGRESS_HEIGHTS))
moving = ProgressBar()
host.column.addWidget(moving)
moving.show()
QApplication.processEvents()
moving.set_value(700, 1000)
check("a shown bar eases to its new width over motion.slow",
      moving.shown_fraction() < 0.7 and wait_for(lambda: abs(moving.shown_fraction() - 0.7) < 1e-6,
                                                  animations.SLOW * 4))
moving.set_value(100, 1000)
check("and goes backwards at once", abs(moving.shown_fraction() - 0.1) < 1e-9)
moving.set_state("indeterminate")
wait(40)
check("an indeterminate bar runs the shared sweep", animations.loop("indeterminate").running)
moving.set_state("determinate")
ring = ProgressRing(58)
ring.set_value(4, 201)
check("a ring's centre is the honest percentage", ring.label() == "2%")
ring.set_done()
check("a done ring says so with a tick, not a number", ring.state() == "done" and ring.label() == "")
check("rings come in the design's sizes", raises(lambda: ProgressRing(40), ValueError))
for size in theme.RING:
    for state in ("determinate", "indeterminate", "done"):
        r = ProgressRing(size)
        r.set_value(412, 1000)
        if state == "indeterminate":
            r.set_indeterminate()
        elif state == "done":
            r.set_done()
        check(f"a {size} px ring draws {state}", drawn(r))


# ---- cards ----------------------------------------------------------------------------------------

card = StatCard("Reserve", 33421, "8 204 never used", clickable=True)
host.column.addWidget(card)
check("a StatCard writes its number grouped", card.value() == f"33{NB}421"
      and card.card_state() == "default")
card.force_state = "hover"
check("hover shows the way to the page", card.card_state() == "hover" and card._ext.isVisibleTo(card))
card.force_state = None
clicks: list = []
card.clicked.connect(lambda: clicks.append(1))
QTest.mouseClick(card, Qt.LeftButton)
check("a clickable card says it was clicked", clicks == [1])
empty_card = StatCard("Duplicates set aside")
check("with no number it is empty, and says why",
      empty_card.card_state() == "empty" and empty_card.value() == fmt.DASH
      and empty_card.caption() == "no run yet")
empty_card.set_loading()
check("loading hides the words behind the skeleton", empty_card.card_state() == "loading")
warn = StatCard("New since last review", 89, tone="warn")
check("a value can take a tone", warn._value.property("tone") == "warn"
      and raises(lambda: warn.set_value(3, "loud"), KeyError))
for c in (card, empty_card, warn):
    check(f"a StatCard in state {c.card_state()} draws", drawn(c))
stale = StatCard("Playlist", "4 / 201", "last known", tone="lo")
check("a value no longer read live takes the lo tone", stale._value.property("tone") == "lo")
linked = StatCard("Reserve", clickable=True)
host.column.addWidget(linked)
linked.set_empty("set the reserve folder in Settings", link=True)
check("an empty card can say why as a link", linked.caption_is_link()
      and linked._caption.property("tone") == "accent" and linked.card_state() == "empty")
linked.force_state = "hover"
check("and, opening a page, it shows so under the pointer though it has no number",
      linked.card_state() == "hover")
linked.force_state = None
linked.set_value(12)
check("a value ends the link", not linked.caption_is_link()
      and linked._caption.property("tone") == "mid")

tile = ToolTile("Rotator", "rotator")
host.column.addWidget(tile)
tile.set_status("Step 2 of 4 — moving folders in", "accent")
tile.set_progress(0.41, "accent")
tile.set_meta(f"412 / 1{NB}000")
check("a ToolTile says what its tool is doing, with a bar and a meta line",
      tile.texts() == {"name": "Rotator", "status": "Step 2 of 4 — moving folders in",
                       "status_tone": "accent", "meta": f"412 / 1{NB}000", "bar": 0.41,
                       "bar_tone": "accent", "active": False, "dot": False}
      and tile.tile_state() == "default")
tile.set_active(True)
check("active: its edge and fill, and the pulsing dot", tile.tile_state() == "active"
      and tile.texts()["dot"] and tile._name.property("tone") == "hi"
      and tile._dot.live())
tile.force_state = "hover"
check("hovered while active, it brightens", tile.tile_state() == "active-hover")
tile.force_state = None
tile.set_progress(None)
check("no bar when there is nothing to measure", tile.texts()["bar"] is None)
tile.set_progress(None, "accent", indeterminate=True)
check("or a sweep for a job not counted yet", tile.texts()["bar"] == "indeterminate")
tile_clicks: list = []
tile.clicked.connect(lambda: tile_clicks.append(1))
QTest.mouseClick(tile, Qt.LeftButton)
QTest.keyClick(tile, Qt.Key_Return)
check("a click, or Enter, says it was clicked", tile_clicks == [1, 1])
tile.force_state = "focus"
check("with the keyboard on it, it shows the ring", tile.focus_visible())
tile.force_state = None
tile.set_active(False)
check("inactive again: no dot, plain name", not tile.texts()["dot"]
      and tile._name.property("tone") == "body" and not tile._dot.live())
for state in (False, True):
    tile.set_active(state)
    check(f"a ToolTile {'active' if state else 'at rest'} draws", drawn(tile))

started = datetime(2026, 9, 19, 12, 44)
leading = MonitorView("Monitor1", "leading", resolution="2560×1440", title="Harbour Lights Loop",
                      author="Marlow", author_chip="Known", position=4, total=201,
                      shown_for=14 * 60 + 20, remaining=26 * 60, cycle_started=started)
check("a leading monitor wears LEADING in the accent", leading.badge() == ("Leading", "accent")
      and leading.bar_tone() == "accent")
check("its meta line is the author and time on screen",
      leading.meta_text(NOW) == "Marlow · 14 min in")
check("its count is the playlist position", leading.count_text() == "4 / 201"
      and abs(leading.fraction() - 4 / 201) < 1e-9)
check("its facts are the design's three",
      leading.facts(NOW) == [("Shown for", "14 min"), ("Remaining", "26 min"),
                             ("Cycle started", "19 Sep 12:44")])
paused = MonitorView("Monitor1", "paused", remaining=26 * 60, position=4, total=201)
check("a paused one says so in warn", paused.badge() == ("Paused", "warn")
      and paused.remaining_parts() == ("26 min", "paused", "warn") and paused.bar_tone() == "warn")
gone = MonitorView("Monitor1", "disconnected", title="Harbour Lights Loop", position=4, total=201,
                   last_seen=datetime(2026, 9, 25, 11, 2), cycle_started=started,
                   reconstructed=True)
check("a disconnected one is no signal, last seen, in danger",
      gone.title_text() == "no signal" and gone.meta_text(NOW) == "last seen 11:02"
      and gone.icon_tone() == "danger" and gone.remaining_parts()[1:] == ("disconnected", "danger"))
check("a rebuilt cycle start is marked ~", gone.cycle_text(NOW) == "~19 Sep 12:44")
summary = MonitorView("Monitor2", total=201, position=2)
check("a summary monitor wears no badge and a muted bar",
      summary.badge() is None and summary.bar_tone() == "muted")
check("an unknown state is refused", raises(lambda: MonitorView("M", "sleeping"), ValueError))
check("nothing known is a dash, not a zero",
      MonitorView("M").count_text() == fmt.DASH and MonitorView("M").title_text() == fmt.DASH)
compact = MonitorCard(leading)
compact.set_view(leading, NOW)
said = compact.texts()
check("a compact card shows what its view says",
      said["name"] == "Monitor1" and said["badge"] == "LEADING" and said["count"] == "4 / 201"
      and said["meta"] == "Marlow · 14 min in" and said["bar"] == "accent")
detail = MonitorCard(gone, detail=True)
detail.set_view(gone, NOW)
said = detail.texts()
check("a detailed card shows the ring, the count and the facts",
      said["count"] == "4 / 201" and said["ring"] == "2%" and said["title"] == "no signal"
      and said["meta"] == "last seen 11:02"
      and said["facts"] == "— | — disconnected | ~19 Sep 12:44")
detail.set_view(leading, NOW)
check("and follows its view when it changes",
      detail.texts()["chip"] == "KNOWN" and detail.texts()["badge"] == "LEADING"
      and detail.texts()["meta"] == "Marlow")
for view in (leading, paused, gone, summary):
    for is_detail in (False, True):
        c = MonitorCard(view, detail=is_detail)
        check(f"a {'detail' if is_detail else 'compact'} MonitorCard draws {view.state}", drawn(c))


# ---- empty states, steps, activity ----------------------------------------------------------------

empty = EmptyState("Nothing scanned since the last review", "A scan checks all 118 authors.",
                   icon="review", meta="last scan Friday 09:10")
check("an EmptyState says what and why", empty.title().startswith("Nothing")
      and empty.meta() == "last scan Friday 09:10" and not empty._actions_row.isVisibleTo(empty))
empty.add_action(kit.AccentButton("Scan for new items"))
check("its actions row appears with its first action", empty._actions_row.isVisibleTo(empty))
check("its tones are neutral, ok and danger",
      raises(lambda: EmptyState("x", tone="warn"), KeyError))
drop = EmptyState("Drop folders here", icon="copier", drop_zone=True)
dropped: list = []
drop.dropped.connect(dropped.append)
drop.dropEvent(QDropEvent(QPointF(5, 5), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
check("a drop zone hands over what was dropped", drop.is_drop_zone()
      and dropped == [[os.path.normpath(str(there))]])
for tone in ("neutral", "ok", "danger"):
    e = EmptyState("Title", "Body", tone=tone)
    e.resize(500, 320)
    check(f"an EmptyState draws {tone}", drawn(e))
steps = StepList([("Return", "998 returned", "done"), ("Move", "412 / 1 000", "active"),
                  ("Check", "waiting")])
check("a StepList holds its steps and their states",
      len(steps) == 3 and [steps.step_state(i) for i in range(3)] == ["done", "active", "pending"])
check("an active step's caption is in the accent, a pending one's title quieter",
      steps.caption_tone(1) == "accent" and steps._rows[2][2].property("tone") == "mid")
steps.set_step(2, state="failed", caption="Wallpaper Engine did not restart")
check("a failed step's caption turns danger", steps.caption_tone(2) == "danger"
      and steps.caption(2) == "Wallpaper Engine did not restart")
short = StepList([("Return",), ("Move", "", "pending")])
tall = StepList([("Return", "x"), ("Move", "x", "pending")])
check("steps without a caption are single lines, closer together",
      short.sizeHint().height() + 20 < tall.sizeHint().height())
short.set_step(0, tip="998 go back")
check("and can say more in a tool tip", short._rows[0][0].toolTip() == "998 go back")
steps.set_step(0, tone="warn")
check("a caption can take a tone of its own", steps.caption_tone(0) == "warn")
check("an unknown step state is refused",
      raises(lambda: steps.set_step(0, state="half"), ValueError))
line = ActivityLine("1234567890 → myprojects")
check("an ActivityLine leads with the spinner", line.lead() == "spinner"
      and line.shown_text() == "1234567890 → myprojects")
animations.ENABLED = False
check("with motion off it says working, since the spinner cannot",
      line.shown_text() == "working · 1234567890 → myprojects")
animations.ENABLED = True
line.set_thumb(pixmap=None)
check("or with a thumb instead", line.lead() == "thumb")


# ---- table editors replace their virtual controls ----------------------------------------------------

class EditableRows(TableModel):
    value = None

    def cell(self, item, column):
        return self.value


for value in (SelectCell(1, (1, 2, 3)), SelectCell(1000, (1, 200, 500, 1000))):
    editable = EditableRows([Column("Value", 150)], [1])
    editable.value = value
    editing_table = Table()
    editing_table.setModel(editable)
    editing_table.set_row_height(80)
    editing_table.resize(300, 180)
    editing_table.show()
    app.processEvents()
    edit_index = editable.index(0, 0)
    editing_table.setCurrentIndex(edit_index)
    app.processEvents()
    rest = editing_table.viewport().grab().toImage()
    editing_table.edit(edit_index)
    app.processEvents()
    editor = editing_table.indexWidget(edit_index)
    check(f"select {value.value} opens as the table's editor", isinstance(editor, Dropdown))
    box = editor.geometry()
    for popup_open in (True, False):
        if not popup_open:
            editor.hidePopup()
            wait(animations.BASE + 30)
        overlay = editing_table.viewport().grab().toImage().copy(box)
        if not popup_open:
            content = QRect(3, theme.R_MD, min(50, box.width() // 2) - 3,
                            theme.CONTROL_HEIGHT - 2 * theme.R_MD)
            check(f"select {value.value} keeps its text and padding when editing",
                  overlay.copy(content) == rest.copy(box).copy(content))
        editable.value = None
        editing_table.viewport().update()
        app.processEvents()
        clear = editing_table.viewport().grab().toImage().copy(box)
        check(f"select {value.value}, popup {popup_open}, has no virtual digits or arrows underneath",
              overlay == clear)
        editable.value = value
        editing_table.viewport().update()
        app.processEvents()
    editing_table._delegate.closeEditor.emit(editor)
    app.processEvents()
    restored = editing_table.viewport().grab().toImage().copy(box)
    check(f"closing select {value.value} restores the virtual control",
          editing_table.indexWidget(edit_index) is None and restored == rest.copy(box))
    editing_table.close()
    editing_table.deleteLater()
    app.processEvents()


# ---- the table model ---------------------------------------------------------------------------------

COLUMNS = [Column("#", 32, "right", mono=True), Column("Wallpaper", None),
           Column("Author", 88), Column("Shown", 52, "right", mono=True),
           Column("State", 64, "right", sortable=False)]


class Rows(TableModel):
    def cell(self, item, column):
        return (f"{item[0]:03d}", item[1], item[2], fmt.duration(item[3]) if item[3] else fmt.DASH,
                Cell("on screen", "accent", True) if item[0] == 0 else ChipCell("Queued"))[column]

    def sort_key(self, item, column):
        return item[3] if column == 3 else super().sort_key(item, column)


rows = [(i, f"Wallpaper {i}", ("Marlow", "tidewright", "orbit_lab")[i % 3],
         (60 * (i + 1)) if i < 4 else None) for i in range(12)]
model = Rows(COLUMNS, rows, groups=[Group("shown", "Already shown this cycle"),
                                    Group("queue", "Queue"), Group("never", "Never")],
             group_of=lambda r: "shown" if r[0] < 4 else "queue")
check("a group is a header row over its items, and an empty group is left out",
      model.rowCount() == 14 and model.group_rows() == [0, 5])
check("a header's note is its count out of all rows", model.group_note(0) == "4 of 12"
      and model.group_note(5) == "8 of 12")
check("a header is never selected or enabled", model.flags(model.index(0, 0)) == Qt.NoItemFlags
      and bool(model.flags(model.index(1, 0)) & Qt.ItemIsSelectable))
check("a header reads as its title and note",
      model.data(model.index(0, 0)) == "Already shown this cycle · 4 of 12")
check("an item row reads as its cells", model.data(model.index(1, 1)) == "Wallpaper 0"
      and model.data(model.index(1, 4)) == "on screen" and model.data(model.index(6, 4)) == "Queued")
check("zebra stripes every second row, and starts again under each header",
      [model.zebra(r) for r in range(9)] == [False, False, True, False, True,
                                              False, False, True, False])
model.sort(3, Qt.DescendingOrder)
check("sorting stays inside each group", [model.item_at(r)[0] for r in range(1, 5)] == [3, 2, 1, 0]
      and model.is_group_row(5) and {model.item_at(r)[0] for r in range(6, 14)} == set(range(4, 12)))
check("items with nothing to sort by sort last", model.item_at(6)[3] is None)
model.sort(4)
check("a column that does not sort is ignored", model.sort_column() == 3)
model.sort(1)
check("text sorts by its text", [model.item_at(r)[1] for r in range(6, 9)]
      == ["Wallpaper 10", "Wallpaper 11", "Wallpaper 4"])
model.sort(-1)
check("-1 goes back to the order given", [model.item_at(r)[0] for r in range(1, 5)] == [0, 1, 2, 3])
model.set_filter(lambda r: r[2] == "Marlow")
check("a filter keeps the groups and their counts honest", model.group_note(0) == "2 of 12"
      and model.item_rows() == 4 and model.row_of_item(3) == 2 and model.row_of_item(1) == -1)
model.set_filter(None)
model.set_rows(rows, groups=[Group("shown", "Shown", show_empty=True),
                             Group("never", "Never", show_empty=True)],
               group_of=lambda r: "shown" if r[0] < 0 else "never")
check("show_empty keeps an empty group's header", model.group_rows() == [0, 1]
      and model.group_note(0) == "0 of 12")
check("a column spec refuses what it cannot draw",
      raises(lambda: Column("x", align="justify"), ValueError)
      and raises(lambda: Column("x", thumb="huge"), KeyError)
      and raises(lambda: Column("x", elide="middle"), ValueError))

class TagRows(TableModel):
    def cell(self, item, column):
        return item[column]


tag_rows = TagRows([Column("", 24, "center", sortable=False), Column("Tags", None)],
                  [(CheckCell(True), TagsCell(["Nature", "Cosmic"], "text.lo")),
                   (CheckCell(False, False), TagsCell(["Game", "Dreamscape"])),
                   (CheckCell(False), ChipCell("NeedsTags"))])
check("tag and selection cells provide meaningful model text",
      tag_rows.data(tag_rows.index(0, 0)) == "Selected"
      and tag_rows.data(tag_rows.index(1, 0)) == "Not selected"
      and tag_rows.data(tag_rows.index(0, 1)) == "Nature, Cosmic")
check("tag cells store an immutable list and distinguish following/own tones",
      tag_rows.cell(tag_rows.item_at(0), 1).tags == ("Nature", "Cosmic")
      and tag_rows.cell(tag_rows.item_at(0), 1).tone == "text.lo"
      and tag_rows.cell(tag_rows.item_at(1), 1).tone == "text.body")
wide_tags = tags_pixmap(("Nature", "Cosmic"), "text.body", 240, 1.5)
narrow_tags = tags_pixmap(("Nature", "Cosmic"), "text.body", 42, 1.5)
check("tag tiles respect a narrow cell and cache by width, tone and scale",
      narrow_tags.deviceIndependentSize().width() <= 42
      and wide_tags is tags_pixmap(("Nature", "Cosmic"), "text.body", 240, 1.5)
      and tags_pixmap(("Nature", "Cosmic"), "text.lo", 240, 1.5) is not wide_tags)
check("selected, unselected and disabled checkboxes draw different states",
      check_pixmap(True, True, 1.5) is check_pixmap(True, True, 1.5)
      and check_pixmap(True, True, 1.5).toImage() != check_pixmap(False, True, 1.5).toImage()
      and check_pixmap(True, True, 1.5).toImage() != check_pixmap(True, False, 1.5).toImage())
tag_table = Table()
tag_table.setModel(tag_rows)
tag_table.resize(330, 170)
check("a table paints tag pills, NeedsTags and selection checkboxes", drawn(tag_table))

# The Tracker's playlist: one more wallpaper shown moves the queue's header a
# row down, and the row count stays as it was. Rows taller than a header (a
# thumb's), so a row sized as one shows.
QUEUE_GROUPS = [Group("shown", "Shown"), Group("queue", "Queue")]
moving = Rows(COLUMNS, rows, groups=QUEUE_GROUPS,
              group_of=lambda r: "shown" if r[0] < 4 else "queue")
moving_table = Table()
moving_table.setModel(moving)
moving_table.set_row_height(Table.group_row_height() + 40)
for seen in (5, 6, 7):
    moving.set_rows(rows, groups=QUEUE_GROUPS,
                    group_of=lambda r, seen=seen: "shown" if r[0] < seen else "queue")
moving_header = moving_table.verticalHeader()
moving_groups = set(moving.group_rows())
moving_wrong = [r for r in range(moving.rowCount()) if moving_header.sectionSize(r)
                != (Table.group_row_height() if r in moving_groups
                    else moving_header.defaultSectionSize())]
check(f"a header that moves leaves no row behind sized as a header ({moving_wrong})",
      moving.group_rows() == [0, 8] and moving.rowCount() == len(rows) + 2
      and moving_wrong == [])

# 33 000 rows, as the reserve has
BIG = 33_000
big_rows = [(i, f"Wallpaper {i}", ("Marlow", "tidewright", "orbit_lab")[i % 3], i * 7 % 3600)
            for i in range(BIG)]
start = time.perf_counter()
big = Rows(COLUMNS, big_rows, groups=[Group("shown", "Shown"), Group("queue", "Queue")],
           group_of=lambda r: "shown" if r[0] < 4 else "queue")
built_ms = (time.perf_counter() - start) * 1000
check(f"a {fmt.count(BIG)}-row model builds in under 100 ms (took {built_ms:.1f} ms)",
      built_ms < 100 and big.rowCount() == BIG + 2)
start = time.perf_counter()
big.sort(3)
sorted_ms = (time.perf_counter() - start) * 1000
check(f"and sorts in well under a second ({sorted_ms:.1f} ms)", sorted_ms < 500)

table = Table()
table.setModel(big)
table_host = Host(900, 520)
table_host.column.addWidget(table)
table_host.show()
QApplication.processEvents()
painted_rows: list = []
real_paint = table._delegate.paint_row_at


def counting(painter, model, x, y, width, height, row, **flags):
    painted_rows.append(row)
    real_paint(painter, model, x, y, width, height, row, **flags)


table._delegate.paint_row_at = counting
table.viewport().repaint()
visible = table.visible_rows()
check(f"a full repaint paints the rows on screen and no others ({len(painted_rows)} rows)",
      len(visible) > 3 and sorted(painted_rows) == list(visible))
painted_rows.clear()
table.verticalScrollBar().setValue(table.verticalScrollBar().value() + 40)
table.viewport().repaint()
check("after a scroll, still only rows on screen", painted_rows
      and set(painted_rows) <= set(table.visible_rows()))
painted_rows.clear()
table.verticalScrollBar().setValue(table.verticalScrollBar().maximum() // 2)
table.viewport().repaint()
check("in the middle of 33 000 rows, the same few", len(painted_rows) == len(table.visible_rows())
      and len(painted_rows) < 40)
table._delegate.paint_row_at = real_paint
updated: list = []
real_update = table._update_row
table._update_row = lambda row: updated.append(row) if row >= 0 else None
row_a, row_b = table.visible_rows()[2], table.visible_rows()[4]
table._hover_to(row_a)
table._hover_to(row_a)
check("the pointer staying on a row repaints nothing more", updated == [row_a])
table._hover_to(row_b)
check("moving to another row repaints exactly the two rows", updated == [row_a, row_a, row_b])
table._hover_to(big.group_rows()[1])
check("a group header is never the hovered row", table.hovered_row() == -1)
table._update_row = real_update
table.verticalScrollBar().setValue(0)
table.selectRow(3)
chosen_item = big.item_at(3)
table.sort_by(1, Qt.DescendingOrder)
check("sorting from the header keeps the same item selected",
      table.selected_items() == [chosen_item])
check("the header draws the sorted column", big.sort_column() == 1 and drawn(table.horizontalHeader()))
footer = TableFooter(f"virtualised · {fmt.count(BIG)} rows")
footer.set_note("Wallpaper Engine decides the order")
summary_strip = TableSummary(["33 421 folders", "8 204 never used", "4.2 TB"])
check("a table's footer and summary carry their words",
      footer.text().endswith("rows") and summary_strip.items()[0] == "33 421 folders")
table_host.close()


# ---- a cell of glyph buttons: a row's actions ---------------------------------------------------

from PySide6.QtCore import QEvent                                                  # noqa: E402
from PySide6.QtGui import QHelpEvent                                               # noqa: E402
from PySide6.QtWidgets import QToolTip                                             # noqa: E402

from app.ui.kit import (                                                          # noqa: E402
    ButtonCell, ButtonsCell, CellButton, buttons_width, icon_button_pixmap,
)

check("a cell's button says what it does, with a glyph the kit has",
      raises(lambda: CellButton("x", "copier", " "), ValueError)
      and raises(lambda: CellButton("x", "no-such-glyph", "Do it"), KeyError)
      and raises(lambda: ButtonsCell((), size="huge"), KeyError))
check("a cell of two keeps room for both, an empty slot too",
      ButtonsCell((CellButton("a", "copier", "A"), None)).width() == buttons_width(2)
      == 2 * theme.ICON_BUTTON["sm"][0] + theme.TABLE_BUTTONS_GAP)

SEND = CellButton("send", "copier", "Send to Copier")
MARK = CellButton("mark", "lock", "Mark [protected]…")
LOCKED = CellButton("locked", "lock", "[protected]", mark=True, tone="accent.hover")
OFF = CellButton("mark", "lock", "Renaming…", enabled=False)
ACTION_ROWS = [("Offered", (SEND, MARK)), ("Workshop", (SEND, None)), ("Protected", (SEND, LOCKED)),
               ("Renaming", (SEND, OFF))]


class Actions(TableModel):
    def cell(self, item, column):
        if column == 0:
            return item[0]
        if column == 1:
            return ButtonCell("Go")
        return ButtonsCell(item[1])


actions = Actions([Column("Wallpaper", None), Column("", 60, sortable=False),
                   Column("", buttons_width(2), "right", sortable=False)], ACTION_ROWS)
check("a screen reader hears what the buttons do",
      actions.data(actions.index(0, 2)) == "Send to Copier · Mark [protected]…"
      and actions.data(actions.index(1, 2)) == "Send to Copier")
acting = Table()
acting.setModel(actions)
acting_host = Host(700, 420)
acting_host.column.addWidget(acting)
acting_host.show()
QApplication.processEvents()
spans = acting.column_spans()


def box_of(row: int, slot: int):
    """Where a row's button in a slot is drawn, or None for an empty slot."""
    left, width = spans[2]
    middle = acting.rowViewportPosition(row) + acting.rowHeight(row) / 2
    value = actions.cell(actions.item_at(row), 2)
    boxes = acting._delegate.buttons_boxes(value, left, left + width, middle, Qt.AlignRight)
    found = [box for button, box in boxes if button is value.buttons[slot]]
    return found[0] if found else None


check("the slots sit against the cell's right edge, each in the same place on every row",
      box_of(0, 1).right() == spans[2][0] + spans[2][1]
      and box_of(0, 0).left() == box_of(1, 0).left() and box_of(1, 1) is None)
check("a click on one names its row, its column and its key",
      acting.action_at(box_of(0, 0).center()) == (0, 2, "send")
      and acting.action_at(box_of(0, 1).center()) == (0, 2, "mark"))
left, width = spans[2]
check("an empty slot, a mark and a button that is off are no buttons",
      acting.action_at(QPointF(left + width - 8, box_of(1, 0).center().y())) is None
      and acting.action_at(box_of(2, 1).center()) is None
      and acting.action_at(box_of(3, 1).center()) is None
      and acting.action_at(box_of(3, 0).center()) == (3, 2, "send"))
go = acting.button_at(QPointF(spans[1][0] + 4, box_of(0, 0).center().y()))
check("a ButtonCell beside it is found as before", go == (0, 1)
      and acting.action_at(QPointF(spans[1][0] + 4, box_of(0, 0).center().y())) is None)
check("at rest a row's glyphs are quiet, faded when off",
      acting.action_look(0, 2, SEND) == ("default", "text.lo")
      and acting.action_look(3, 2, OFF) == ("disabled", None))
acting._hover_to(0)
acting._set_hot_button((0, 2, "send"))
check("on the row under the pointer they come up, and the one under it lights",
      acting.action_look(0, 2, MARK) == ("default", None)
      and acting.action_look(0, 2, SEND) == ("hover", None))
acting._set_hot_button(None)
check("their look is drawn once and kept",
      icon_button_pixmap("copier", "hover") is icon_button_pixmap("copier", "hover")
      and icon_button_pixmap("copier", "hover") is not icon_button_pixmap("copier", "default")
      and icon_button_pixmap("copier", ink="text.lo").size() == QSize(22, 22))
acted: list = []
row_clicks: list = []
activations: list = []
acting.action_clicked.connect(lambda *a: acted.append(a))
acting.clicked.connect(lambda index: row_clicks.append(index.row()))
acting.doubleClicked.connect(lambda index: activations.append(index.row()))
acting.activated.connect(lambda index: activations.append(index.row()))
QTest.mouseClick(acting.viewport(), Qt.LeftButton, Qt.NoModifier, box_of(0, 1).center().toPoint())
check("clicking it acts, and is no click on the row",
      acted == [(0, 2, "mark")] and row_clicks == [] and acting.selected_items() == [])
QTest.mouseClick(acting.viewport(), Qt.LeftButton, Qt.NoModifier, box_of(2, 1).center().toPoint())
check("a click on a mark is a click on the row", acted == [(0, 2, "mark")] and row_clicks == [2])
acted.clear()
twice = box_of(1, 0).center().toPoint()
QTest.mouseClick(acting.viewport(), Qt.LeftButton, Qt.NoModifier, twice)
QTest.mouseDClick(acting.viewport(), Qt.LeftButton, Qt.NoModifier, twice)  # the second press
QTest.mouseRelease(acting.viewport(), Qt.LeftButton, Qt.NoModifier, twice)
check("a double-click on one presses it twice, as a button, and never activates the row",
      acted == [(1, 2, "send"), (1, 2, "send")] and activations == [])
tip_at = box_of(0, 1).center().toPoint()
QApplication.sendEvent(acting.viewport(), QHelpEvent(QEvent.ToolTip, tip_at,
                                                     acting.viewport().mapToGlobal(tip_at)))
check("under the pointer, its tool tip says what it does", QToolTip.text() == "Mark [protected]…")
tip_at = box_of(2, 1).center().toPoint()
QApplication.sendEvent(acting.viewport(), QHelpEvent(QEvent.ToolTip, tip_at,
                                                     acting.viewport().mapToGlobal(tip_at)))
check("and so does a mark", QToolTip.text() == "[protected]")
QToolTip.hideText()
check("the table draws them", drawn(acting))
acting_host.close()


# ---- a cell that shows a state of the cycle ---------------------------------------------------------

from app.ui.kit import StateCell                                                  # noqa: E402

RESET = CellButton("reset", "refresh", "Reset this wallpaper")
STATE_ROWS = [("Cedar", StateCell("not", 0, "Not shown", "5 left")),
              ("Lantern", StateCell("partly", 0.35, "Partly", "13 left", RESET)),
              ("Drift", StateCell("used", 1, "Used up", "0 left", RESET)),
              ("Signal", StateCell("unknown", 0, "Counting", "")),
              ("Busy", StateCell("used", 1, "Used up", "0 left",
                                 CellButton("reset", "refresh", "Waits for run 65", enabled=False)))]


class States(TableModel):
    def cell(self, item, column):
        return item[column]


check("a StateCell refuses a state the kit has no mark for",
      raises(lambda: StateCell("half", 0, "Half", ""), ValueError))
states = States([Column("Folder", None), Column("Remaining", 130)], STATE_ROWS)
check("a screen reader hears its word and what is left",
      [states.data(states.index(r, 1), Qt.AccessibleTextRole) for r in (1, 3)]
      == ["Partly, 13 left", "Counting"])
stated = Table()
stated.setModel(states)
stated.set_row_height(38)
stated_host = Host(560, 640)
stated_host.column.addWidget(stated)
stated_host.show()
QApplication.processEvents()
state_left, state_width = stated.column_spans()[1]


def reset_at(row: int) -> QPointF:
    """The middle of the button at the cell's right end."""
    return QPointF(state_left + state_width - theme.ICON_BUTTON["md"][0] / 2,
                   stated.rowViewportPosition(row) + stated.rowHeight(row) / 2)


check("its button is at the cell's right end, and only where there is one that is on",
      [stated.action_at(reset_at(r)) for r in range(5)]
      == [None, (1, 1, "reset"), (2, 1, "reset"), None, None])
acted.clear()
row_clicks.clear()
stated.action_clicked.connect(lambda *a: acted.append(a))
stated.clicked.connect(lambda index: row_clicks.append(index.row()))
QTest.mouseClick(stated.viewport(), Qt.LeftButton, Qt.NoModifier, reset_at(1).toPoint())
check("a click on it is its own and not the row's",
      acted == [(1, 1, "reset")] and row_clicks == [] and stated.selected_items() == [])
QTest.mouseClick(stated.viewport(), Qt.LeftButton, Qt.NoModifier,
                 QPointF(state_left + 30, reset_at(1).y()).toPoint())
check("a click on the words is the row's", acted == [(1, 1, "reset")] and row_clicks == [1])
acted.clear()
stated.setFocus()
for r in range(5):
    stated.setCurrentIndex(states.index(r, 0))
    QTest.keyClick(stated, Qt.Key_R, Qt.ControlModifier)
check("Ctrl+R presses the current row's, where there is one that is on",
      acted == [(1, 1, "reset"), (2, 1, "reset")])
stated.clearSelection()
tip_at = reset_at(4).toPoint()
QApplication.sendEvent(stated.viewport(), QHelpEvent(QEvent.ToolTip, tip_at,
                                                     stated.viewport().mapToGlobal(tip_at)))
check("its tool tip says what it does, or why it is off", QToolTip.text() == "Waits for run 65")
QToolTip.hideText()
stated._hover_to(-1)
stated._set_hot_button(None)
QApplication.processEvents()


def ink(image: QImage, area: QRect) -> list[int]:
    """The lines of `area` with something drawn on them."""
    return [y for y in range(area.top(), area.bottom() + 1)
            if len({image.pixel(x, y) for x in range(area.left(), area.right() + 1)}) > 1]


def button_area(row: int) -> QRect:
    side = theme.ICON_BUTTON["md"][0]
    middle = reset_at(row).toPoint()
    return QRect(middle.x() - side // 2, middle.y() - side // 2, side, side)


rested = stated.viewport().grab().toImage()
check("at rest the button is there to be seen, quiet as a row's buttons are",
      ink(rested, button_area(1)) and stated.action_look(1, 1, RESET) == ("default", "text.lo"))
stated._hover_to(1)
stated._set_hot_button(stated.action_at(reset_at(1)))
check("under the pointer it lights, with the hand",
      stated.action_look(1, 1, RESET) == ("hover", None)
      and stated.viewport().cursor().shape() == Qt.PointingHandCursor
      and stated.viewport().grab().toImage().copy(button_area(1)) != rested.copy(button_area(1)))
stated._hover_to(-1)
stated._set_hot_button(None)
for tall in (38, 250):
    stated.set_row_height(tall)
    QApplication.processEvents()
    image = stated.viewport().grab().toImage()
    area = QRect(round(state_left), stated.rowViewportPosition(1), round(state_width), tall)
    lines = ink(image, area)
    check(f"in a row {tall} px high it is drawn whole, about the middle ({lines[0] - area.top()}"
          f"–{lines[-1] - area.top()})",
          lines[0] >= area.top() + 3 and lines[-1] <= area.bottom() - 3
          and abs((lines[0] + lines[-1]) / 2 - area.center().y()) <= 3
          and stated.action_at(reset_at(1)) == (1, 1, "reset"))


class Calls:
    """A painter that writes down what is asked of it."""

    def __init__(self, painter):
        self._painter, self.made = painter, []

    def __getattr__(self, name):
        self.made.append(name)
        return getattr(self._painter, name)


def calls_for(value) -> list[str]:
    model = States([Column("", 130)], [(value,)])
    canvas = QImage(130, 38, QImage.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    calls = Calls(painter)
    stated._delegate.begin(1.0)
    stated._delegate._paint_whole(calls, QRect(0, 0, 130, 38), model, model.item_at(0), (value,),
                                  [(0.0, 130.0)], None, None, False, None)
    painter.end()
    return calls.made


check("cells without a state cost the calls they did",
      [calls_for(v) for v in ("Plain", Cell("Name", sub="note"), ButtonsCell((SEND, MARK)))]
      == [["setFont", "setPen", "drawText"], ["setFont", "setPen", "drawText"] * 2, ["drawPixmap"] * 2])
check("and one with a state is two copies and two lines of words",
      calls_for(STATE_ROWS[1][1])
      == ["drawPixmap", "setFont", "setPen", "drawText", "setFont", "setPen", "drawText", "drawPixmap"])


def words_middle(meta: str) -> float:
    """How far down a 38 px cell the middle of a state's words is."""
    model = States([Column("", 130)], [(StateCell("used", 1, "HHH", meta),)])
    canvas = QImage(130, 38, QImage.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    stated._delegate.begin(1.0)
    stated._delegate._paint_whole(painter, QRect(0, 0, 130, 38), model, model.item_at(0),
                                  model.item_at(0), [(0.0, 130.0)], None, None, False, None)
    painter.end()
    lines = ink(canvas, QRect(theme.STATE_MARK + theme.STATE_GAP, 0, 100, 38))
    return (lines[0] + lines[-1]) / 2


check(f"a state with no second line has its word in the middle ({words_middle('')})",
      abs(words_middle("") - 18.5) <= 2 and abs(words_middle("") - words_middle("HHH")) <= 2)
stated_host.close()


# ---- the filters by state in the line over a table --------------------------------------------------

strip = TableSummary(["34 200 folders", "8 204 never used", "14.7 TB"])
strip_host = Host(1000, 160)
strip_host.column.addWidget(strip)
strip_host.show()
strip_host.activateWindow()
QApplication.processEvents()
plain_strip = strip.grab().toImage()
plain_height = strip.sizeHint().height()
FILTERS = [("not", "not", "21 760 not shown", "Show only these"),
           ("partly", "partly", "150 partly", "Show only these"),
           ("used", "used", "12 290 used up", "Show only these")]
picks: list = []
strip.state_picked.connect(picks.append)
strip.set_items(["34 200 folders", "14.7 TB"], FILTERS)
QApplication.processEvents()
from app.ui.kit.buttons import StateToggle                                        # noqa: E402

toggles = sorted(strip.findChildren(StateToggle), key=lambda b: b.x())
facts = [w for w in strip._labels if not w.isHidden()]
check("the filters stand after the headline and before the other facts",
      [b.text() for b in toggles] == [f[2] for f in FILTERS]
      and facts[0].geometry().right() < toggles[0].x()
      and toggles[-1].geometry().right() < facts[1].x() and strip.items() == ["34 200 folders", "14.7 TB"])
check("which end where the table's cells do",
      facts[1].geometry().right() + 1 == strip.width() - theme.TABLE_PAD
      and facts[1].contentsMargins().right() == 0)
check("each says what it does, and none is picked", all(b.toolTip() == "Show only these" for b in toggles)
      and strip.picked() == "" and picks == [])
QTest.mouseClick(toggles[0], Qt.LeftButton)
check("a click picks one", strip.picked() == "not" and picks == ["not"] and toggles[0].isChecked())
QTest.mouseClick(toggles[2], Qt.LeftButton)
check("another takes its place", strip.picked() == "used" and picks == ["not", "used"]
      and [b.isChecked() for b in toggles] == [False, False, True])
QTest.mouseClick(toggles[2], Qt.LeftButton)
check("and a second click clears it", strip.picked() == "" and picks == ["not", "used", ""]
      and not any(b.isChecked() for b in toggles))
picks.clear()
strip.pick("partly")
strip.pick("partly")
check("a page can pick one too, said once", picks == ["partly"] and strip.picked() == "partly"
      and toggles[1].isChecked())
check("but not one that is not there", raises(lambda: strip.pick("half"), KeyError))
strip.set_items(["34 200 folders", "14.7 TB"], [(k, s, t + "!", tip) for k, s, t, tip in FILTERS])
check("new counts keep the pick, and the very buttons", strip.picked() == "partly" and picks == ["partly"]
      and toggles[1].isChecked() and toggles[1].text() == "150 partly!")
toggles[0].setFocus(Qt.TabFocusReason)
order = []
for _ in toggles:
    order.append(QApplication.focusWidget())
    QTest.keyClick(QApplication.focusWidget(), Qt.Key_Tab)
check("Tab goes through them in order", order == toggles)
toggles[0].setFocus(Qt.TabFocusReason)
QApplication.processEvents()
around = QRect(toggles[0].mapTo(strip_host, toggles[0].rect().topLeft()), toggles[0].size()).adjusted(-2, -2, 2, 2)
ringed = strip_host.grab().toImage().copy(around)
check("with the ring round the one that has the keyboard", toggles[0].focus_visible())
picks.clear()
QTest.keyClick(toggles[0], Qt.Key_Space)
QTest.keyClick(toggles[0], Qt.Key_Space)
check("and Space presses it, and presses it off", picks == ["not", ""])
toggles[0].clearFocus()
QApplication.processEvents()
bare_edge = strip_host.grab().toImage().copy(around)
check("a ring drawn outside the button, not cut by the line",
      all(ringed.pixel(around.width() // 2, y) != bare_edge.pixel(around.width() // 2, y)
          for y in (0, around.height() - 1)))
strip.pick("used")
strip.set_states_enabled(False)
picks.clear()


def strength(button) -> int:
    """The alpha of the strongest pixel of its mark."""
    mark = button._glyph(theme.color("text.mid")).toImage()
    return max(mark.pixelColor(x, y).alpha() for x in range(mark.width())
               for y in range(mark.height()))


wait_for(lambda: False, 300)            # the fill has eased in
check("switched off, the one that is on still looks on",
      toggles[0].grab().toImage().pixelColor(4, 12)
      != toggles[2].grab().toImage().pixelColor(4, 12))
dimmed = strength(toggles[0])
strip.set_states_enabled(True)
check(f"and its mark is dimmed as its words are ({dimmed} of {strength(toggles[0])})",
      dimmed < 0.5 * strength(toggles[0]))
strip.set_states_enabled(False)
QTest.mouseClick(toggles[0], Qt.LeftButton)
check("switched off together they take no click", picks == [] and not any(b.isEnabled() for b in toggles))
strip.set_items(["—"], [("not", "unknown", "not shown", "Counting"), ("used", "unknown", "used up", "Counting")])
check("and stay off through new items", [b.isEnabled() for b in toggles] == [False] * 3
      and [b.isHidden() for b in toggles] == [False, False, True] and strip.picked() == "used")
strip.set_states_enabled(True)
check("until switched on", toggles[0].isEnabled())
picks.clear()
strip.set_items(["34 200 folders", "8 204 never used", "14.7 TB"])
strip.setFocus()
QApplication.processEvents()
check("a pick whose filter goes away is cleared, and said", strip.picked() == "" and picks == [""])
check("without filters the line is the line it was",
      strip.sizeHint().height() == plain_height and strip.grab().toImage() == plain_strip)
strip_host.close()


# ---- thumbnails: local previews ----------------------------------------------------------------------

cache = scratch / "cache"
loader = ThumbLoader(local_root=cache)
arrived: dict = {}
loader.local_done.connect(lambda key, image: arrived.__setitem__(key, image))
folder = scratch / "wallpaper_a"
folder.mkdir()
solid_image(folder / "preview.png", "#ff0000", QSize(640, 360))
loader.request_local("a", str(folder), QSize(120, 68))
check("a folder's preview is read on a worker and arrives by signal",
      wait_for(lambda: "a" in arrived) and not arrived["a"].isNull())
check("fitted into the box asked for", arrived["a"].width() <= 120 and arrived["a"].height() <= 68)
found = thumbs.find_preview(str(folder))
kept = thumbs.cache_file(cache, *found)
check("and kept in the cache under its path, time and size", kept.exists()
      and kept.parent.parent == cache)
check("a key is asked for once until the loader is retargeted",
      not loader.request_local("a", str(folder)))
# prove the cache is read: replace the kept still with another colour, and
# see that colour come back
solid_image(kept, "#0000ff", QSize(64, 36))
loader.retarget_local()
arrived.clear()
loader.request_local("a", str(folder))
check("an unchanged preview comes from the cache",
      wait_for(lambda: "a" in arrived) and arrived["a"].pixelColor(5, 5).blue() > 200)
os.utime(folder / "preview.png", ns=(time.time_ns(), time.time_ns() + 10_000_000_000))
loader.retarget_local()
arrived.clear()
loader.request_local("a", str(folder))
check("a preview whose time changed is read again",
      wait_for(lambda: "a" in arrived) and arrived["a"].pixelColor(5, 5).red() > 200)
fresh = thumbs.cache_file(cache, *thumbs.find_preview(str(folder)))
check("into a new still, and the old one is gone", fresh != kept and fresh.exists()
      and not kept.exists())
bare = scratch / "wallpaper_bare"
bare.mkdir()
(bare / "project.json").write_text("{}", encoding="utf-8")
loader.request_local("bare", str(bare))
check("a folder with no preview answers with nothing",
      wait_for(lambda: "bare" in arrived) and arrived["bare"].isNull())
loader.request_local("missing", str(scratch / "not-there"))
check("and so does a folder that is not there",
      wait_for(lambda: "missing" in arrived) and arrived["missing"].isNull())


def two_frame_gif() -> bytes:
    """A black frame, then a white one: a wallpaper that fades in."""
    head = (b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff"
            b"!\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00")
    frame = b"!\xf9\x04\x04\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02"
    return head + frame + b"D\x01\x00" + frame + b"L\x01\x00" + b";"


gif_folder = scratch / "wallpaper_gif"
gif_folder.mkdir()
(gif_folder / "preview.gif").write_bytes(two_frame_gif())
solid_image(gif_folder / "preview.jpg", "#00ff00")
loader.request_local("gif", str(gif_folder))
check("a GIF is preferred, and its first bright frame is the still",
      wait_for(lambda: "gif" in arrived) and arrived["gif"].pixelColor(0, 0).lightness() > 240)
loader.stop()

thumb = Thumb("row", loader=ThumbLoader(local_root=cache))
thumb_host = Host(300, 200)
thumb_host.column.addWidget(thumb)
thumb_host.show()
check("a Thumb with nothing is the placeholder", thumb.state() == "placeholder" and drawn(thumb))
thumb.set_source(str(folder))
check("given a folder it loads, then shows the picture",
      thumb.state() == "loading" and wait_for(lambda: thumb.state() == "image"))
thumb.set_source(str(bare))
check("and a folder with none is the placeholder again",
      wait_for(lambda: thumb.state() == "placeholder"))
check("sizes are the design's", raises(lambda: Thumb("poster"), KeyError)
      and Thumb("card").size() == QSize(100, 100) and Thumb("wide").size() == QSize(200, 200))
thumb_host.close()

animated_host = Host(500, 650)
animated_thumb = Thumb("wide", animated=True, loader=ThumbLoader(local_root=cache))
animated_host.column.addWidget(animated_thumb)
animated_host.show()
animated_thumb.set_source(str(gif_folder))
check("a monitor preview plays its GIF", wait_for(lambda: animated_thumb._movie is not None))
frames = []
if animated_thumb._movie is not None:
    animated_thumb._movie.frameChanged.connect(frames.append)
check("the preview advances through frames", wait_for(lambda: len(set(frames)) > 1))
animated_host.hide()
check("a hidden monitor releases its player", animated_thumb._movie is None)
animated_host.show()
check("showing the monitor starts its player again", wait_for(lambda: animated_thumb._movie is not None))
animated_thumb.set_source(str(folder))
check("a different wallpaper stops the old GIF", animated_thumb._movie is None
      and wait_for(lambda: animated_thumb.state() == "image"))
animated_thumb.set_source(str(gif_folder))
check("returning to the GIF starts a fresh player", wait_for(lambda: animated_thumb._movie is not None))
animated_host.close()

scroll_model = Rows([Column("#", 32), Column("Wallpaper", min_width=450), Column("Author", 220)])
scroll_model.set_rows([(0, "Wallpaper", "Author", 0)])
scroll_table = Table()
scroll_table.setModel(scroll_model)
scroll_host = Host(500, 300)
scroll_host.column.addWidget(scroll_table)
scroll_host.show()
wait(30)
before_scroll = scroll_table.column_spans()[1][0]
scroll_table.horizontalScrollBar().setValue(100)
wait(30)
check("horizontal scrolling moves cached column coordinates with the header",
      scroll_table.horizontalScrollBar().value() == 100
      and scroll_table.column_spans()[1][0] == before_scroll - 100)
scroll_host.close()


# ---- a table of thumbs: only the rows on screen, and nothing on the GUI thread ------------------------

# enough folders that the middle of the table shows previews the top did not
folders = []
for i in range(200):
    f = scratch / f"library_{i:03d}"
    f.mkdir()
    solid_image(f / ("preview.jpg" if i % 2 else "preview.png"), "#446688")
    folders.append(str(f))


class Library(TableModel):
    def thumb_source(self, item):
        return folders[item[0] % len(folders)]

    def cell(self, item, column):
        return (item[1], item[2])[column]


library_rows = [(i, f"folder_{i:05d}", ("scene", "video", "web")[i % 3]) for i in range(BIG)]
library = Library([Column("Folder", None, thumb="row"), Column("Type", 60)], library_rows)
thumb_loader = ThumbLoader(local_root=scratch / "table-cache")

GUARDED = [(os, "stat"), (os, "lstat"), (os, "scandir"), (os, "listdir"), (os.path, "isdir"),
           (os.path, "isfile"), (os.path, "exists"), (Path, "stat"), (Path, "exists"),
           (Path, "is_dir"), (Path, "iterdir")]
on_gui_thread: list = []
originals = {}


def guard(owner, name):
    real = getattr(owner, name)
    originals[(owner, name)] = real

    def guarded(*args, **kwargs):
        if threading.current_thread() is threading.main_thread():
            on_gui_thread.append(f"{getattr(owner, '__name__', owner)}.{name}")
            raise OSError(f"{name} called on the GUI thread")
        return real(*args, **kwargs)
    setattr(owner, name, guarded)


for owner, name in GUARDED:
    guard(owner, name)
try:
    check("the guard does catch a GUI-thread call",
          raises(lambda: os.path.isdir(folders[0]), OSError)
          and raises(lambda: Path(folders[0]).exists(), OSError) and len(on_gui_thread) == 2)
    on_gui_thread.clear()
    library_table = Table(loader=thumb_loader)
    library_table.setModel(library)
    watched = PathField()
    shown = Host(900, 560)
    shown.column.addWidget(watched)
    shown.column.addWidget(library_table)
    shown.show()
    watched.set_path(folders[0])
    check("with the disk off limits to the GUI thread, the folder is still checked",
          wait_for(lambda: watched.valid() is True))
    on_screen = {library.thumb_source(library.item_at(r)) for r in library_table.visible_rows()}
    check("and the thumbs of the rows on screen arrive",
          wait_for(lambda: all(library_table.thumb_state(s)[0] == "image" for s in on_screen)))
    check("having been asked for those rows and no others",
          set(thumb_loader.asked_local()) == on_screen)
    library_table.verticalScrollBar().setValue(library_table.verticalScrollBar().maximum() // 2)
    wait(Table.THUMB_SETTLE + 60)
    now_shown = {library.thumb_source(library.item_at(r)) for r in library_table.visible_rows()}
    check("after a scroll, the new rows are asked for and the queue is dropped",
          now_shown.isdisjoint(on_screen) and set(thumb_loader.asked_local()) == now_shown)
    wait_for(lambda: all(library_table.thumb_state(s)[0] == "image" for s in now_shown))
    library_table.viewport().repaint()
    QApplication.processEvents()
finally:
    for (owner, name), real in originals.items():
        setattr(owner, name, real)
check(f"no file-system call was made on the GUI thread ({len(on_gui_thread)} were)",
      on_gui_thread == [])
thumb_loader.stop()
shown.close()

check("the kit exports what the pages will use",
      all(hasattr(kit, name) for name in kit.__all__))
check("the stylesheet's new rules all resolve", not theme.unresolved(theme.stylesheet()))

host.close()
print()
print("PASSED %d/%d" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
