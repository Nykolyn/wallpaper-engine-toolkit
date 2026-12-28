"""The Rotator page's cycle: the card, what the next run is to it, each wallpaper's
state in the tables and the filter by state.

    .venv\\Scripts\\python.exe tests\\test_cycle_page.py

The words are tested through plain functions on made-up counts, the states of the
page on its fixtures, and that the numbers agree on folders made here; so are both
resets, their questions and what a run then does. No Steam, no Wallpaper Engine.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="wallpaper_cycle_page_test_"))
# Before any app module: the data folder resolves when they are imported.
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"))
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QEvent, Qt                                      # noqa: E402
from PySide6.QtGui import QKeyEvent                                        # noqa: E402
from PySide6.QtTest import QTest                                           # noqa: E402
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget           # noqa: E402

app = QApplication(sys.argv)

from app import services, theme                                            # noqa: E402
from app.engines.library_index import LibraryIndex                         # noqa: E402
from app.engines.multipliers import MultiplierStore                        # noqa: E402
from app.engines.rotator import config as rc                               # noqa: E402
from app.engines.rotator.config import Config, History, RunRecord          # noqa: E402
from app.engines.rotator.core import Tally, split_batch                    # noqa: E402
from app.pages import cycle_ui                                             # noqa: E402
from app.pages import rotator as page_module                               # noqa: E402
from app.pages.cycle_ui import badge, batch_size, next_note, question_note, state_of  # noqa: E402
from app.pages.multiplier_ui import MultiplierEdits                        # noqa: E402
from app.pages.rotator import (                                            # noqa: E402
    LIBRARY_MULTIPLIER, LIBRARY_REMAINING, NextRunFacts, RotatorPage, read_facts,
)
from app.services import snapshot as snapshot_module                       # noqa: E402
from app.ui.kit import Cell, ConfirmDialog, format as fmt, paths           # noqa: E402
from fake_favorites import FakeFavorites                                   # noqa: E402

theme.apply(app)
real_compute, snapshot_module.compute = snapshot_module.compute, lambda keys, data_dir: {}
NB = fmt.NBSP
results: list[bool] = []


def check(words: str, ok) -> None:
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + words)


def wait_for(condition, ms: int = 20_000) -> bool:
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    return bool(condition())


def tally(ordinary, multiplied, left=0, appearances=0, stuck=0) -> Tally:
    """Each a list of (favorites, others): ordinary not shown and used up; with a
    Multiplier not shown, partly and used up."""
    cells = Counter()
    for has, states, pairs in ((False, ("not", "used"), ordinary),
                               (True, ("not", "partly", "used"), multiplied)):
        for state, (marked, plain) in zip(states, pairs):
            cells[has, state, True], cells[has, state, False] = marked, plain
    return Tally(cells, left, appearances, stuck)


# The library of the approved mock-up: 34 400 wallpapers, 4 775 of them favorites.
MIDWAY = tally([(3149, 18491), (1586, 10874)], [(16, 104), (20, 130), (4, 26)], 3180, 4200)
LAST = tally([(12, 28), (4723, 29337)], [(3, 19), (10, 18), (27, 223)], 310, 4200)
COMPLETE = tally([(0, 0), (4735, 29365)], [(0, 0), (10, 28), (30, 232)], 260, 4200)
FRESH = tally([(4735, 29365), (0, 0)], [(40, 260), (0, 0), (0, 0)], 4200, 4200)


def note_of(t: Tally, count: int = 200, **shares):
    return next_note(split_batch(Config(count=count, **shares), t), t, 65, count)


def asked_of(t: Tally, count: int = 200, **shares):
    return question_note(split_batch(Config(count=count, **shares), t), t, 65, count)


print("-- what the next run is to the cycle --")
split = split_batch(Config(count=200), LAST)
check("the last batch, its size and the way out", note_of(LAST) == (
    "info", "Run 65 ends this cycle with 90–95 wallpapers, not 200: the 90 left, and favorites.", True)
    and batch_size(split) == "90–95" and badge(split, LAST) == "Last of the cycle")
check("midway there is nothing to say", note_of(MIDWAY) == ("", "", False)
      and badge(split_batch(Config(count=200), MIDWAY), MIDWAY) == ""
      and batch_size(split_batch(Config(count=200), MIDWAY)) == "200")
check("a new cycle, which offers no other", note_of(COMPLETE) == (
    "info", "Every wallpaper has been shown: run 65 begins a new cycle by itself.", False)
    and badge(split_batch(Config(count=200), COMPLETE), COMPLETE) == "First of a new cycle")
check("the question adds what is dropped", asked_of(COMPLETE) == (
    "info", "Every wallpaper has been shown: run 65 begins a new cycle by itself. "
            "The 260 appearances that large Multipliers had left are dropped."))
check("and otherwise says the same", asked_of(LAST) == note_of(LAST)[:2]
      and asked_of(MIDWAY) == ("", ""))
stuck = tally([(1, 1), (4734, 29364)], [(0, 0), (0, 0), (40, 260)], 0, 4200, stuck=2)
check("some that could not be moved do not hold the cycle open, and are not called shown",
      note_of(stuck)[1] == "Every wallpaper that could be moved has been shown: run 65 begins a "
                           "new cycle by itself. 2 could not be moved.")
check("nothing was shown yet", badge(split_batch(Config(count=200), FRESH), FRESH) == "First of the cycle"
      and note_of(FRESH) == ("", "", False))
every = {"favorite_share": 60, "multiplier_share": 40}
check("shares that fill the batch", note_of(MIDWAY, **every) == (
    "warn", "The shares fill the whole batch: the rest gets no place, and this cycle may never end.",
    False))
both = asked_of(COMPLETE, **every)
check("and when a new cycle begins as well, the question says both", both[0] == "warn"
      and "begins a new cycle by itself. The shares fill" in both[1] and both[1].endswith("are dropped."))
ending = tally([(5, 0), (4730, 29365)], [(0, 0), (0, 100), (40, 160)], 500, 4200)
wide = {"favorite_share": 90, "multiplier_share": 10}
split = split_batch(Config(count=200, **wide), ending)
check("shares that fill the batch do not hold open a cycle that this run ends", split.full and split.last
      and badge(split, ending) == "Last of the cycle"
      and note_of(ending, **wide)[1].startswith("Run 65 ends this cycle with ")
      and asked_of(ending, **wide) == note_of(ending, **wide)[:2])
small = tally([(0, 0), (20, 80)], [(0, 0), (0, 0), (0, 0)])
check("a library that fits in one batch is no news",
      note_of(small) == ("neutral", "Every run shows the whole library and begins a new cycle.", False))
one_new = tally([(0, 1), (0, 99)], [(0, 0), (0, 0), (0, 0)])
check("but one new in it, with the rest used up, is a run of one",
      note_of(one_new)[1] == "Run 65 ends this cycle with 1 wallpaper, not 200: the 1 left.")
lone = tally([(0, 870), (0, 33000)], [(0, 0), (100, 0), (206, 0)], 550, 2400)
check("a batch that may come out whole is not called short", note_of(lone, 1000)[:2] == (
    "info", f"The batch may be short: 970–1{NB}000 wallpapers."))
check("an empty library says nothing", note_of(tally([], [])) == ("", "", False)
      and badge(split_batch(Config(count=200), tally([], [])), tally([], [])) == "")
check("a state is by what is left of the Multiplier",
      [state_of(*n) for n in ((1, 1), (1, 0), (20, 20), (20, 13), (20, 0))]
      == ["not", "used", "not", "partly", "used"])

# ==== the card ==================================================================================

print("-- the card --")
card = cycle_ui.CycleCard()


def shown(t: Tally, runs: int = 64, **shares) -> dict:
    card.show_cycle(t, split_batch(Config(count=200, **shares), t), runs, 200)
    return card.texts()


said = shown(MIDWAY)
check("how far it is, and by kind", (said["count"], said["ring"], said["sentence"], said["line"]) == (
    f"12{NB}640 / 34{NB}400", "37%", "shown this cycle", "at least 109 more runs of 200")
    and said["ordinary"] == (f"21{NB}640", "—", f"12{NB}460")
    and said["multiplied"] == ("120", "150", "30")
    and said["appearances"] == f"3{NB}180 of 4{NB}200 appearances left"
    and said["favorites"] == f"1{NB}610 of 4{NB}775 shown")
check("the runs so far stand beside Reset", (said["why"], said["reset"]) == ("64 runs", True))
said = shown(LAST)
check("one run is left, for certain, and never 100 % before the end",
      (said["line"], said["ring"]) == ("1 more run", "99%"))
check("also when the shares fill the batch", shown(ending, **wide)["line"] == "1 more run")
said = shown(COMPLETE)
check("all shown", said["line"] == "the next run begins a new cycle" and card.ring.state() == "done")
said = shown(stuck)
check("all but what could not be moved", said["line"] == "the next run begins a new cycle"
      and card.ring.state() != "done" and said["ring"] == "99%")
said = shown(FRESH, 0)
check("nothing shown, nothing to reset", (said["count"], said["line"], said["why"], said["reset"])
      == (f"0 / 34{NB}400", "at least 172 runs of 200", "nothing to reset", False))
check("shares that fill the batch give no number of runs",
      shown(MIDWAY, **every)["line"] == "no end in sight: see the shares")
shown(MIDWAY)
card.set_waiting("waits for run 65", 65)
said = card.texts()
check("a run under way: the numbers from before it, and no reset, with the reason",
      (said["why"], said["reset"], said["sentence"]) == ("waits for run 65", False, "shown before run 65"))
card.set_waiting()
check("and afterwards as before", (card.texts()["why"], card.texts()["reset"]) == ("64 runs", True))
card.show_counting(64)
said = card.texts()
check("being counted: no number", (said["count"], said["sentence"], said["why"], said["reset"])
      == ("— / —", "Counting 64 runs…", "counting", False) and set(said["ordinary"]) == {""})
told: list = []
for name in ("reset_wanted", "new_cycle_wanted", "again_wanted", "folder_wanted"):
    getattr(card, name).connect(lambda name=name: told.append(name))
card.show_problem(cycle_ui.HISTORY_UNREAD, detail="history.json: line 1")
said = card.texts()
check("not readable: no numbers, no reset, and why", (said["count"], said["ring"], said["reset"], said["line"])
      == ("— / —", "—", False, "no run and no reset until it is") and said["ordinary"] == ()
      and said["problem"].startswith("The run history could not be read"))
card.problem.link_clicked.emit("again")
card.problem.link_clicked.emit("folder")
card.show_problem(cycle_ui.LOST, lost=True)
said = card.texts()
check("a lost cycle offers a new one", (said["line"], card.problem.tone(), said["reset"])
      == ("no run until it is", "warn", False))
card.problem.link_clicked.emit("new")
shown(MIDWAY)
card.reset.click()
check("each way on says so", told == ["again_wanted", "folder_wanted", "new_cycle_wanted", "reset_wanted"])
check("and the numbers come back", card.texts()["count"] == f"12{NB}640 / 34{NB}400"
      and card.texts()["problem"] == "" and card.texts()["ring"] == "37%")
card.deleteLater()

# ==== the question before a reset ==================================================================

print("-- the question before a reset --")


def counts(t: Tally, count: int = 200, **shares) -> dict:
    """What the page hands over: the tally, and the batch as it is set."""
    return {"tally": t, "split": split_batch(Config(count=count, **shares), t), "count": count}


def question_for(t: Tally | None, count: int = 200) -> cycle_ui.ResetQuestion:
    made = cycle_ui.ResetQuestion()
    if t is not None:
        made.show_cycle(counts(t, count), Config(count=count))
    return made


ENDS = "No folder moves. Multipliers, favorites and the runs in the history stay. This cannot be undone."
q = question_for(MIDWAY)
said = q.texts()
check("both groups ticked: a new cycle, how many, and Now and After", (
    said["title"], said["body"], said["confirm"], said["enabled"]) == (
    "Start a new cycle?", f"12{NB}640 wallpapers go back to their Multiplier and count as not shown.",
    f"Reset 12{NB}640 wallpapers", True)
    and said["now"] == (f"12{NB}640", "109", "200") and said["after"] == ("0", "172", "200")
    and said["note"] == ENDS and q.chosen() == (True, True))
check("each group says what of it changes", said["groups"] == [
    (True, True, f"12{NB}460", f"12{NB}460 used up: Remaining 0 goes back to 1"),
    (True, True, "180", f"150 partly shown and 30 used up: 1{NB}020 appearances come back")])
ticks = {}
for name, first, second in (("ordinary", True, False), ("multiplied", False, True), ("none", False, False)):
    for box, on in zip(q.boxes, (first, second)):
        box.setChecked(on)
    ticks[name] = {**q.texts(), "chosen": q.chosen()}
said = ticks["ordinary"]
check("ordinary alone", (said["title"], said["confirm"], said["after"], said["chosen"]) == (
    "Reset ordinary wallpapers?", f"Reset 12{NB}460 wallpapers", ("180", "172", "200"), (True, False)))
said = ticks["multiplied"]
check("those with a Multiplier alone", (said["title"], said["confirm"], said["after"], said["chosen"]) == (
    "Reset wallpapers with a Multiplier?", "Reset 180 wallpapers", (f"12{NB}460", "110", "200"), (False, True)))
said = ticks["none"]
check("nothing ticked: nothing to press, and no After", (
    said["title"], said["body"], said["confirm"], said["enabled"], said["after"], said["chosen"]) == (
    "Reset which wallpapers?", "Tick a group. Both together are a new cycle.", "Reset", False,
    ("—", "—", "—"), (False, False)))
q.accept()
check("nor to accept", not q.result() and q.result_value() == (False, False))


def ticked(t: Tally, ordinary: bool, multiplied: bool, count: int = 200) -> dict:
    made = question_for(t, count)
    for box, on in zip(made.boxes, (ordinary, multiplied)):
        box.setChecked(on)
    return made.texts()


after = {(o, m): ticked(MIDWAY, o, m)["after"] for o in (True, False) for m in (True, False) if o or m}
check("After is what the Tally says", all(row[0] == fmt.count(MIDWAY.after_reset(ordinary=o, multiplied=m).shown)
      and row[1] == str(split_batch(Config(count=200), MIDWAY.after_reset(ordinary=o, multiplied=m)).runs_left)
      for (o, m), row in after.items()))
said = ticked(LAST, False, True)
check("a group reset at the end of a cycle keeps it open, and says with what", said["note"] == (
    "Everything else stays as it is, so the cycle goes on with only what was reset and what was not shown. "
    "Tick both for a new cycle.\n" + ENDS) and said["now"][2] == "90–95, the last")
few = tally([(0, 0), (4735, 29365)], [(0, 0), (10, 28), (30, 22)], 260, 1200)
check("and when that makes the next batch short", ticked(few, False, True)["note"].startswith(
    "The next batch would be short: 90. Everything else stays as it is, so the cycle goes on with only "
    "what was reset. Tick both"))
said = ticked(COMPLETE, True, True)
check("all shown: the next run would do it by itself", said["note"] == (
    "The next run would do this by itself.\n" + ENDS) and said["now"] == (f"34{NB}400", "none", "200, new cycle"))
plain = tally([(0, 700), (0, 300)], [(0, 0), (0, 0), (0, 0)])
said = question_for(plain).texts()
check("a group with nothing shown is off, and does not keep the rest from being a new cycle",
      said["title"] == "Start a new cycle?" and said["groups"][1] == (False, False, "0", "None was shown")
      and question_for(plain).chosen() == (True, True))
one = tally([(0, 700), (0, 0)], [(0, 1), (0, 1), (0, 0)], 7, 10)
said = question_for(one).texts()
check("one is one", said["body"] == "1 wallpaper goes back to its Multiplier and counts as not shown."
      and said["confirm"] == "Reset 1 wallpaper" and said["groups"][1][3]
      == "1 partly shown and 0 used up: 3 appearances come back")
check("shares that fill the batch: runs not known", (lambda made: (made.show_cycle(
    counts(MIDWAY, **every), Config(count=200, **every)), made.texts()["now"][1])[1])(question_for(None)) == "not known")

q = question_for(MIDWAY)
q.boxes[1].setChecked(False)
q.show_cycle(counts(LAST), Config(count=200))
check("other numbers while it is open: it shows them, and the ticks stay",
      q.texts()["confirm"] == f"Reset 34{NB}060 wallpapers" and q.chosen() == (True, False))
q.show_cycle(counts(LAST), Config(count=200), "waits for run 65")
check("while it has to wait it cannot be confirmed, and says why",
      (q.texts()["enabled"], q.summary_text()) == (False, "waits for run 65"))
q.show_cycle(None, Config(count=200), "counting")
check("nor while the numbers are not known", (q.texts()["enabled"], q.summary_text()) == (False, "counting"))

lost_question = cycle_ui.ResetQuestion(lost=True)
said = lost_question.texts()
check("a lost cycle: no ticks and no Now, all go back", (
    said["title"], said["body"], said["confirm"], said["enabled"], said["groups"], said["now"], said["note"]) == (
    "Start a new cycle?", "All wallpapers go back to their Multiplier and count as not shown.",
    "Reset all wallpapers", True, [], (), ENDS) and lost_question.chosen() == (True, True))

ended = []
for i in range(4):
    for key in (Qt.Key_Return, Qt.Key_Enter):
        q = question_for(MIDWAY)
        q.show()
        q.activateWindow()
        app.processEvents()
        started_on = q.focusWidget()
        control = [*q.boxes, q.cancel_button(), q.confirm_button()][i]
        control.setFocus(Qt.TabFocusReason)
        QTest.keyClick(control, key)
        ended.append((started_on is q.cancel_button(), q.result_value()))
        q.close()
check("Cancel has the focus, and Enter confirms from no control", ended == [(True, (False, False))] * 8)
q = question_for(MIDWAY)
q.show()
QTest.keyClick(q, Qt.Key_Escape)
check("Escape cancels", not q.isVisible() and q.result_value() == (False, False))
q = question_for(MIDWAY)
q.show()
app.processEvents()
QTest.mouseClick(q.boxes[1].parentWidget(), Qt.LeftButton, pos=q.boxes[1].parentWidget().rect().center())
check("a click anywhere on a group ticks it", [b.isChecked() for b in q.boxes] == [True, False])
q.show_cycle(counts(LAST), Config(count=200))
app.processEvents()
check("a longer note makes it taller, and squeezes nothing", q.texts()["note"].count("\n") == 1 and all(
    w.height() >= w.heightForWidth(w.width()) if w.hasHeightForWidth() else w.height() >= w.sizeHint().height()
    for w in q.panel.findChildren(QWidget) if w.isVisible()))
QTest.mouseClick(q.confirm_button(), Qt.LeftButton)
check("a click on the button answers with the groups", q.result_value() == (True, False))

print("-- the words of one wallpaper's reset --")


def one_words(t: Tally, multiplier: int, remaining: int, favorite: bool, count: int = 200):
    return cycle_ui.one_note(split_batch(Config(count=count), t), t.after_one(multiplier, remaining, favorite),
                             Config(count=count))


check("midway it may simply come again", one_words(MIDWAY, 20, 13, True) == ("The next run may draw it again.", False))
check("before a short batch: what that becomes, and the new cycle", one_words(LAST, 20, 13, True) == (
    "The next batch would be 90–94: this one, the 89 others with Remaining, and favorites.", True))
check("with nothing else left", one_words(tally([(0, 0), (0, 900)], [(0, 0)] * 3), 1, 0, False) == (
    "The next batch would be 1: this one.", True))
check("with favorites alone", one_words(tally([(0, 0), (900, 0)], [(0, 0)] * 3), 1, 0, True)[0]
      == "The next batch would be 20: this one and favorites.")
check("all shown, and enough left for a batch: the new cycle does not begin", one_words(
    tally([(0, 0), (0, 900)], [(0, 0), (0, 400), (0, 0)], 800, 1200), 1, 0, False) == (
    "The cycle goes on instead of a new one: the next batch would be 200, from the 401 with Remaining.", True))

# ==== every state ===============================================================================

print("-- the page in every state --")
svc = services.Services(data_dir=TMP / "data")
services.install(svc)


class Host(QWidget):
    def __init__(self, page, width=984, height=740):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(page)
        self.resize(width, height)
        self.show()


real_is_folder, paths.is_folder = paths.is_folder, lambda path: True       # the fixtures' are on X:
page = RotatorPage(Config(source="", destination="", duplicates=""), svc)
host = Host(page)
page.make_header_actions()
seen, fits = {}, {}
for state in RotatorPage.FIXTURES:
    host.resize(984, 740)
    page.load_fixture(state)
    if getattr(page, "fixture_dialog", None) is not None:
        page.fixture_dialog.close()
        page.fixture_dialog = None
    seen[state] = page.texts()
    for height in (740, 600):           # windows of 860 and of 720
        host.resize(984, height)
        wait_for(lambda: False, 60)
        part = {"idle": page.next_run.scroll, "running": page.run_panel.scroll,
                "done": page.side_scroll}[page.state]
        wait_for(lambda: not part.scrolls(), 1500)      # the layout goes through several passes
        button = {"idle": page.next_run.start, "running": page.run_panel.stop}.get(page.state)
        fits[state, height] = (not part.scrolls(), button is None or (
            button.isVisible() and button.mapTo(host, button.rect().bottomLeft()).y() < height
            and button.mapTo(host, button.rect().topLeft()).y()
            >= part.mapTo(host, part.rect().bottomLeft()).y()))
cycle = {state: s["cycle"] for state, s in seen.items()}
nexts = {state: s["next"] for state, s in seen.items()}
print("   scrolls at:", [key for key, (whole, _) in fits.items() if not whole])
check("nothing in the left column scrolls at 1280 × 860, nor in the next run at 1040 × 720",
      all(whole for (state, height), (whole, _) in fits.items()
          if height == 740 or not state.startswith("done")))
check("and Start or Stop is in view in all of them", all(there for _, there in fits.values()))
check("the card is there in every state", all(c["count"] for c in cycle.values()) and page.cycle.isVisible())
check("badges", {s: n["badge"] for s, n in nexts.items() if n["badge"]} == {
    "last-batch": "LAST OF THE CYCLE", "new-cycle": "FIRST OF A NEW CYCLE", "fresh": "FIRST OF THE CYCLE"})
check("and callouts", {s: n["note"].split(":")[0] for s, n in nexts.items() if n["note"]} == {
    "last-batch": "Run 39 ends this cycle with 604–608 wallpapers, not 1\u00a0000",
    "short-batch": "The batch may be short", "new-cycle": "Every wallpaper has been shown"})
check("what a run does gives way to a callout, and to not knowing",
      [s for s in ("idle", "last-batch", "new-cycle", "fresh", "counting", "cycle-lost")
       if nexts[s]["steps"]] == ["idle", "fresh"])
paths.is_folder = real_is_folder
check("Start is off while counting and while nothing is known, and says so",
      {s: (n["start"], n["estimate"]) for s, n in nexts.items()
       if s in ("counting", "unreadable", "cycle-lost")}
      == {"counting": (False, "Ready when the cycle has been counted."),
          "unreadable": (False, "Off until this cycle can be counted."),
          "cycle-lost": (False, "Off until this cycle can be counted.")})
check("running: the card waits for the run", cycle["running"]["why"] == "waits for run 39"
      and not cycle["running"]["reset"] and cycle["running"]["sentence"] == "shown before run 39")
check("ended: it can be reset again", cycle["done-clean"]["reset"])
check("problems are said on the card, once", cycle["unreadable"]["problem"] == cycle_ui.HISTORY_UNREAD
      and cycle["cycle-lost"]["problem"] == cycle_ui.LOST
      and nexts["unreadable"]["problem"] == nexts["cycle-lost"]["problem"] == "")
check("no run has a number while the history cannot be read", nexts["unreadable"]["run"] == ""
      and nexts["cycle-lost"]["run"] == "run 39")
check("the sidebar says so too", {s: (page.frame_fixture(s).get("nav") or {}).get("rotator", {}).get("text")
                                  for s in ("idle", "counting", "unreadable", "cycle-lost")}
      == {"idle": None, "counting": "counting the cycle", "unreadable": "cycle not counted",
          "cycle-lost": "cycle not counted"})
page.load_fixture("cycle-lost")
model = page.models["reserve"]
name = model.item_at(0)
check("with the cycle lost the Multipliers are still known", model.cell(name, LIBRARY_MULTIPLIER).value == 5
      and (model.cell(name, LIBRARY_REMAINING).state, model.cell(name, LIBRARY_REMAINING).words)
      == ("unknown", "Not known"))
page.load_fixture("idle")
current = page.models["current"]
keep = next(n for n in current.items() if n.startswith("[protected]"))
check("[protected] folders show a dash, with no button, and count nowhere",
      current.cell(keep, LIBRARY_REMAINING) == Cell("—", "text.lo")
      and sum(current.state_counts.values()) == len(current.items()) - 2)
states = {model.cell(model.item_at(row), LIBRARY_REMAINING) for row in range(60)}
check("a row's button is there unless it is not shown",
      {s.state: s.button is not None for s in states} == {"not": False, "partly": True, "used": True})
wanted: list = []
page.reset_cycle = lambda: wanted.append("cycle")       # not what the signal was connected to
page.reset_wallpaper = lambda view, name: wanted.append((view, name))
used_row = next(r for r in range(60) if model.cell(model.item_at(r), LIBRARY_REMAINING).state == "used")
page.tables["reserve"].action_clicked.emit(used_row, LIBRARY_REMAINING, "reset")
check("and asks for the row's reset", wanted == [("reserve", model.item_at(used_row))])
check("and names its key", "Ctrl+R" in model.cell(model.item_at(used_row), LIBRARY_REMAINING).button.tip)
page._starting = True
page._render_cycle()
check("a run that is starting already keeps it waiting", (page.cycle.texts()["why"], page.cycle.texts()["reset"])
      == ("waits for the check", False))
page._starting = False
page._set_state("running")
page.tracker = page_module.RunTracker("run", page_module.plan_steps(False), number=39)
page._render()
button = model.cell(model.item_at(used_row), LIBRARY_REMAINING).button
check("which waits for a run, and says so", (button.enabled, button.tip) == (False, "Waits for run 39"))
host.close()

# ==== shares, live =================================================================================

print("-- the shares change the card at once --")
live = RotatorPage(Config(source="X:\\r", destination="X:\\m", duplicates="X:\\d", count=200), svc,
                   favorites=FakeFavorites())
live_host = Host(live)
live._read_facts = lambda: None
live.history = History([])
config = live.config


def facts_of(t: Tally) -> NextRunFacts:
    return NextRunFacts(preview={
        "in_dest": 200, "protected": 0, "duplicates_expected": 0, "returning": 200,
        "reserve_now": t.total - 200, "projected_reserve": t.total, "tally": t, "count": 200,
        "favorites_problem": ""}, runs=64)


live._take_facts(facts_of(MIDWAY))
first = live.texts()
live._set_share("favorite", 60, "percent")
live._set_share("multiplier", 40, "percent")
filled = live.texts()
check("60 and 40: no end to the cycle, and the warning, with no folder looked at",
      first["cycle"]["line"] == "at least 109 more runs of 200" and first["next"]["note"] == ""
      and filled["cycle"]["line"] == "no end in sight: see the shares"
      and filled["next"]["note"] == cycle_ui.FULL and live.next_run.note.tone() == "warn")
live.next_run.batch.setValue(500)
live._set_share("multiplier", 10, "percent")
check("and back, for another batch", live.texts()["cycle"]["line"] == "at least 44 more runs of 500"
      and live.texts()["next"]["note"] == "")
live.next_run.batch.setValue(200)
live._set_share("favorite", 10, "percent")
live._take_facts(facts_of(LAST))
asked: list = []
live.reset_cycle = lambda: asked.append(1)
label = live.next_run.note._body
live_host.activateWindow()
app.processEvents()
label.setFocus(Qt.TabFocusReason)
QTest.keyClick(label, Qt.Key_Return)
check("New cycle instead… can be reached and pressed from the keyboard", asked == [1])
live._take_facts(facts_of(small))
check("a library of one batch: a quiet line, no callout", live.texts()["next"]["note"] == ""
      and live.texts()["next"]["quiet"] == cycle_ui.WHOLE_LIBRARY)
question = {}


def look(dialog) -> bool:
    question["open"] = (dialog.cycle_note.body(), dialog.body())
    dialog.split.field("favorite").setValue(90)
    question["full"] = dialog.cycle_note.body()
    return False


live._answer = look
live._set_state("running")
live._confirm_with(facts_of(LAST))
check("the question says what the page does, and follows the shares", question["open"][0]
      == "Run 1 ends this cycle with 90–95 wallpapers, not 200: the 90 left, and favorites."
      and question["open"][1].endswith("then 90–95 are drawn.") and question["full"] != question["open"][0])
live._share_timer.stop()
live._facts_timer.stop()
live_host.close()

# ==== the filter by state ===========================================================================

print("-- only those in one state --")


class Quota:
    """What the page asks of a QuotaUsage: Multiplier and Remaining by name."""

    def __init__(self, **numbers):
        self.numbers = numbers

    def at(self, key):
        return self.numbers.get(key, (1, 1))

    def multiplier(self, name):
        return self.at(name)[0]

    def remaining(self, name):
        return self.at(name)[1]


ROOT_X = str(Path("X:/reserve"))
marks = FakeFavorites(on=[os.path.join(ROOT_X, n) for n in ("birch", "cedar")])
table_page = RotatorPage(Config(source=ROOT_X, destination=str(Path("X:/myprojects")), duplicates=""),
                         svc, favorites=marks)
table_page._read_facts = lambda: None
table_page._set_roots()
table_host = Host(table_page, 1200)
rows, summary = table_page.models["reserve"], table_page.summary
NAMES = ["alder", "birch", "cedar", "dune", "elm", "[protected] fern"]
rows.set_names(NAMES)
table_page.models["current"].set_names(["gorse", "[protected] holly"])


def listed() -> list[str]:
    return [rows.item_at(r) for r in range(rows.rowCount())]


def filters() -> list[tuple]:
    return [(b.text(), b.isEnabled()) for b in summary._toggles if not b.isHidden()]


table_page._library_changed()
check("before the cycle is known the filters are off and have no numbers",
      filters() == [("not shown", False), ("partly", False), ("used up", False)])
quota = Quota(birch=(20, 13), cedar=(1, 0), dune=(3, 0), gorse=(1, 0))
table_page._quota_updated(quota)
check("then each has its count", wait_for(lambda: rows.states is not None) and filters()
      == [("2 not shown", True), ("1 partly", True), ("2 used up", True)]
      and summary.items() == ["6 folders"])
summary._toggles[2].click()
check("one leaves its rows, and the footer says of how many", listed() == ["cedar", "dune"]
      and table_page.footer.text() == "2 of 6 folders")
table_page.filter.setText("u")
check("with words", wait_for(lambda: listed() == ["dune"]))
table_page.filter.setText("")
wait_for(lambda: len(listed()) == 2)
table_page.favorites.button.click()
check("with Favorites", listed() == ["cedar"] and table_page.footer.text() == "1 of 6 folders")
table_page.favorites.button.click()
table_page._quota_updated(Quota(birch=(20, 13), cedar=(1, 0), dune=(3, 3), elm=(1, 0)))
check("a row whose state changes stays, and the counts follow",
      wait_for(lambda: filters()[2][0] == "2 used up" and rows.states["dune"] == "not")
      and listed() == ["cedar", "dune"])
table_page._library_changed()
check("also when the folders are read again", listed() == ["cedar", "dune"])
rows.set_names([*NAMES, "ivy"])
table_page._library_changed()
table_page._quota_updated(Quota(birch=(20, 13), cedar=(1, 0), dune=(3, 3), elm=(1, 0), ivy=(1, 0)))
check("one that has arrived since is let in, as it is counted",
      wait_for(lambda: listed() == ["cedar", "dune", "ivy"]) and filters()[2][0] == "3 used up")
rows.set_names(NAMES)
table_page._library_changed()
table_page._quota_updated(Quota(birch=(20, 13), cedar=(1, 0), dune=(3, 3), elm=(1, 0)))
wait_for(lambda: filters()[2][0] == "2 used up")
table_page.filter.setText("e")
check("until the filter is used", wait_for(lambda: listed() == ["cedar", "elm"]))
table_page.filter.setText("")
wait_for(lambda: False, 250)
table_page._quota_updated(Quota(birch=(20, 13), cedar=(1, 1), elm=(1, 0)))
wait_for(lambda: rows.states["cedar"] == "not")
stays = listed()
table_page.tables["reserve"].sort_by(0, Qt.DescendingOrder)
check("or the sort", stays == ["cedar", "elm"] and listed() == ["elm"])
summary._toggles[2].click()
check("a second press shows all", len(listed()) == 6 and table_page.footer.text() == "6 folders")
table_page._quota_updated(Quota())
wait_for(lambda: filters()[1][0] == "0 partly")
summary._toggles[1].click()
check("none in a state: the table says so", cycle_ui.EMPTY["not"] == "Every folder here has been shown." and
      listed() == [] and rows.empty_text == "No folder here is partly shown.")
table_page.show_view("current")
check("Current starts without a filter, with counts of its own", summary.picked() == ""
      and table_page.models["current"].item_rows() == 2
      and [t for t, _ in filters()] == ["1 not shown", "0 partly", "0 used up"])
table_page.show_view("history")
check("the history has none", filters() == [])
table_page.show_view("reserve")
table_page.tables["reserve"].sort_by(LIBRARY_REMAINING, Qt.DescendingOrder)
table_page._quota_updated(Quota(birch=(20, 13), cedar=(20, 2), dune=(1, 0), elm=(100, 90)))
check("Remaining sorts by the number", wait_for(
    lambda: listed() == ["elm", "birch", "cedar", "alder", "dune", "[protected] fern"], 3000))
summary._toggles[0].click()
table_page._quota_updated(None)
check("once nothing is known the filter is off and lets go", filters()[0] == ("not shown", False)
      and len(listed()) == 6 and rows.cell("alder", LIBRARY_REMAINING).words == "Not known")
table_page._facts_timer.stop()
table_host.close()

# ==== 38 000 names ==================================================================================

print("-- 38 000 names --")
big = RotatorPage(Config(source=ROOT_X, destination=str(Path("X:/myprojects")), duplicates=""), svc,
                  favorites=FakeFavorites())
big._read_facts = lambda: None
big._set_roots()
big_host = Host(big, 1200)
data = page_module.load_rotator_fixture()
names = page_module.fixture_names(data, 38_000)
big.models["reserve"].set_names(names)
big._library_changed()
wait_for(lambda: False, 300)
runs = [RunRecord(f"r{i}", "2026-12-01 10:00:00", moved=names[i * 200:(i + 1) * 200]) for i in range(100)]
store = MultiplierStore(TMP / "big.json")
took: list[tuple[float, str]] = []


def timed(owner, name: str) -> None:
    """How long each call of a method takes on the window's thread."""
    real = getattr(owner, name)

    def wrapped(*args):
        began = time.perf_counter()
        try:
            return real(*args)
        finally:
            if threading.current_thread() is threading.main_thread():
                took.append(((time.perf_counter() - began) * 1000, name))
    setattr(owner, name, wrapped)


edits = big.multiplier_edits
edits.store = store
for owner, method in ((big, "_quota_updated"), (big, "_count_states"), (big, "_take_states"), (edits, "refresh"),
                      (edits, "_take"), (big._offload, "_deliver")):
    timed(owner, method)
big._offload._done.disconnect()
big._offload._done.connect(big._offload._deliver)
edits.updated.disconnect()
edits.updated.connect(big._quota_updated)
rounds = []                          # the quickest of a few: the code is measured, not a busy machine
for _ in range(4):
    took.clear()
    big.models["reserve"].take_states(None)
    edits.refresh(runs)
    assert wait_for(lambda: big.models["reserve"].states is not None)
    rounds.append(max(took))
longest = min(rounds)
# The limits guard against work per row, with room for a slow hosted runner.
check(f"counting them holds the window's thread for {longest[0]:.0f} ms at most, in {longest[1]} (under 200)",
      longest[0] < 200 and big.models["reserve"].state_counts == {"not": 18_000, "used": 20_000})
took.clear()
began = time.perf_counter()
big.summary._toggles[2].click()
check(f"a filter by state takes {(time.perf_counter() - began) * 1000:.0f} ms (under 200)",
      time.perf_counter() - began < 0.2 and big.models["reserve"].item_rows() == 20_000)
big.summary.pick("")
big.tables["reserve"].sort_by(LIBRARY_REMAINING, Qt.DescendingOrder)
edits.changed.disconnect()
asked_for, saved = [], []
for value in range(7, 12):
    took.clear()
    edits.set(names[-1], value)
    asked_for.append(max(took))
    assert wait_for(lambda: not edits.pending and big.models["reserve"].item_at(0) == names[-1])
    wait_for(lambda: big._states_token is None)
    saved.append(max(took))
pending, longest = min(asked_for), min(saved)
check(f"an edit while sorted by Remaining: {pending[0]:.1f} ms when it is asked for (under 40), "
      f"{longest[0]:.0f} ms once it is saved, in {longest[1]} (under 150)", pending[0] < 40 and longest[0] < 150)
big._facts_timer.stop()
big_host.close()

# ==== answers out of order ===========================================================================

print("-- the multipliers' answers, out of order --")


class Held:
    """An offload whose work is done, and whose answers are told, when a test says."""

    def __init__(self):
        self.asked: list = []

    def run(self, work, then):
        self.asked.append([work, then, None])

    def work(self, i: int) -> None:
        self.asked[i][2] = self.asked[i][0]()

    def tell(self, i: int) -> None:
        self.asked[i][1](self.asked[i][2])


def edits_of(runs) -> tuple:
    path = Path(tempfile.mkdtemp(dir=TMP)) / "multipliers.json"      # nobody else's
    held, said = Held(), []
    edits = MultiplierEdits(MultiplierStore(path), held, lambda tone, words: said.append(words))
    edits.refresh(runs)
    held.work(0)
    held.tell(0)
    return edits, held, said


def rest(held: Held, first: int) -> None:
    """Do and tell what was asked for because of the answers so far."""
    while first < len(held.asked):
        assert first < 20, "it never comes to rest"
        held.work(first)
        held.tell(first)
        first += 1


edits, held, _ = edits_of([])
edits.set("a", 7)
edits.set("b", 3)
held.work(2)                # b's usage is worked out before a is written
held.work(1)
held.tell(1)
held.tell(2)
rest(held, 3)
check("two edits, the later one worked out first", (edits.usage.multiplier("a"), edits.usage.multiplier("b"))
      == (7, 3) and not edits.pending)
edits, held, _ = edits_of([])
edits.refresh([])
held.work(1)                # the refresh has read the file as it was
edits.set("a", 9)
held.work(2)
held.tell(2)
held.tell(1)
rest(held, 3)
check("an edit during a refresh", edits.usage.multiplier("a") == 9)
edits, held, _ = edits_of([])
run = RunRecord("r1", "2026-12-01 10:00:00", moved=["a"])
edits.set("b", 2)
held.work(1)                # with the history as it was
edits.refresh([run])
held.work(2)
held.tell(2)
held.tell(1)
rest(held, 3)
check("an edit answered after a newer history came", edits.usage.remaining("a") == 0
      and edits.usage.multiplier("b") == 2)
for words, first, second, order in (
        ("a reset overtaken by an edit that was worked out before it", "reset", "set", (2, 1, 1, 2)),
        ("an edit overtaken by a reset, and told after it", "set", "reset", (2, 1, 2, 1)),
        ("a reset during a refresh that had read the file", "refresh", "reset", (1, 2, 2, 1)),
        ("a refresh that read the file before a reset was saved", "reset", "refresh", (2, 1, 1, 2))):
    edits, held, said = edits_of([run])
    edits._saved_runs = lambda: [run]
    told = []
    edits.was_reset.connect(lambda told=told: told.append(1))
    ask = {"reset": lambda: edits.reset("a is back", ["a"]), "set": lambda: edits.set("b", 2),
           "refresh": lambda: edits.refresh([run])}
    ask[first]()
    ask[second]()
    held.work(order[0])
    held.work(order[1])
    held.tell(order[2])
    held.tell(order[3])
    rest(held, 3)
    check(words, edits.usage.remaining("a") == 1 and said == ["a is back"] and told == [1]
          and not edits.resetting and edits.usage.multiplier("b") == (2 if "set" in (first, second) else 1))
edits, held, _ = edits_of([])
edits.refresh([run])
edits.set("b", 2)
held.work(1)
held.work(2)
held.tell(1)
held.tell(2)
rest(held, 3)
check("a refresh overtaken by an edit still brings its history", edits.usage.remaining("a") == 0
      and edits.usage.multiplier("b") == 2)

# ==== one number everywhere ==========================================================================

print("-- the page, the question and the run agree --")
RESERVE, MYPROJECTS, DUPES = TMP / "reserve", TMP / "myprojects", TMP / "dupes"
for i in range(12):
    (RESERVE / f"w{i:02d}").mkdir(parents=True)
    (RESERVE / f"w{i:02d}" / "project.json").write_text("{}", encoding="utf-8")
for folder in (MYPROJECTS, DUPES):
    folder.mkdir()
real_config = Config(source=str(RESERVE), destination=str(MYPROJECTS), duplicates=str(DUPES), count=5,
                     refresh_playlist=False)
real_config.save()
real = RotatorPage(real_config, svc, index=LibraryIndex(TMP / "library_meta.json"))
real_host = Host(real)
questions: list[ConfirmDialog] = []


def yes(dialog):
    questions.append(dialog)
    dialog._answer(True)
    return dialog.result_value()


real._answer = yes
real.on_shown()
for number, (shown_before, brings) in enumerate(((0, 5), (5, 5), (10, 2), (12, 5)), 1):
    ready = wait_for(lambda: real.facts is not None and real.facts.preview is not None
                     and len(real.history.runs) == number - 1
                     and real.models["reserve"].states is not None
                     and real._states_token is None and not real._facts_timer.isActive()
                     and real._facts_token is None)
    before = real.texts()
    promised = real._counts()["split"]
    note = before["next"]["note"]
    real._stop_library(wait=True)       # Windows moves no folder that is being read
    real.start_rotation()
    ready = ready and wait_for(lambda: real.state == "done", 30_000)
    record = real.history.runs[0]
    drawn = questions[-1].step_titles()[1]
    check(f"run {number}: {shown_before} of 12 shown before it, and it brings the {brings} it said",
          ready and before["cycle"]["count"] == f"{shown_before} / 12"
          and promised.batch == promised.batch_most == brings == record.moved_count
          and drawn == f"Move {brings} new folders in" and questions[-1].cycle_note.body() == note
          and record.history_reset == promised.new_cycle)
    real.next_run_view()
check("the run that begins a cycle says so on its step", "new cycle" in
      page_module.done_steps(real.history.runs[0], None)[1][1])
agree = wait_for(lambda: real.texts()["cycle"]["count"] == "5 / 12"
                 and real.models["reserve"].state_counts + real.models["current"].state_counts
                 == {"used": 5, "not": 7})
check("and the tables count what the card does (%s, %s, %s)" % (
    real.texts()["cycle"]["count"], *(dict(real.models[v].state_counts) for v in ("reserve", "current"))),
      agree)

real_words, page_module.deleted_words = page_module.deleted_words, lambda title, result: ("ok", "gone")
wait_for(lambda: not real._facts_timer.isActive() and real._facts_token is None)
gone_one = real.models["reserve"].items()[0]
real._deleted_folder("reserve", gone_one, gone_one, object())
page_module.deleted_words = real_words
import shutil                                                              # noqa: E402
shutil.rmtree(RESERVE / gone_one)
check("after a Delete the card counts what the table does", wait_for(
    lambda: real.texts()["cycle"]["count"].endswith("/ 11")))

print("-- what cannot be counted --")
history = real.history
history.problem = "history.json could not be read, nor moved aside"
facts = read_facts(real_config, history)
check("an unreadable history gives no numbers", facts.preview is None and facts.unread == cycle_ui.HISTORY_UNREAD)
real._take_facts(facts)
real.messages.clear()
store = MultiplierStore()
store.new_cycle(history.runs)               # so that no runs at all would look like a lost cycle
whole, history.runs = history.runs, []
real.refresh_multipliers()
check("nor a word of a lost first run", wait_for(lambda: real.multiplier_edits.lost)
      and real.messages == [] and real.nav_state().text == "cycle not counted")
history.runs = whole
real.refresh_multipliers()
check("nor states in the tables", wait_for(lambda: real.models["reserve"].unknown == "Not known")
      and not real.texts()["next"]["start"] and real.texts()["next"]["notice"] == "")
history.problem = ""
store = MultiplierStore()
store.new_cycle(history.runs)
lost = History(history.runs[1:])
facts = read_facts(real_config, lost)
check("a cycle whose first run is gone is lost, and told apart", facts.cycle_lost and facts.preview is None
      and facts.unread == "")
real.history = lost
real._take_facts(facts)
real.messages.clear()
real.refresh_multipliers()
check("its Multipliers are still there to change", wait_for(lambda: real.multiplier_edits.lost)
      and real.models["reserve"].quota_ready and real.models["reserve"].unknown == "Not known"
      and real.models["reserve"].cell("w00", LIBRARY_MULTIPLIER).value == 1
      and real.texts()["cycle"]["problem"] == cycle_ui.LOST)
(rc.HISTORY_PATH.parent / "multipliers.json").write_text("{", encoding="utf-8")
facts = read_facts(real_config, lost)
check("unreadable Multipliers are never taken as 1", facts.preview is None
      and facts.unread == cycle_ui.MULTIPLIERS_UNREAD and not facts.cycle_lost)
(rc.HISTORY_PATH.parent / "multipliers.json").unlink()
gone = Config(source=str(TMP / "unplugged"), destination=str(MYPROJECTS), duplicates=str(DUPES), count=5)
facts = read_facts(gone, lost)
check("a reserve that is not there is not an empty one", facts.preview is None and "not found" in facts.problem)
real.history = lost
real._take_facts(facts)
check("and the next run says so, the card only that it is not counted",
      "not found" in real.texts()["next"]["problem"] and real.texts()["cycle"]["problem"] == ""
      and real.texts()["cycle"]["sentence"] == "not counted")
real._facts_timer.stop()
real._stop_library(wait=True)
real_host.close()
app.processEvents()

# ==== the popover and its row ==========================================================================

print("-- the popover stays with its row --")
long_page = RotatorPage(Config(source=ROOT_X, destination=str(Path("X:/myprojects")), duplicates=""), svc)
long_page._read_facts = lambda: None
long_page._set_roots()
long_host = Host(long_page, 1000)
long_names = [f"r{i:02d}" for i in range(60)]
long_page._quota_updated(Quota(**{name: (1, 0) for name in long_names}))
long_model, long_table = long_page.models["reserve"], long_page.tables["reserve"]
long_model.set_names(long_names)
long_page._library_changed()
wait_for(lambda: long_model.states is not None)
long_host.activateWindow()
app.processEvents()
long_popup = long_page.row_reset


def ask_for(row: int) -> None:
    long_table.setFocus()
    long_table.setCurrentIndex(long_model.index(row, 0))
    QTest.keyClick(long_table, Qt.Key_R, Qt.ControlModifier)
    app.processEvents()


def beside(name: str) -> bool:
    """Whether the popover is open for `name`, whole in the window, at a row that is in view."""
    row = next((r for r in range(long_model.rowCount()) if long_model.item_at(r) == name), -1)
    seen = long_table.visualRect(long_model.index(row, LIBRARY_MULTIPLIER))
    where = long_popup.box().translated(long_popup.pos()).toAlignedRect()
    room = long_host.frameGeometry().intersected(app.primaryScreen().availableGeometry())
    top = long_table.viewport().mapToGlobal(seen.topLeft()).y()
    return (long_popup.isVisible() and long_popup.texts()["title"] == f"Reset {name}?" and row >= 0
            and long_table.viewport().rect().contains(seen.center()) and room.contains(where)
            and abs(where.center().y() - top - seen.height() / 2) < where.height() + seen.height())


bar = long_table.verticalScrollBar()
opened = []
for away in (bar.minimum(), bar.maximum()):
    ask_for(30)
    opened.append(beside("r30"))
    QTest.keyClick(long_popup.ok, Qt.Key_Escape)
    bar.setValue(away)
    QTest.keyClick(long_table, Qt.Key_R, Qt.ControlModifier)
    app.processEvents()
    opened.append(beside("r30"))
    QTest.keyClick(long_popup.ok, Qt.Key_Escape)
check("Ctrl+R on a row scrolled out, above or below, brings it into view first", opened == [True] * 4)
ask_for(3)
long_table.sort_by(0, Qt.DescendingOrder)
app.processEvents()
check("a sort: it goes along with its row", beside("r03"))
long_model.set_names(long_names[1:])
long_page._library_changed()
app.processEvents()
check("a reload too", beside("r03"))
long_model.set_names([name for name in long_names if name != "r03"])
long_page._library_changed()
app.processEvents()
check("it closes with its row: the folder is gone", not long_popup.isVisible())
said_names: list = []
long_popup.confirmed.connect(said_names.append)
ask_for(3)
was = long_popup.isVisible()
long_page.filter.setText("r1")
wait_for(lambda: long_model.rowCount() == 10)
app.processEvents()
check("or a filter leaves it out", was and not long_popup.isVisible())
long_page.filter.setText("")
wait_for(lambda: long_model.rowCount() == 59)
ask_for(3)
long_page._quota_updated(Quota())
check("or it has nothing to reset any more", not long_popup.isVisible() and said_names == [])
long_page._facts_timer.stop()
long_host.close()

# ==== the resets, on folders of their own ==============================================================

print("-- the resets --")
RESERVE, MYPROJECTS = TMP / "reserve 2", TMP / "myprojects 2"
for i in range(8):
    (RESERVE / f"a{i}").mkdir(parents=True)
    (RESERVE / f"a{i}" / "project.json").write_text("{}", encoding="utf-8")
MYPROJECTS.mkdir()
QUOTAS, LEFT = rc.HISTORY_PATH.parent / "multipliers.json", TMP / "data" / "reserve_count.json"
QUOTAS.unlink(missing_ok=True)
rc.HISTORY_PATH.write_text('{"runs": []}', encoding="utf-8")
snapshot_module.compute = real_compute
reset_config = Config(source=str(RESERVE), destination=str(MYPROJECTS), duplicates=str(DUPES), count=4,
                      favorite_share=0, multiplier_share=25, refresh_playlist=False)
reset_config.save()
quotas = MultiplierStore()
quotas.set_multiplier("a0", 3)
reset_page = RotatorPage(reset_config, svc, index=LibraryIndex(TMP / "library_meta_2.json"), multipliers=quotas)
reset_host = Host(reset_page)
reset_page.on_shown()
edits, reset_card = reset_page.multiplier_edits, reset_page.cycle


def settled(cycle: str) -> bool:
    """The card says `cycle`, and every count that was asked for is in."""
    return wait_for(lambda: reset_card.texts()["count"] == cycle and not edits.resetting
                    and reset_page._facts_token is None and not reset_page._facts_timer.isActive()
                    and reset_page._states_token is None and reset_page.models["reserve"].states is not None
                    and sorted(reset_page.models["current"].items()) == sorted(os.listdir(MYPROJECTS)))


def rotate() -> RunRecord:
    done = len(reset_page.history.runs)
    reset_page._answer = yes
    reset_page._stop_library(wait=True)
    reset_page.start_rotation()
    assert wait_for(lambda: reset_page.state == "done" and len(reset_page.history.runs) == done + 1, 30_000)
    reset_page.next_run_view()
    return reset_page.history.runs[0]


def remaining(name: str) -> int:
    return MultiplierStore().usage(rc.read_runs()).remaining(name)


def tray_count() -> int:
    """How many the tray's balloon would say are not shown."""
    wait_for(lambda: not svc.snapshot.refreshing(), 5000)
    return json.loads(LEFT.read_text(encoding="utf-8"))["never_used"]


asked_for: list = []


def answer(ordinary: bool = True, multiplied: bool = True, meanwhile=lambda: None):
    """Answer the page's next question with these groups."""
    def reply(dialog):
        asked_for.append(dialog)
        for box, on in zip(dialog.boxes, (ordinary, multiplied)):
            box.setChecked(on)
        meanwhile()
        dialog.accept()
        return dialog.result_value()
    reset_page._answer = reply


assert settled("0 / 8")
check("nothing shown: no question to ask", (reset_page.reset_cycle(), reset_page.last_dialog)[1] is None)
first_run = rotate()
assert settled("4 / 8")
check("the one with a Multiplier came, and has two left", "a0" in first_run.moved and remaining("a0") == 2)
history_before = rc.HISTORY_PATH.read_bytes()

reset_page.show_view("current")
current_table, current_model = reset_page.tables["current"], reset_page.models["current"]


def open_row(name: str) -> cycle_ui.RowResetPopup:
    row = next(r for r in range(current_model.rowCount()) if current_model.item_at(r) == name)
    reset_host.activateWindow()
    app.processEvents()
    current_table.setFocus()
    current_table.setCurrentIndex(current_model.index(row, 0))
    QTest.keyClick(current_table, Qt.Key_R, Qt.ControlModifier)
    app.processEvents()
    return reset_page.row_reset


popup = open_row("a0")
check("Ctrl+R opens the row's own question", popup.isVisible() and popup.texts() == {
    "title": "Reset a0?", "change": "2 left → 3 left, not shown", "note": "The next run may draw it again.",
    "new_cycle": False} and popup.focusWidget() is popup.ok)
box = popup.box().translated(popup.pos())
row_top = current_table.viewport().mapToGlobal(current_table.visualRect(current_table.currentIndex()).topLeft()).y()
check("beside its row, inside the window", reset_host.frameGeometry().adjusted(-1, -1, 1, 1).contains(
    box.toAlignedRect()) and (box.top() > row_top or box.bottom() <= row_top + current_table.row_height()))
stops = []
for key in (Qt.Key_Tab, Qt.Key_Tab, Qt.Key_Tab, Qt.Key_Backtab):
    QTest.keyClick(popup.focusWidget(), key)
    stops.append(popup.focusWidget())
check("Tab stays inside", stops == [popup.cancel, popup.ok, popup.cancel, popup.ok] and popup.isVisible())
for _ in range(3):
    app.sendEvent(popup.ok, QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier, "\r", True, 1))
check("a held Enter does not run through it", popup.isVisible() and not edits.resetting and remaining("a0") == 2)
QTest.keyClick(popup.ok, Qt.Key_Escape)
app.processEvents()
check("Escape closes it, nothing is changed, and the table has the focus", not popup.isVisible()
      and current_table.hasFocus() and remaining("a0") == 2)
open_row("a0")
quota = current_model.quota
current_model.quota = Quota(a0=(3, 1))
reset_page._render_cycle()
check("other numbers while it is open: it shows them", popup.texts()["change"] == "1 left → 3 left, not shown")
current_model.quota = quota
reset_page._starting = True
reset_page._render_cycle()
check("a run that starts closes it", not popup.isVisible())
reset_page._starting = False
reset_page._render_cycle()
current_table.sort_by(LIBRARY_REMAINING)
open_row("a0")
reset_page.messages.clear()
real_offload, edits._offload = edits._offload, Held()
QTest.keyClick(popup.ok, Qt.Key_Return)
edits._offload.work(0)
reset_page._take_facts(read_facts(reset_config, reset_page.history))    # counted after the save, told before it
in_between = reset_card.texts()["count"]
edits._offload.tell(0)
edits._offload = real_offload
check("a count that already saw the reset is not reset again", (in_between, reset_card.texts()["count"])
      == ("3 / 8", "3 / 8"))
check("Enter pressed on Reset does it", wait_for(lambda: reset_page.messages) and not popup.isVisible()
      and reset_page.messages == [("ok", "a0 reset: 2 left → 3.")])
check("the card has the new number without a look at the folders",
      reset_card.texts()["count"] == "3 / 8" and reset_page.texts()["next"]["start"])
check("the row has it, and no button any more", (lambda c: (c.words, c.meta, c.button))(
    current_model.cell("a0", LIBRARY_REMAINING)) == ("Not shown", "3 left", None)
    and current_table.hasFocus() and current_table.currentIndex().column() == LIBRARY_MULTIPLIER
    and current_model.item_at(current_table.currentIndex().row()) == "a0")
check("the count agrees, on the card and for the tray", settled("3 / 8") and tray_count() == 5
      and svc.snapshot[snapshot_module.RESERVE].value.never_used == 5)
check("and the row's Multiplier has the focus still, after the sort by Remaining", current_table.hasFocus()
      and current_table.currentIndex().column() == LIBRARY_MULTIPLIER
      and current_model.item_at(current_table.currentIndex().row()) == "a0")
reset_page.reset_wallpaper("current", "a0")
QTest.keyClick(current_table, Qt.Key_R, Qt.ControlModifier)
check("one that is not shown has nothing to reset", not popup.isVisible())
check("no folder moved and no run changed", rc.HISTORY_PATH.read_bytes() == history_before
      and len(list(MYPROJECTS.iterdir())) == 4)

second_run = rotate()
check("reset while in myprojects, returned and drawn: one less, once",
      "a0" in second_run.moved and remaining("a0") == 2 and settled("7 / 8"))

print("-- a group --")
quota_file = QUOTAS.read_bytes()
answer(multiplied=False, meanwhile=lambda: setattr(reset_page, "_starting", True))
reset_page.messages.clear()
reset_page.reset_cycle()
reset_page._starting = False
check("a run that starts while it is asked: refused, and nothing is written", not edits.resetting
      and reset_page.messages[-1] == ("warn", "The Rotator started working meanwhile. Nothing was reset.")
      and QUOTAS.read_bytes() == quota_file)
reset_page._starting = True
asked_for.clear()
reset_page.reset_cycle()
reset_page.reset_wallpaper("current", "a0")
reset_page._starting = False
check("nor is anything asked while one runs", asked_for == [] and not popup.isVisible())
seen_in_it: list = []


def recounted() -> None:
    facts = reset_page.facts
    reset_page._take_facts(page_module.replace(facts, preview={**facts.preview, "tally": facts.preview[
        "tally"].after_one(1, 0, False)}))
    seen_in_it.append(asked_for[-1].texts()["confirm"])
    reset_page._take_facts(facts)


uncounted: list = []


def cannot_count(dialog):
    facts = reset_page.facts
    dialog.show()
    for bad in (NextRunFacts(problem="history.json: line 1", unread=cycle_ui.HISTORY_UNREAD),
                NextRunFacts(problem="multipliers.json: line 1", unread=cycle_ui.MULTIPLIERS_UNREAD),
                NextRunFacts(problem="Source folder not found: X:\\r"), NextRunFacts(error="OSError: gone"),
                NextRunFacts(problem="its first run is gone", cycle_lost=True)):
        reset_page._take_facts(bad)
        QTest.mouseClick(dialog.confirm_button(), Qt.LeftButton)
        uncounted.append((dialog.texts()["enabled"], dialog.summary_text(), dialog.isVisible()))
    reset_page._take_facts(facts)
    uncounted.append((dialog.texts()["enabled"], dialog.summary_text(), dialog.isVisible()))
    dialog.close()
    return dialog.result_value()


reset_page._answer = cannot_count
reset_page.reset_cycle()
check("a question whose cycle cannot be counted any more is off, and says so", uncounted
      == [(False, "not counted", True)] * 5 + [(True, "", True)]
      and not edits.resetting and QUOTAS.read_bytes() == quota_file)
answer(multiplied=False, meanwhile=recounted)
real_save = quotas._save


def refuse():
    quotas.reload()
    raise OSError("the disk is full")


quotas._save = refuse
reset_page.messages.clear()
reset_page.reset_cycle()
check("numbers that change while it is open are shown in it", seen_in_it == ["Reset 5 wallpapers"])
check("a reset waits for the one before it, and so does a run", edits.resetting and reset_page._busy()
      and not reset_card.texts()["reset"])
check("one that cannot be saved says so, and changes nothing", wait_for(lambda: reset_page.messages)
      and reset_page.messages == [("danger", "The reset could not be saved: the disk is full")]
      and settled("7 / 8") and QUOTAS.read_bytes() == quota_file and reset_card.texts()["reset"]
      and reset_page.texts()["next"]["start"])
quotas._save = real_save
answer()
reset_page.messages.clear()
aside = rc.HISTORY_PATH.rename(rc.HISTORY_PATH.with_name("aside.json"))
reset_page.reset_cycle()
check("nor does one whose history is gone from the disk", wait_for(lambda: reset_page.messages)
      and reset_page.messages == [("danger", "The reset could not be saved: history.json is missing")]
      and QUOTAS.read_bytes() == quota_file)
aside.rename(rc.HISTORY_PATH)
assert settled("7 / 8")
reset_page.messages.clear()
answer(multiplied=False)
reset_page.reset_cycle()
check("ordinary ones: the toast says the number the question did", wait_for(lambda: reset_page.messages)
      and asked_for[-1].texts()["confirm"] == "Reset 6 wallpapers"
      and reset_page.messages == [("ok", "6 wallpapers reset. No folder was moved.")])
check("Start rotation has the focus", reset_host.focusWidget() is reset_page.next_run.start)
check("theirs are 1 again, and the other's two stay", settled("1 / 8") and remaining("a0") == 2
      and all(remaining(f"a{i}") == 1 for i in range(1, 8)) and tray_count() == 7)

print("-- all --")
rotate()
assert settled("4 / 8")
total = reset_page._counts()["tally"].resettable(ordinary=True, multiplied=True)
answer()
reset_page.messages.clear()
reset_card.reset.click()
check("a new cycle, with its first run", wait_for(lambda: reset_page.messages) and total == 4
      and reset_page.messages == [("ok", "New cycle: 4 wallpapers reset, and run 4 is its first. No folder was moved.")])
said = reset_card.texts()
check("nothing is shown, and there is nothing more to reset", (said["count"], said["why"], said["reset"])
      == ("0 / 8", "nothing to reset", False) and settled("0 / 8") and tray_count() == 8)
asked_for.clear()
reset_page.reset_cycle()
check("so it asks no second time", asked_for == [])
fourth = rotate()
check("the next run counts from there", settled("4 / 8") and "a0" in fourth.moved and remaining("a0") == 2)

print("-- a lost cycle --")
answer()
reset_page.reset_cycle()
assert settled("0 / 8")
rc.HISTORY_PATH.write_text(json.dumps({"runs": [r.to_dict() for r in reset_page.history.runs[1:]]}),
                           encoding="utf-8")
reset_page.refresh()
check("its first run is gone", wait_for(lambda: reset_card.texts()["problem"] == cycle_ui.LOST)
      and not reset_page.texts()["next"]["start"])
reset_page.messages.clear()
wait_for(lambda: edits.lost)
reset_page.messages.clear()
reset_card.problem.link_clicked.emit("new")
check("the card's button asks without ticks", asked_for[-1].lost and wait_for(lambda: reset_page.messages)
      and reset_page.messages == [
          ("ok", "New cycle: every wallpaper was reset, and run 4 is its first. No folder was moved.")])
check("and puts it right", settled("0 / 8") and reset_page.texts()["next"]["start"]
      and reset_card.texts()["problem"] == "" and reset_host.focusWidget() is reset_page.next_run.start)
check("a run goes on from it", "a0" in rotate().moved and remaining("a0") == 2)
wait_for(lambda: not svc.snapshot.refreshing())
snapshot_module.compute = lambda keys, data_dir: {}
reset_page._facts_timer.stop()
reset_page._stop_library(wait=True)
reset_host.close()
app.processEvents()
print()
print("PASSED %d/%d" % (sum(results), len(results)) if all(results)
      else "FAILED %d/%d" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
