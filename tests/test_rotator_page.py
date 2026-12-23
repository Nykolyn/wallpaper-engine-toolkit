"""Rotator page: what each state says, where the words come from, the run's
flows end to end on folders made here, and that the window's thread never
reads the reserve.

Run it directly (needs Qt, but no windows on screen):

    .venv\\Scripts\\python.exe tests\\test_rotator_page.py

The words — the next run's steps, the start confirmation, the broken-folders
checklist, the history's rows, a finished run's steps — are tested through
the page's plain functions. The page itself runs on a data folder and a
reserve made in a temporary folder, with the playlist rebuild off or stood in
for: nothing here closes, starts or rewrites Wallpaper Engine.
"""
from __future__ import annotations

import builtins
import csv
import io
import os
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

TMP = Path(tempfile.mkdtemp(prefix="wallpaper_rotator_page_test_"))
# Before any app module: the data folder resolves when they are imported.
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir(parents=True, exist_ok=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Offscreen Qt has no fonts of its own, and what fits is part of what is tested.
os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
# The labels carry ≈, ·, — and →, which a Windows console's code page (cp1252
# on CI) cannot always print; a check must not fail for the way its name is shown.
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QPoint, Qt, QTimer                                     # noqa: E402
from PySide6.QtTest import QTest                                          # noqa: E402
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget          # noqa: E402

app = QApplication(sys.argv)

from app import animations, services, theme                              # noqa: E402
from app.engines.library_index import FolderInfo, LibraryIndex            # noqa: E402
from app.engines.rotator import config as rc                              # noqa: E402
from app.engines.rotator import meta as rmeta                             # noqa: E402
from app.engines.rotator import runner                                    # noqa: E402
from app.engines.rotator.config import Config, History, RunRecord         # noqa: E402
from app.engines.rotator.core import (                                    # noqa: E402
    REASON_EMPTY, REASON_ORPHAN, REASON_SHADERS, BrokenFolder, DuplicateFolder, ProgressEvent,
    run_steps, step,
)
from app.engines.rotator.meta import RunMeta                              # noqa: E402
from app.pages import rotator as page_module                              # noqa: E402
from app.pages.rotator import (                                           # noqa: E402
    CSV_COLUMNS, DoneView, LibraryModel, NextRunFacts, RotatorPage, RunTracker, broken_body,
    broken_dialog,
    broken_groups, broken_reason, broken_title, confirmation, done_steps, done_subtitle,
    duplicates_confirmation, estimate_line, history_csv, history_rows, history_summary,
    idle_subtitle, move_caption, nav_state, plan_captions, plan_rows, playlist_caption,
    playlist_stale, protected_line, record_lines, result_sentence, result_title, result_words,
    return_caption, running_subtitle, selection_line, share_note, short_path, start_dialog,
    tracker_note, with_shares,
)
from app.services import snapshot as snapshot_module                      # noqa: E402
from app.services.snapshot import LAST_RUN, PlaylistProgress, Reading, RunSummary  # noqa: E402
from app.ui.kit import NavState, format as fmt                            # noqa: E402
from fake_favorites import FakeFavorites                                  # noqa: E402

theme.apply(app)
animations.ENABLED = True
snapshot_module.compute = lambda keys, data_dir: {}

NB = fmt.NBSP
NOW = datetime(2026, 9, 19, 13, 44)             # a Saturday
results: list[bool] = []


def check(label: str, condition: bool) -> None:
    results.append(bool(condition))
    print(("PASS " if condition else "FAIL ") + label)


def wait_for(condition, ms: int = 20_000) -> bool:
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    return condition()


def preview(**changes) -> dict:
    p = {"in_dest": 1000, "protected": 0, "duplicates_expected": 0, "returning": 1000,
         "reserve_now": 33421, "projected_reserve": 34421, "used": 25217,
         "available_unique": 8204, "will_reset": False, "count": 1000,
         "pools": {"favorites": 1165, "multiplied": 295, "both": 0}, "favorites_problem": ""}
    pools, shares = {**p["pools"], **changes.pop("pools", {})}, changes.pop("shares", {})
    p.update(changes)
    p["pools"] = {"available": p["projected_reserve" if p["will_reset"] else "available_unique"],
                  **pools}
    return with_shares(p, Config(count=p["count"], **shares))


# ==== the next run's words ============================================================

print("-- what a run does --")
p = preview()
captions = plan_captions(p, labels=None)
check("the check says how many folders it looks at first",
      captions["check"] == f"34{NB}421 folders looked at before anything moves")
check("the return: how many go back",
      captions["return"] == f"1{NB}000 folders go back")
check("the move: what the batch is made of",
      captions["move"] == "100 favorites · 100 with a Multiplier · 800 drawn from the rest")
check("the playlist: Wallpaper Engine restarts once", captions["playlist"]
      == "Wallpaper Engine restarts once")
dupes = preview(returning=997, duplicates_expected=3)
check("duplicates are counted on the return, where the engine sets them aside",
      return_caption(dupes) == "997 folders go back · 3 duplicates set aside")
check("one folder goes back, in the singular",
      return_caption(preview(returning=1, in_dest=1)) == "1 folder goes back")
check("an empty myprojects has nothing to return",
      return_caption(preview(returning=0, in_dest=0)) == "myprojects is empty: nothing goes back")
reset = preview(available_unique=0, will_reset=True)
check("the playlists the run rebuilds are named",
      playlist_caption(("custom", "custom_1")) == "custom, custom_1 · Wallpaper Engine restarts once")
check("and when none is made of myprojects, it says there is none to rebuild",
      playlist_caption(()) == "no playlist is made of myprojects now: none to rebuild")
rows = plan_rows(p, batch=1000, refresh=True, labels=("custom",))
check("the steps are the engine's, in its order: check, return, move, playlist",
      [r[0] for r in rows] == ["Check the folders for a project.json",
                               "Return the previous batch to the reserve",
                               f"Move 1{NB}000 new folders in",
                               "Rebuild the playlist in Wallpaper Engine"])
check("without the rebuild there are three", len(plan_rows(p, batch=1000, refresh=False)) == 3)
check("while the folders are being counted the captions are empty",
      all(c == "" for _, c in plan_rows(None, batch=5, refresh=True)))
check("the quota cycle is no news, until a new one begins", selection_line(p) == ""
      and selection_line(reset) == "All quotas exhausted — a new cycle restores every multiplier")
partial = preview(available_unique=640)
check("the last small batch keeps the current quota cycle",
      move_caption(partial) == "64 favorites · 64 with a Multiplier · 512 drawn from the rest"
      and selection_line(partial) == "Only 640 wallpapers with quota — this batch contains 640"
      and confirmation(partial, 39, refresh=False).notes[-1][2].startswith("This batch contains 640"))
check("[protected] folders are a fact, not an option",
      protected_line(preview(protected=2)) == "2 [protected] folders stay in myprojects"
      and protected_line(preview(protected=1)) == "1 [protected] folder stays in myprojects"
      and protected_line(p) == "")
check("the estimate is said when there is one, and left out when not",
      estimate_line(900) == "Takes about 15 min. You can keep using the app."
      and estimate_line(None) == "You can keep using the app.")

print("-- the shares, in words --")


def of_200(**changes) -> dict:
    shares = {k: changes.pop(k) for k in list(changes) if k.endswith(("_share", "_unit"))}
    return preview(count=200, available_unique=38012, shares=shares, **changes)


check("what the batch is made of", move_caption(of_200())
      == "20 favorites · 20 with a Multiplier · 160 drawn from the rest"
      and share_note(of_200()) == ("", f"The rest: by remaining quota from 38{NB}012 wallpapers"))
check("one favorite is one", move_caption(of_200(favorite_share=1, favorite_unit="number"))
      .startswith("1 favorite · 20 with"))
check("a new cycle is said there too",
      move_caption(reset).endswith(" drawn from the rest · new quota cycle"))
none = of_200(favorite_share=0, multiplier_share=0)
check("nothing reserved: the draw as it always was", share_note(none)
      == ("", f"Drawn by remaining quota from 38{NB}012 wallpapers")
      and move_caption(none) == "0 favorites · 0 with a Multiplier · 200 drawn from the rest")
check("asked for more than the batch", share_note(of_200(favorite_share=70, multiplier_share=50))
      == ("warn", "The shares ask for 240 of 200. Favorites go first.")
      and move_caption(of_200(favorite_share=70, multiplier_share=50))
      == "140 favorites · 60 with a Multiplier · 0 drawn from the rest")
check("exactly the batch", share_note(of_200(favorite_share=50, multiplier_share=50))
      == ("", "The shares fill the whole batch."))
few = {"favorites": 5, "multiplied": 3}
check("too few of one or of both, and the draw fills the gap",
      share_note(of_200(pools={"favorites": 5}))
      == ("warn", "Too few favorites: the draw fills the gap.")
      and share_note(of_200(pools={"multiplied": 3}))
      == ("warn", "Too few with a Multiplier: the draw fills the gap.")
      and share_note(of_200(pools=few)) == ("warn", "Too few for either share: the draw fills the gap."))
floor = of_200(pools={"favorites": 20, "multiplied": 22, "both": 10})
check("what depends on which favorites are drawn is a floor, and no warning",
      move_caption(floor) == "20 favorites · at least 12 with a Multiplier · up to 168 drawn from the rest"
      and share_note(floor)[0] == "")
check("favorites that cannot be read", share_note(of_200(pools={"favorites": 0}, favorites_problem="x"))
      == ("warn", "Favorites cannot be read, so none are reserved."))

print("-- the start confirmation --")
c = confirmation(p, 39, refresh=True, labels=("custom",), duplicates_folder="X:\\dupes")
check("it names the run", c.title == "Start run 39?")
check("and says what goes back and what is drawn",
      c.body == f"The 1{NB}000 folders now in myprojects go back to the reserve first, then "
                f"1{NB}000 are drawn from the 8{NB}204 wallpapers with quota.")
check("its steps follow the engine, the check being done already",
      [s[0] for s in c.steps] == ["Return the previous batch to the reserve",
                                  f"Move 1{NB}000 new folders in",
                                  "Rebuild the playlist in Wallpaper Engine"]
      and c.steps[0][1] == f"1{NB}000 folders go back · the reserve then holds 34{NB}421"
      and c.steps[1][1] == "100 favorites · 100 with a Multiplier · 800 drawn from the rest"
      and c.steps[2][1] == "custom · Wallpaper Engine restarts once")
check("a normal run has no notes", c.notes == ())
protected = confirmation(preview(protected=2), 39, refresh=False)
check("[protected] folders are said to stay, with the lock",
      protected.notes == (("neutral", "lock", "2 [protected] folders stay in myprojects, "
                                              "untouched."),)
      and len(protected.steps) == 2)
duplicated = confirmation(dupes, 39, refresh=False, duplicates_folder="X:\\dupes")
check("duplicates are said to go to the duplicates folder",
      duplicated.notes == (("neutral", "info", "3 of them are in the reserve already: they go "
                                               "to X:\\dupes, not back into the reserve."),))
resets = confirmation(reset, 39, refresh=False)
check("a reset draws from all, and says why, in warn",
      "drawn from all 34" in resets.body and "new cycle" in resets.body
      and resets.notes[-1][0] == "warn" and "earlier runs stay" in resets.notes[-1][2])
empty = confirmation(preview(in_dest=0, returning=0), 1, refresh=False)
check("with nothing to return, it says so",
      empty.body.startswith("myprojects holds nothing to return, so 1"))
noticed = confirmation(p, 39, refresh=False, notices=("history.json was missing.", ""))
check("the history's notice is repeated before a run", noticed.notes
      == (("warn", "warn", "history.json was missing."),))
dialog = start_dialog(c, None, embedded=True)
check("the dialog is neutral and says Start run",
      not dialog.is_destructive() and dialog.confirm_button().text() == "Start run"
      and dialog.step_titles()[0] == "Return the previous batch to the reserve")
dialog.deleteLater()

print("-- the broken folders --")
reserve_root = str(TMP / "broken-root")
found = [
    BrokenFolder("empty-one", REASON_EMPTY, reserve_root),
    BrokenFolder("shaders", REASON_SHADERS, reserve_root, files=4, size=20),
    BrokenFolder("clip", REASON_ORPHAN, reserve_root, entries=["a.mp4", "b.jpg", "c.png"],
                 files=3, size=2048, holds_media=True),
    BrokenFolder("many", REASON_ORPHAN, reserve_root, entries=["x.mp4"], files=90, size=1,
                 holds_media=True),
]
groups = broken_groups(found)
check("two groups: safe to delete, ticked; holds media, in warn, not ticked",
      [(g.title, g.tone, g.initially_checked, len(g.rows)) for g in groups]
      == [("Safe to delete", "ok", True, 2), ("Holds media", "warn", False, 2)])
check("a row says what is in the folder",
      [broken_reason(b) for b in found]
      == ["no files at all", "only Wallpaper Engine's shader cache",
          "no project.json · 1 video, 2 images inside",
          "no project.json · 90 files, media among them"])
check("and carries its path, to delete",
      groups[0].rows[0].data == str(Path(reserve_root) / "empty-one"))
check("the title counts them and says where",
      broken_title(found, "the reserve") == "4 broken folders found in the reserve")
check("the body says why they are listed and which to look at",
      broken_body(found, 10) == "Of the 10 folders checked, these have no project.json, so "
                                "Wallpaper Engine can never list or show them. 2 hold no "
                                "media and are safe to remove. 2 still hold video, images or "
                                "other media — look inside before deciding.")
dialog = broken_dialog(found, "the reserve", None, scanned=10, embedded=True)
check("the dialog ticks the safe ones only",
      [row.name for row in dialog.checked_rows()] == ["empty-one", "shaders"]
      and dialog.group_state(1) == Qt.Unchecked)
check("the button counts what is ticked, and deleting is danger",
      dialog.confirm_button().text() == "Delete 2 permanently" and dialog.is_destructive())
check("and it says deleting is permanent", any(
    w.accessibleName() == page_module.PERMANENT for w in dialog.findChildren(QWidget)))
dialog.deleteLater()

# ==== the history ======================================================================

print("-- the history --")
old = RunRecord(id="old00001", timestamp="2026-08-01 09:00:00", moved=["a", "b"],
                duplicates=["c"], returned=2, failed=["d"])
older = RunRecord(id="old00000", timestamp="2026-07-25 09:00:00", moved=["e"], returned=1)
new = RunRecord(id="new00002", timestamp="2026-09-19 13:41:00", moved=["f", "g"], returned=2)
metas = {"new00002": RunMeta(started="2026-09-19T13:41:00", finished="2026-09-19T13:58:12",
                             seconds=1032.4, result="stopped", batch=2,
                             log="rotator/run-new00002.log", stopped_after="move")}
rows = history_rows([new, old, older], metas)
check("one row a run, newest first, numbered from the oldest",
      [(r.number, r.id) for r in rows] == [(3, "new00002"), (2, "old00001"), (1, "old00000")])
check("a run from before run_meta.json: its start from the record, no time taken, no log",
      (rows[1].started, rows[1].seconds, rows[1].log, rows[1].from_side_file)
      == (datetime(2026, 8, 1, 9, 0), None, "", False))
check("and its result worked out from the record: a failure means problems",
      (rows[1].result, rows[2].result) == ("problems", "clean"))
check("a recorded run has its times, result and log",
      rows[0].result == "stopped" and rows[0].seconds == 1032.4
      and rows[0].finished == datetime(2026, 9, 19, 13, 58, 12)
      and rows[0].log == "rotator/run-new00002.log" and rows[0].from_side_file)
check("RESULT's words and hues", [result_words(r, f) for r, f in (
    ("clean", 0), ("problems", 2), ("problems", 1), ("problems", 0), ("stopped", 0),
    ("failed", 0))] == [("clean", "ok"), ("2 problems", "warn"), ("1 problem", "warn"),
                        ("problems", "warn"), ("stopped", "danger"), ("failed", "danger")])
check("the summary strip counts them",
      history_summary(rows) == ["3 runs", "1 clean", "1 with problems", "1 stopped",
                                "logs kept 30 days"])
text = history_csv(rows)
table = list(csv.reader(io.StringIO(text)))
check("the CSV has a header and a row per run",
      table[0] == list(CSV_COLUMNS) and len(table) == 4)
check("a recorded run's row, as it is",
      table[1] == ["3", "new00002", "2026-09-19 13:41:00", "2026-09-19 13:58:12", "1032.4",
                   "stopped", "2", "2", "0", "0", "2", "rotator/run-new00002.log"])
check("an old run's unknowns are left empty",
      table[2] == ["2", "old00001", "2026-08-01 09:00:00", "", "", "problems", "2", "2", "1",
                   "1", "", ""])
check("a run without its log is read back from its record",
      record_lines(old) == [("", "moved", "a"), ("", "moved", "b"),
                            ("", "dupe", "c — set aside as a duplicate"),
                            ("", "fail", "d — did not move")])

# ==== a finished run ======================================================================

print("-- a finished run, step by step --")
record = RunRecord(id="r1", timestamp="2026-09-19 13:41:00", moved=["m"] * 1000,
                   duplicates=["d"] * 3, returned=998, failed=["x", "y"])
meta = RunMeta(started="2026-09-19T13:41:00", finished="2026-09-19T13:58:00", seconds=1020,
               result="problems", batch=1000, returned_failed=["x", "y"],
               playlist_rebuilt=False,
               playlist_problem="Wallpaper Engine did not come back — start it by hand.",
               step_times={"check": "2026-09-19T13:42:00", "return": "2026-09-19T13:46:00",
                           "move": "2026-09-19T13:58:00", "playlist": "2026-09-19T13:58:10"})
steps_ = done_steps(record, meta, check=(0, 0))
check("its steps, with what each did and when it ended",
      [(s[1], s[2]) for s in steps_] == [
          ("none broken · 13:42", "done"),
          (f"998 returned · 3 set aside · 2 left behind · 13:46", "done"),
          (f"1{NB}000 moved · 13:58", "done"),
          ("Wallpaper Engine did not come back — start it by hand.", "failed")])
check("a step with failures says so in warn", steps_[1][3] == "warn")
check("the playlist not rebuilt is stale; rebuilt since, it is not",
      playlist_stale(meta) and not playlist_stale(meta, rebuilt=True))
rebuilt = done_steps(record, meta, rebuilt=True)
check("rebuilt since, the step says so", rebuilt[-1][1:3]
      == ("rebuilt since, with “Rebuild playlist now”", "done"))
check("the title counts the problems",
      result_title(38, "problems", 2) == "Run 38 finished with 2 problems"
      and result_title(39, "clean", 0) == "Run 39 finished cleanly"
      and result_title(40, "stopped", 0, "return") == "Run 40 was stopped after the return"
      and result_title(41, "failed", 0) == "Run 41 failed")
check("the sentence says what moved and what did not",
      result_sentence(record, meta) == f"1{NB}000 folders moved in, 998 returned. 2 folders "
                                       "could not be moved and stayed where they were. The "
                                       "playlist did not rebuild.")
clean = RunRecord(id="r2", timestamp="2026-09-19 09:02:00", moved=["m"] * 1000, returned=1000)
clean_meta = RunMeta(result="clean", batch=1000, playlist_rebuilt=True,
                     playlist=["Playlist rebuilt with 1000 wallpapers (custom)."],
                     step_times={"playlist": "2026-09-19T09:18:00"})
check("a clean run is swapped, nothing left behind, and the playlist rebuilt at a time",
      result_sentence(clean, clean_meta) == f"1{NB}000 folders swapped, nothing left behind. "
                                            f"Wallpaper Engine's playlist was rebuilt with "
                                            f"1{NB}000 wallpapers at 09:18.")
stopped = RunMeta(result="stopped", stopped_after="return", playlist_rebuilt=False)
check("a run stopped after the return says nothing new came in",
      result_sentence(RunRecord("r3", "2026-09-19 09:00:00", returned=412), stopped)
      == "412 folders went back to the reserve; nothing new was moved in, and the playlist "
         "was left as it was.")
moved_only = done_steps(RunRecord("r3", "2026-09-19 09:00:00", returned=412), stopped)
check("and its move did not run", moved_only[1][1:3] == ("not run — stopped after the return",
                                                        "pending"))
check("a failed run says why first",
      result_sentence(RunRecord("r4", "2026-09-19 09:00:00", returned=3), RunMeta(result="failed"),
                      error="Unexpected error: disk full")
      .startswith("Unexpected error: disk full. By then 0 folders had moved in"))
playlist = PlaylistProgress("Monitor1", 0, 1000, 1000, 0, "", "26 Sep 09:00", True)
check("the Tracker's note: counting again, and when it is time to rotate",
      tracker_note(playlist, NOW) == f"The Tracker is counting again — 1{NB}000 on the playlist, "
                                     "time to rotate ≈26 Sep.")
check("and nothing before it has counted", tracker_note(None, NOW) == "")

print("-- the header and the sidebar --")
check("idle: nothing running, the last run and how it ended",
      idle_subtitle(datetime(2026, 9, 19, 13, 58), "clean", NOW)
      == "Nothing running · last run finished 13:58"
      and idle_subtitle(None, None, NOW) == "Nothing running · no run yet"
      and idle_subtitle(datetime(2026, 9, 18, 9, 0), "problems", NOW)
      == "Nothing running · last run finished with problems Fri 09:00"
      and idle_subtitle(datetime(2026, 9, 18, 9, 0), "clean", NOW, ended=False)
      == "Nothing running · last run Fri 09:00")
tracker = RunTracker("run", run_steps(check=True, playlist=True), number=38, batch=1000,
                     started=datetime(2026, 9, 19, 13, 41))
tracker.enter(2, NOW)
check("running: the run, when it started, which step",
      running_subtitle(tracker) == "Run 38 · started 13:41 · step 3 of 4")
check("done: the run, when, how",
      done_subtitle(39, "clean", datetime(2026, 9, 19, 9, 18), 0, NOW)
      == "Run 39 · finished 09:18 · clean"
      and done_subtitle(38, "problems", datetime(2026, 9, 19, 13, 58), 2, NOW)
      == "Run 38 · finished 13:58 with 2 problems")


class Snap(dict):
    def __getitem__(self, key):
        return self.get(key, Reading())


center = services.JobCenter()
snap = Snap()
check("a Rotator not read yet says nothing", nav_state(center, snap) == NavState())
snap[LAST_RUN] = Reading(RunSummary(38, "x", None, "clean", 1000, 998, 0, 0), 1.0)
check("after a run: ready for the next", nav_state(center, snap).text == "ready · run 39")
job = center.start("rotator", "Checking folders")
check("a job without a count yet: working", nav_state(center, snap)
      == NavState.status("working", below=True))
job.update("step 1 of 4 — checking", 10, 100)
check("with a count: its bar", nav_state(center, snap) == NavState.progress(10, 100))
job.finish("clean", "")
long_path = "X:\\a\\very\\long\\path\\to\\the\\wallpaper_engine\\projects\\myprojects"
check("a path's end is the part a summary shows",
      short_path(long_path, 30) == "…\\projects\\myprojects"
      and short_path("X:\\reserve") == "X:\\reserve")

# ==== the run under way: the state machine ================================================

print("-- events to states --")
track = RunTracker("run", run_steps(check=True, playlist=True), number=39, batch=3,
                   started=NOW)
check("before any event: the run, starting", track.title() == "Run 39"
      and track.sentence() == "Starting…" and track.states == ["pending"] * 4)
track.event(ProgressEvent("scan", "Checking 10 folders for a project.json...", 0, 10, step=0), NOW)
track.event(ProgressEvent("scan", "Checked 10 of 10", 10, 10, step=0), NOW)
check("the check is step 1, active, counted",
      track.states[0] == "active" and track.title() == "Run 39 · step 1 of 4"
      and track.step_rows()[0][1:3] == ("10 / 10", "active"))
track.broken = 0
later = NOW + timedelta(minutes=1)
track.event(ProgressEvent("return", "Returning 2 folders from myprojects...", 0, 2,
                          kind="step 2", step=1), later)
track.event(ProgressEvent("return", "Returned alpha", 1, 2, kind="returned", step=1), later)
track.event(ProgressEvent("return", "Failed to return beta: in use", 2, 2, level="ERROR",
                          kind="fail", step=1), later)
check("entering the return ends the check, with its time",
      track.states[:2] == ["done", "active"]
      and track.step_rows()[0][1] == "none broken · 13:45")
check("the return counts what it did, and what it left",
      (track.returned, track.failed, track.fails[1]) == (1, 1, 1)
      and track.activity == "Failed to return beta: in use")
check("the status line's words say which step",
      track.status_text() == "step 2 of 4 — returning 2 folders to the reserve")
track.event(ProgressEvent("select", "Reserve: 9 | used: 0 | unique available: 9", step=2), later)
check("the draw is the move step, uncounted", track.sentence() == "Drawing the new batch at random"
      and track.step_rows(None)[2][1:3] == ("working", "active"))
track.event(ProgressEvent("move", "Moving 3 folders into myprojects...", 0, 3, kind="step 3",
                          step=2), later)
track.event(ProgressEvent("move", "Moved gamma", 1, 3, kind="moved", step=2), later)
check("moving: the count, the time left, the folder just moved",
      track.step_rows("≈1 min left")[2][1] == "1 / 3 · ≈1 min left"
      and track.activity == "gamma → myprojects"
      and track.sentence() == "Moving 3 folders into myprojects")
check("the return is done, in warn for what it left behind",
      track.step_rows()[1][1:] == ("1 returned · 1 left behind · 13:45", "done", "warn"))
track.event(ProgressEvent("playlist", "Playlist rewritten with 3 wallpapers: custom.", 2, 3,
                          step=3), later)
track.event(ProgressEvent("playlist", "Wallpaper Engine is running again.", 3, 3, step=3), later)
track.finish("clean", later)
check("finished: every step done, the playlist rebuilt and restarted",
      track.state == "clean" and track.states == ["done"] * 4
      and track.step_rows()[3][1] == "rebuilt · restarted · 13:45")
check("the metrics", track.metrics() == [(1, "moved in"), (1, "returned"), (0, "duplicates"),
                                         (1, "problems", "warn")])
failing = RunTracker("run", run_steps(check=False, playlist=False), number=2)
failing.event(ProgressEvent("move", "Moving 1 folders", 0, 1, step=1), NOW)
failing.event(ProgressEvent("error", "Unexpected error: disk full", level="ERROR"), NOW)
failing.finish("failed", NOW)
check("a failure fails the step under way, with the error",
      failing.states == ["pending", "failed"] and failing.step_rows()[1][1:3]
      == ("Unexpected error: disk full", "failed"))

# ==== the page ===============================================================================

print("-- no disk from the constructor --")
GUARDED = [(builtins, "open"), (io, "open"), (os, "stat"), (os, "lstat"), (os, "scandir"),
           (os, "listdir"), (os.path, "isdir"), (os.path, "isfile"), (os.path, "exists"),
           (Path, "stat"), (Path, "exists"), (Path, "is_dir"), (Path, "is_file"),
           (Path, "iterdir"), (Path, "read_text"), (Path, "read_bytes"), (Path, "open")]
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


def guarded(fn):
    for owner, name in GUARDED:
        guard(owner, name)
    try:
        return fn()
    finally:
        for (owner, name), real in originals.items():
            setattr(owner, name, real)
        originals.clear()


svc = services.Services(data_dir=TMP / "data")
services.install(svc)
RESERVE, MYPROJECTS, DUPES = TMP / "reserve", TMP / "myprojects", TMP / "dupes"
for folder in (RESERVE, MYPROJECTS, DUPES):
    folder.mkdir()
config = Config(source=str(RESERVE), destination=str(MYPROJECTS), duplicates=str(DUPES),
                count=2, refresh_playlist=False)
config.save()
page = guarded(lambda: RotatorPage(config, svc, index=LibraryIndex(TMP / "library_meta.json")))
check(f"building the page reads nothing from the disk ({on_gui_thread} were read)",
      on_gui_thread == [])
check("and has not read the history yet", page.history is None and page.state == "idle")


class Host(QWidget):
    def __init__(self):
        super().__init__()
        self.column = QVBoxLayout(self)
        self.resize(1280, 860)


host = Host()
host.column.addWidget(page)
host.move(400, 400)
host.show()
answers: list = []


def answer(dialog):
    """Every question answered yes, the way a click on its button would."""
    answers.append(dialog)
    if dialog.__class__.__name__ == "ConfirmDialog":
        dialog._answer(True)
        return dialog.result_value()
    return True


page._answer = answer
page.on_shown()
check("shown, it reads the history, lists the folders and counts the next run",
      page.history is not None
      and wait_for(lambda: page.facts is not None and page.facts.preview is not None)
      and page.texts()["next"]["run"] == "run 1")
check("an empty reserve says so, with nothing to draw", wait_for(
    lambda: page.summary.items()[:1] == ["0 folders"]))

print("-- a run end to end: check, clean up, confirm, rotate --")


def make(root: Path, name: str, files: dict[str, bytes]) -> None:
    folder = root / name
    folder.mkdir(parents=True, exist_ok=True)
    for rel, data in files.items():
        (folder / rel).write_bytes(data)


for name in ("fresh-a", "fresh-b", "fresh-c"):
    make(RESERVE, name, {"project.json": b'{"title":"t","type":"video"}', "a.mp4": b"x" * 10})
make(RESERVE, "hollow", {})
make(RESERVE, "clip-only", {"clip.mp4": b"y" * 5})
make(MYPROJECTS, "old-a", {"project.json": b"{}"})
make(MYPROJECTS, "[protected] keep", {"project.json": b"{}"})
page.refresh()
check("the reserve is listed once the names are known",
      wait_for(lambda: len(page.models["reserve"].items()) == 5))
answers.clear()
page.messages.clear()
page.start_rotation()
check("Start runs the check first, as step 1 of 3",
      wait_for(lambda: page.state == "running") and page.tracker is not None
      and [s.key for s in page.tracker.steps] == ["check", "return", "move"])
check("the run ends", wait_for(lambda: page.state == "done", 30_000))
kinds = [type(d).__name__ for d in answers]
check("it asked about the broken folders, then to start the run",
      kinds == ["ConfirmDialog", "ConfirmDialog"] and answers[0].is_destructive()
      and answers[0].title() == "2 broken folders found in the reserve"
      and answers[1].title() == "Start run 1?")
check("only the safe broken folder was deleted; the one holding media was left (the draw "
      "may have moved it in)",
      not (RESERVE / "hollow").exists()
      and ((RESERVE / "clip-only").exists() or (MYPROJECTS / "clip-only").exists()))
view = page.done_view
check("the done state: the run, cleanly, with its steps and the check's findings",
      view is not None and view.result == "clean" and view.check == (2, 1)
      and page.texts()["result"]["title"] == "Run 1 finished cleanly"
      and [r[2] for r in page.texts()["steps"]] == ["done", "done", "done"]
      and page.texts()["steps"][0][1].startswith("2 broken · 1 deleted"))
check("the [protected] folder stayed in myprojects",
      (MYPROJECTS / "[protected] keep").exists() and page.done_view.meta.protected == 1)
check("the table shows the history, the run marked ok",
      page.view == "history" and page.models["history"].marked == (view.record.id, "ok")
      and page.models["history"].item_rows() == 1)
check("the subtitle says it finished cleanly", page.subtitle().startswith("Run 1 · finished")
      and page.subtitle().endswith("· clean"))
journal = [e.kind for e in svc.journal.recent(6)]
check("the journal has the check, the clean-up, the start and the end",
      journal[:4] == ["run.clean", "run.started", "cleanup.clean", "check.problems"])
check("the status line's job ended clean", svc.jobs.last_finished("rotator").result == "clean")
log = TMP / "data" / "logs" / "rotator" / f"run-{view.record.id}.log"
lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
check("its log is a file of its own", len(lines) > 3
      and sum(line.split("\t")[1] == "moved" for line in lines) == 2)
answers.clear()
page.open_run_log(view.record.id)
check("Log reads the run's file back", answers and answers[-1].log.model().lines()
      and "moved" in [line.kind for line in answers[-1].log.model().lines()])
page.next_run_view()
check("Next run goes back to setting up the next", page.state == "idle"
      and page.view == "reserve" and wait_for(lambda: page.texts()["next"]["run"] == "run 2"))

print("-- the job's words and counts --")
page.tracker = RunTracker("run", run_steps(check=True, playlist=False), number=7, batch=2,
                          started=NOW)
page._job = services.begin("rotator", "Run 7", activity="run")
page._job_words = ""
page._set_state("running")
page._event(ProgressEvent("return", "Returning 2 folders", 0, 2, step=1))
page._event(ProgressEvent("return", "Returned m1", 1, 2, kind="returned", step=1))
live = svc.jobs.current()
check("a run's step and count reach the status line",
      live.phase_text == "step 2 of 3 — returning 2 folders to the reserve"
      and (live.done, live.total) == (1, 2))
page._event(ProgressEvent("select", "Reserve: 7 | used: 4 | unique available: 4", step=2))
check("a step that starts uncounted clears the count before it",
      live.phase_text == "step 3 of 3 — drawing the new batch at random"
      and (live.done, live.total) == (0, 0))
page._event(ProgressEvent("cancel", "Stop requested", level="WARN", kind="stop"))
check("an event of no step keeps the words", live.phase_text.startswith("step 3 of 3"))
check("the running panel says so",
      wait_for(lambda: page.texts()["run"]["title"] == "Run 7 · step 3 of 3"))


class FakeWorker:
    """A rotation that has ended, as the page reads one."""

    def __init__(self, result, meta=None, error=""):
        self.result, self.meta = result, meta
        self.job = SimpleNamespace(error=error)
        self.stopped = False

    def isRunning(self):
        return True

    def stop_after_step(self):
        self.stopped = True


page.rotation_worker = worker = FakeWorker("stopped")
page.stop_after_step()
check("Stop after this step asks the run to stop between steps (gate G7 A)",
      worker.stopped and page.tracker.stopping
      and page.texts()["run"]["stop"] == "Stopping after this step…"
      and not page.texts()["run"]["stop_enabled"])
record = RunRecord(id="run00007", timestamp="2026-09-28 14:00:00", moved=["r2", "r3"],
                   duplicates=["m2"], returned=1, failed=["r4"])
page.history.runs.insert(0, record)
page.rotation_worker = FakeWorker("problems", RunMeta(result="problems", batch=2,
                                                      moved_failed=["r4"]))
page._on_finished(record)
entries = [(e.kind, e.title, e.detail, e.run) for e in svc.journal.recent(2)]
number = len(page.history.runs)
check("a run with a failure ends with problems, numbered from the history",
      svc.jobs.last_finished("rotator").result == "problems"
      and entries[0] == ("run.problems", f"Run {number} finished with 1 problem",
                         "2 moved in · 1 returned · 1 duplicate · 1 failed", "run00007"))
check("… and its duplicates set aside are an entry of their own",
      entries[1][:2] == ("duplicates.set_aside", "1 duplicate set aside")
      and entries[1][3] == "run00007")
check("and the page shows it done with problems, the failure retryable",
      page.state == "done" and page.texts()["result"]["retry"] == "Retry the 1 failure"
      and page.texts()["result"]["tone"] == "warn")
page._job = services.begin("rotator", "Run 9", activity="run")
page._cancelled = True
page.tracker = RunTracker("run", run_steps(check=False, playlist=False), number=9)
page.rotation_worker = FakeWorker("stopped")
unrecorded = RunRecord(id="run00009", timestamp="2026-09-28 15:00:00", returned=1)
page.messages.clear()
page._on_finished(unrecorded)
entry = svc.journal.recent(1)[0]
check("a run stopped before it was recorded has no number and no run id",
      (entry.kind, entry.title, entry.run) == ("run.stopped", "The rotation was stopped", None))
check("and the page says nothing moved", page.messages[-1]
      == ("info", "The rotation was stopped before it moved anything."))

print("-- retry and rebuild --")
page.next_run_view()
for name in ("stuck-a",):
    make(RESERVE, name, {"project.json": b"{}"})
failed_run = RunRecord(id="run00010", timestamp="2026-09-29 10:00:00", moved=["fresh-a"],
                       returned=0, failed=["stuck-a"])
page.history.add(failed_run)
failed_meta = RunMeta(result="problems", batch=2, moved_failed=["stuck-a"],
                      log=rmeta.run_log_name("run00010"))
rmeta.record_meta("run00010", failed_meta)
page.done_view = DoneView(failed_run, failed_meta, len(page.history.runs))
page._set_state("done")
answers.clear()
page.retry_failures()
check("Retry asks first, naming what it moves",
      answers and answers[0].title() == "Retry the 1 failure?"
      and answers[0].step_titles() == ["Move 1 folder into myprojects"])
check("and runs, and the run is clean after", wait_for(lambda: page.state == "done"
                                                      and page.retry_worker is None, 30_000)
      and failed_run.failed == [] and (MYPROJECTS / "stuck-a").exists()
      and page.done_view.result == "clean")
check("the retry is journalled", svc.journal.recent(1)[0].kind == "retry.clean")


class FakeRefresh:
    """Wallpaper Engine's side of a rebuild, stood in for: nothing is closed."""

    def __init__(self, destination, progress, candidates=None):
        self.progress, self.problems, self.summary = progress, [], []
        self.rebuilt, self.restarted = False, True

    def prepare(self):
        self.progress(ProgressEvent("playlist", "Closing Wallpaper Engine...", 0, 3))

    def finish(self, completed, why=None):
        self.rebuilt = True
        self.summary.append("Playlist rebuilt with 3 wallpapers (custom).")
        self.progress(ProgressEvent("playlist", "Playlist rewritten with 3 wallpapers: custom.",
                                    3, 3))


real_refresh = runner.PlaylistRefresh
runner.PlaylistRefresh = FakeRefresh
try:
    stale_meta = RunMeta(result="problems", playlist_rebuilt=False,
                         playlist_problem="Wallpaper Engine did not come back — start it by hand.")
    page.done_view = DoneView(failed_run, stale_meta, len(page.history.runs))
    page._set_state("done")
    check("a playlist that did not rebuild offers to rebuild it now",
          page.steps.stale.isVisibleTo(page) and page.steps.rebuild.isVisibleTo(page))
    answers.clear()
    page.rebuild_playlist()
    check("Rebuild playlist now asks, then rebuilds",
          answers and answers[0].title() == "Rebuild the playlist now?"
          and wait_for(lambda: page.rebuild_worker is None and page.state == "done"))
    check("and the note goes: the playlist is right now",
          page.done_view.rebuilt and not page.steps.stale.isVisibleTo(page))
    check("the rebuild is journalled", svc.journal.recent(1)[0].kind == "rebuild.clean")
finally:
    runner.PlaylistRefresh = real_refresh

print("-- the history view and its log --")
page.next_run_view()
page.show_view("history")
answers.clear()
page.open_run_log("run00010")
check("a run's Log opens its file, or says it was not kept",
      answers and ("not kept" in answers[-1].body() or answers[-1].log.model().lines()))
old_record = RunRecord(id="ancient1", timestamp="2025-01-01 09:00:00", moved=["q"], returned=1)
page.history.runs.append(old_record)
page._history_changed()
answers.clear()
page.open_run_log("ancient1")
check("an old run's log was not kept: its record is shown instead",
      "ran before runs kept a log" in answers[-1].body()
      and [line.message for line in answers[-1].log.model().lines()] == ["q"])
out = TMP / "export.csv"
page_module.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(out), "CSV"))
page.messages.clear()
page.export_history()
exported = list(csv.reader(out.read_text(encoding="utf-8-sig").splitlines()))
check("Export as CSV writes the rows it shows",
      exported[0] == list(CSV_COLUMNS) and len(exported) == len(page.history.runs) + 1
      and page.messages[-1][0] == "ok")

print("-- duplicates --")
chosen = [DuplicateFolder("dup-a", 2048, 3, 0.0, in_reserve=True),
          DuplicateFolder("dup-b", 1024, 1, 0.0, in_reserve=False)]
title, body, destructive, button = duplicates_confirmation("delete", chosen, "X:\\dupes",
                                                           "X:\\reserve")
check("deleting names the count and the size, and is permanent",
      (title, destructive, button) == ("Delete 2 duplicates permanently?", True,
                                       "Delete 2 permanently")
      and "3 KB" in body and "Recycle Bin" in body)
title, body, destructive, button = duplicates_confirmation("replace", chosen, "X:\\dupes",
                                                           "X:\\reserve")
check("moving back says which replace a folder in the reserve, which is deleted",
      destructive and "1 replaces a folder of the same name there" in body
      and button == "Move 2 back")
title, body, destructive, button = duplicates_confirmation("replace", chosen[1:], "X:\\dupes",
                                                           "X:\\reserve")
check("and with nothing to replace, it is not a destructive question", not destructive)

# ==== 33 000 rows ==============================================================================

print("-- the reserve, 33 000 rows --")
data = page_module.load_rotator_fixture()
names = page_module.fixture_names(data, 33_000)
runs = [RunRecord(id=f"x{i}", timestamp=f"2026-0{1 + i % 9}-10 09:00:00",
                  moved=names[i * 1000:(i + 1) * 1000]) for i in range(30)]
usage = History(runs).usage()
infos = {name: FolderInfo(name, title=name, kind="scene", workshop_id=str(k),
                          size=k * 1000) for k, name in enumerate(names)}


def build():
    model = LibraryModel()
    model.root = str(TMP / "not-there")
    model.usage, model.infos, model.sizes = usage, infos, {}
    model.authors = {str(k): "Marlow" for k in range(0, 33_000, 3)}
    started = time.perf_counter()
    model.set_names(names)
    return model, time.perf_counter() - started


model, took = guarded(build)
check(f"the model takes 33 000 names in {took * 1000:.0f} ms (under 400), reading nothing",
      took < 0.4 and on_gui_thread == [] and model.item_rows() == 33_000)
check("sorted by name from the start", model.item_at(0) == sorted(names, key=str.casefold)[0])
check("a row says what the index and the history know",
      model.cell(names[3], 1) == "Marlow" and model.cell(names[3], 2) == "scene"
      and model.cell(names[3], 3) == fmt.size(3000))
check("New is never used; a used one has its day",
      model.cell(names[32_999], 5).variant == "New" and model.cell(names[0], 5) is None
      and model.cell(names[0], 4) not in ("", "never"))
host2 = Host()
table = page_module.Table()
table.setModel(model)
host2.column.addWidget(table)
host2.move(400, 400)
host2.show()
wait_for(lambda: False, 100)


def scroll():
    bar = table.verticalScrollBar()
    steps = []
    for k in range(60):
        started = time.perf_counter()
        bar.setValue((k * 997) % max(1, bar.maximum()))
        table.viewport().repaint()
        steps.append(time.perf_counter() - started)
    table.request_visible_thumbs()
    return sorted(steps)[int(len(steps) * 0.95) - 1]


p95 = guarded(scroll)
check(f"scrolling 33 000 rows: a step takes {p95 * 1000:.1f} ms at p95 (under 30), "
      "with nothing read on the window's thread", p95 < 0.030 and on_gui_thread == [])
started = time.perf_counter()
model.sort(3, Qt.DescendingOrder)
check(f"sorting by size takes {1000 * (time.perf_counter() - started):.0f} ms (under 400)",
      time.perf_counter() - started < 0.4 and model.item_at(0) == names[32_999])
model.set_filter(lambda name: model.matches(name, "1000"))
check("the filter narrows by name", 0 < model.item_rows() < 100)
model.infos[names[5]] = FolderInfo(names[5], unidentified=True)
check("an Unidentified folder widens the chip column to fit its chip",
      model.fit_chips() and model.columns[5].width > page_module.chip_size("New").width())
host2.close()

# ==== favorites ================================================================================

print("-- favorites --")
from app.pages.favorites_ui import SETTLE_MS                               # noqa: E402

SETTLED = SETTLE_MS + 150         # ms by which the counts and the filter have followed a change
FAV_ROOT = str(Path("X:/reserve"))
fav_names = ["alder", "birch", "cedar", "dune", "elm", "fern", "[protected] gorse"]


def in_reserve(name: str) -> str:
    return os.path.join(FAV_ROOT, name)


service = FakeFavorites(on=[in_reserve(n) for n in ("birch", "elm", "gorse")])
fav_page = RotatorPage(Config(source=FAV_ROOT, destination=str(Path("X:/myprojects")), duplicates=""),
                       svc, favorites=service)
fav_page._set_roots()
fav_model, fav_table = fav_page.models["reserve"], fav_page.tables["reserve"]
fav_model.set_names(fav_names)
fav_page.models["current"].set_names(["alder", "elm"])
fav_host = Host()
fav_host.column.addWidget(fav_page)
fav_host.move(400, 400)
fav_host.show()
fav_page._apply_filter()
wait_for(lambda: False, 150)
fav_opened: list = []
real_open = page_module.open_in_explorer
page_module.open_in_explorer = lambda folder, failed: fav_opened.append(folder)


def fav_shown() -> list[str]:
    return [fav_model.item_at(row) for row in range(fav_model.rowCount())]


def fav_mark(name: str) -> str:
    return fav_model.cell(name, 0).mark


def fav_click(name: str) -> int:
    """A click on a row's heart, with the mouse."""
    row = fav_shown().index(name)
    middle = fav_table.rowViewportPosition(row) + fav_table.rowHeight(row) / 2
    QTest.mouseClick(fav_table.viewport(), Qt.LeftButton,
                     pos=fav_table.mark_box(0, middle).center().toPoint())
    return row


check("each folder has its mark, a [protected] one beside its lock",
      [fav_mark(n) for n in ("alder", "birch", "[protected] gorse")] == ["off", "on", "on"]
      and fav_model.cell("[protected] gorse", 0).icon == "lock")
check("without the service every mark is unknown, and none is called \"not a favorite\"",
      LibraryModel().cell("alder", 0).mark == "unknown")
check("the summary and the button count the shown view's favorites",
      "3 favorites" in fav_page.summary.items() and fav_page.favorites.button.note() == "3")
row = fav_click("alder")
check("a click on the heart changes that folder's mark and does not open it",
      service.calls == [("toggle", in_reserve("alder"))] and fav_opened == []
      and fav_mark("alder") == "on")
check("and plays on its row", (fav_table.mark_change(row) or ("",))[0] == "add")
check("the counts follow", wait_for(lambda: "4 favorites" in fav_page.summary.items())
      and fav_page.favorites.button.note() == "4")

fact_reads: list = []
fav_page._facts_timer.stop()
fav_page._facts_timer.timeout.connect(lambda: fact_reads.append(1))
fav_click("cedar")
check("and the split's, which say how many have quota", wait_for(lambda: fact_reads == [1]))
fav_page.state = "running"
fact_reads.clear()
fav_click("cedar")
wait_for(lambda: False, SETTLED)
check("which a run leaves alone", not fav_page._facts_timer.isActive() and fact_reads == [])
fav_page.state = "idle"

counted: list = []
real_folders = fav_model.folders
fav_model.folders = lambda: counted.append(1) or real_folders()
for _ in range(30):
    service.changed.emit()
wait_for(lambda: False, SETTLED)
check(f"a burst of changes counts them once ({len(counted)})", len(counted) == 1)
del fav_model.folders

fav_page.favorites.button.click()
check("Favorites leaves the favorites only", fav_model.favorites_only
      and fav_shown() == ["[protected] gorse", "alder", "birch", "elm"])
check("and the footer counts those", fav_page.footer.text() == "4 favorites")
fav_page.filter.setText("l")
check("together with the text", wait_for(lambda: fav_shown() == ["alder", "elm"])
      and fav_page.footer.text() == "2 of 7 folders")
fav_page.filter.setText("nowhere")
check("a filter nothing matches says so", wait_for(lambda: fav_shown() == [])
      and fav_model.empty_text == "No folder matches this filter.")
fav_page.filter.setText("l")
wait_for(lambda: len(fav_shown()) == 2)
fav_page.show_view("current")
check("and in Current too, with Current's own count",
      fav_page.models["current"].item_rows() == 2 and fav_page.favorites.button.note() == "2")
fav_page.show_view("history")
check("History has no such filter", not fav_page.favorites.button.isVisible())
fav_page.show_view("reserve")
fav_page.filter.setText("")
wait_for(lambda: len(fav_shown()) == 4)
fav_click("birch")
wait_for(lambda: False, SETTLED)
check("a heart removed while only favorites show leaves its row where it is",
      fav_shown() == ["[protected] gorse", "alder", "birch", "elm"] and fav_mark("birch") == "off"
      and "3 favorites" in fav_page.summary.items())
service.elsewhere(in_reserve("fern"))
check("a change made elsewhere is let in, and still does not take that row away",
      wait_for(lambda: fav_shown() == ["[protected] gorse", "alder", "birch", "elm", "fern"]))
fav_page.filter.setText("b")
wait_for(lambda: False, SETTLED)
fav_page.filter.setText("")
check("it goes once the filter is used again",
      wait_for(lambda: fav_shown() == ["[protected] gorse", "alder", "elm", "fern"]))
fav_click("elm")
fav_page._refilter()
check("removed and filtered again, a row is gone", "elm" not in fav_shown())
service.refuse(in_reserve("elm"), "a made-up reason")
check("and listed again once the change is refused, with the count",
      wait_for(lambda: "elm" in fav_shown()) and "4 favorites" in fav_page.summary.items()
      and fav_page.favorites.button.note() == "4")
looks: list = []
real_keep = fav_model._filter
fav_model._filter = lambda item: looks.append(item) or real_keep(item)
fav_click("fern")
wait_for(lambda: False, SETTLED)
check(f"after one's own click only that row is looked at again ({looks})", set(looks) <= {"fern"})
fav_click("fern")
fav_page._refilter()
before = set(service.on)
service.elsewhere(*(in_reserve(n) for n in ("elm", "alder", "fern", "gorse")))
check("with no favorite left, the list says how to add one", wait_for(lambda: fav_shown() == [])
      and fav_model.empty_text == "No favorites yet. Click the heart beside a name to add one.")
fav_model.set_names([])
fav_page._render_table_bars()
check("but not of a list that is still being read, or is empty", fav_model.empty_text == "")
fav_model.set_names(fav_names)
fav_page._apply_filter()
service.on = before
service.changed.emit()
wait_for(lambda: len(fav_shown()) == 4)
fav_page.favorites.button.click()
check("Favorites off again shows every folder", len(fav_shown()) == len(fav_names)
      and fav_model.empty_text == "" and fav_page.footer.text() == "7 folders")

fav_table.sort_by_mark()
first = ["[protected] gorse", "alder", "elm", "fern"]
check("sorted by the mark: favorites first, by name within",
      fav_shown() == [*first, "birch", "cedar", "dune"])
fav_click("elm")
service.elsewhere(in_reserve("cedar"))
wait_for(lambda: False, SETTLED)
check("neither a click nor a change made elsewhere moves a row",
      fav_shown() == [*first, "birch", "cedar", "dune"])
fav_table.sort_by_mark()
check("until the sort is used again",
      fav_shown() == ["[protected] gorse", "alder", "cedar", "fern", "birch", "dune", "elm"])


class Quota:
    def __init__(self, **left):
        self.left = left

    def multiplier(self, name):
        return self.left.get(name, 1)

    remaining = multiplier


fav_model.quota = Quota()
fav_table.sort_by(page_module.LIBRARY_REMAINING, Qt.DescendingOrder)
fav_table.sort_by_mark()
fav_click("alder")
fav_page._quota_updated(Quota(dune=9, fern=7))
check("a new Remaining is put in order within the marks, and the row clicked keeps its place among them",
      fav_shown()[0] == "fern" and fav_shown()[4] == "dune" and "alder" in fav_shown()[:4]
      and fav_model.mark_order() == Qt.AscendingOrder)

fav_model.deleting.add("fern")
service.calls.clear()
fav_click("fern")
check("a folder being deleted keeps its mark and takes no click",
      service.calls == [] and fav_mark("fern") == "on")
fav_model.deleting.clear()
service.loaded = False
service.changed.emit()
check("before the first look at the file, the marks are being read, and Steam is not to blame",
      wait_for(lambda: fav_page.favorites.button.toolTip() == "The favorites are being read")
      and fav_model.cell("elm", 0).mark_tip == "Not known yet: the favorites are being read")
service.loaded = True
service.problem = "favorites.sqlite could not be used: file is not a database"
service.changed.emit()
fav_click("elm")
check("marks that cannot be read are unknown, take no click and are not counted",
      fav_mark("elm") == "unknown" and service.calls == [] and fav_opened == []
      and wait_for(lambda: "favorites not known" in fav_page.summary.items())
      and fav_page.favorites.button.note() == "")
page_module.open_in_explorer = real_open
fav_host.close()

# ==== the copies that are already there ==========================================================

print("-- the old copies --")
OLD = TMP / "old copies"
for folder in ("reserve/101", "myprojects/102", "lonely/103"):
    (OLD / folder).mkdir(parents=True)


def old_page(service, source="reserve", destination="myprojects"):
    return RotatorPage(Config(source=str(OLD / source), destination=destination and str(OLD / destination),
                              duplicates=""), svc, favorites=service,
                       index=LibraryIndex(TMP / "old copies.json"))


def imports(service) -> list:
    return [call[1] for call in service.calls if call[0] == "import"]


def walk(page) -> None:
    page._start_library()
    wait_for(lambda: page._library is not None and page._walked == page._library_roots, 5000)


waiting = FakeFavorites()
waiting.copies_pending = True
old = old_page(waiting)
old._index.load()
waiting.changed.emit()
check("nothing is marked before the folders have been read", imports(waiting) == [])
walk(old)
check("once they are, the reserve's and myprojects' folders are handed over",
      imports(waiting) == [[["101"], ["102"]]])
old._set_state("running")
waiting.changed.emit()
check("not while a rotation runs", len(imports(waiting)) == 1)
old._set_state("idle")
check("but once it has ended", len(imports(waiting)) == 2)
asked: list = []
old._facts_timer.timeout.connect(lambda: asked.append(1))
waiting.copies_marked.emit(2)
check("the next run's facts are asked for again once they are marked",
      wait_for(lambda: asked, 3000))
old._stop_library(wait=True)

late = FakeFavorites()                      # Steam's list arrives after the walk
page_late = old_page(late)
walk(page_late)
late.changed.emit()
before_list = imports(late)
late.copies_pending = True
late.changed.emit()
check("Steam's list arriving last starts it", before_list == [] and len(imports(late)) == 1)
page_late._stop_library(wait=True)

only = FakeFavorites()
only.copies_pending = True
page_only = old_page(only, "lonely", "")
walk(page_only)
check("myprojects is left out when it is not set", imports(only) == [[["103"]]])
page_only._stop_library(wait=True)

gone = FakeFavorites()
gone.copies_pending = True
page_gone = old_page(gone, "reserve", "unplugged")
page_gone._start_library()
wait_for(lambda: imports(gone), 1000)
check("a set folder that is not there holds it back", imports(gone) == [])
page_gone._stop_library(wait=True)

class Walk(page_module.LibraryIndexWorker):
    """A walk that ends when the test says."""

    def start(self):
        pass

    def end(self, complete=True):
        self.walked.emit(SimpleNamespace(complete=complete, missing=[]))


real_walk, page_module.LibraryIndexWorker = page_module.LibraryIndexWorker, Walk
held = FakeFavorites()
page_held = old_page(held)
page_held._start_library()
page_held._library.end()
held.copies_pending = True
page_held._stop_library()                   # a rotation, and after it
page_held._start_library()
held.changed.emit()
check("an earlier walk counts for nothing once another has begun", imports(held) == [])
page_held._library.end()
check("which hands the folders over when it ends, once", len(imports(held)) == 1)

page_held._stop_library()
page_held._start_library()
replaced = page_held._library
told = threading.Thread(target=replaced.end)    # ends, and is replaced before the window hears
told.start()
told.join()
page_held._stop_library()
page_held._start_library()
app.processEvents()
check("nor does the end of a walk that was replaced, told late", len(imports(held)) == 1)
page_held._library.end(complete=False)
held.changed.emit()
check("a cancelled walk holds the import back", len(imports(held)) == 1)

for tool in ("cleaner", "reserve"):
    job = svc.jobs.start(tool, "Made-up work")
    before = len(imports(held))
    page_held._library.end()
    held.changed.emit()
    check(f"a running {tool} job holds it back", len(imports(held)) == before)
    job.finish("clean")
    check(f"until the {tool} job ends", len(imports(held)) > before)
page_held._stop_library()
page_module.LibraryIndexWorker = real_walk

# ==== the shares of a batch ====================================================================

print("-- the shares --")
share_config = Config(source=str(RESERVE), destination=str(MYPROJECTS), duplicates=str(DUPES),
                      count=200)
share_page = RotatorPage(share_config, svc, favorites=FakeFavorites())
share_host = Host()
share_host.column.setContentsMargins(0, 0, 0, 0)
share_host.column.addWidget(share_page)
share_host.move(400, 400)
share_host.resize(984, 600)             # what the window of 1040 × 720 leaves a page
share_host.show()
looked: list = []
share_page._read_facts = lambda: looked.append(1)
share_page._facts_timer.timeout.disconnect()
share_page._facts_timer.timeout.connect(share_page._read_facts)
share_page.history = History([])
share_page._render()
split = share_page.next_run.split
check("before the folders are counted, the shares are shown as asked, without counts",
      split.outcome("favorite") == "= 20" and split.caption("favorite") == ""
      and split.caption("multiplier") == "" and share_page.plan.start.isEnabled())


def counted_as(problem: str = "", **changes) -> None:
    share_page._take_facts(NextRunFacts(None, preview(
        count=share_config.count, available_unique=38012, pools={"favorites": 4765, **changes},
        favorites_problem=problem), ("custom",), 900, 3))


def saved_shares() -> tuple:
    c = Config.load()
    return c.favorite_share, c.favorite_unit, c.multiplier_share, c.multiplier_unit


def move_words(of=share_page) -> str:
    return of.texts()["plan"][2][1]


def start_in_view() -> bool:
    start = share_page.plan.start
    app.processEvents()
    top = start.mapTo(share_host, start.rect().topLeft()).y()
    steps = share_page.plan.steps.parentWidget().parentWidget()      # what they scroll in
    return (start.isVisible() and top + start.height() <= share_host.height()
            and top >= steps.mapTo(share_host, steps.rect().bottomLeft()).y())


wait_for(lambda: False, 50)
counted_as()
check("counted, they have their counts", split.caption("favorite") == f"4{NB}765 with quota"
      and move_words() == "20 favorites · 20 with a Multiplier · 160 drawn from the rest"
      and share_page.texts()["next"]["selection"].startswith("The rest: "))
check("Start rotation is in view at 1040 × 720, under the whole of Next run", start_in_view()
      and not share_page.side_scroll.scrolls())
looked.clear()
rows_before = [row for row, *_ in share_page.plan.steps._rows]
share_page._set_share("favorite", 70, "percent")
share_page._set_share("multiplier", 50, "percent")
check("a share is shown at once",
      move_words() == "140 favorites · 60 with a Multiplier · 0 drawn from the rest"
      and share_page.texts()["next"]["selection"]
      == "The shares ask for 240 of 200. Favorites go first.")
check("and saved in a moment, with no folder listed again",
      wait_for(lambda: saved_shares() == (70, "percent", 50, "percent"), 5000) and looked == [])
check("without building the steps again", rows_before == [r for r, *_ in share_page.plan.steps._rows])
check("Start is in view with that warning", start_in_view())
saves: list = []
real_save = Config.save
Config.save = lambda self: saves.append(1) or real_save(self)
split_bar = split.bar
QTest.mousePress(split_bar, Qt.LeftButton, pos=split_bar.rect().center())
for x in range(150, 60, -10):
    QTest.mouseMove(split_bar, split_bar.rect().topLeft() + QPoint(x, 5))
dragged = move_words()
wait_for(lambda: False, page_module.SHARE_SAVE_MS + 150)
held_still = list(saves)
QTest.mouseRelease(split_bar, Qt.LeftButton, pos=QPoint(60, 5))
check("a drag is followed by the words, and saved once it is let go, not while it is held",
      dragged.split()[0] != "140" and held_still == [] and wait_for(lambda: saves == [1], 5000)
      and saved_shares()[0] == share_config.favorite_share < 25)
saves.clear()
split.field("favorite").setFocus()
split.field("favorite").selectAll()
QTest.keyClicks(split.field("favorite"), "33")
QTest.keyClick(split.field("favorite"), Qt.Key_Up)
check("typing and keys are saved once, when they stop", saves == []
      and wait_for(lambda: saves == [1], 5000) and saved_shares()[0] == 34)
share_page._set_share("favorite", 35, "percent")
share_page.hide()
check("leaving the page saves at once", saved_shares()[0] == 35)
share_page.show()
share_page._set_share("favorite", 36, "percent")
share_page._shutdown()
check("and so does the end of the app", saved_shares()[0] == 36)
split.field("favorite").selectAll()
QTest.keyClick(split.field("favorite"), Qt.Key_Backspace)
edge_x = QPoint(round(split_bar.x_of(split_bar.drawn()[1])), 5)
QTest.mousePress(split_bar, Qt.LeftButton, pos=edge_x)
QTest.mouseRelease(split_bar, Qt.LeftButton, pos=edge_x)
share_page._save_shares()
check("a field left empty for the other edge is 0 in memory and on disk",
      share_config.favorite_share == 0 and saved_shares()[0] == 0)
share_page._set_share("favorite", 0, "percent")
share_page._set_share("multiplier", 0, "percent")
check("0 and 0: the ordinary draw, Start in view", start_in_view()
      and move_words() == "0 favorites · 0 with a Multiplier · 200 drawn from the rest")
share_page._save_shares()
again = RotatorPage(Config.load(), svc, favorites=FakeFavorites())
check("a new page reads the saved shares, a 0 too",
      again.next_run.split.field("favorite").text() == "0"
      and again.next_run.split.field("multiplier").text() == "0")
again.deleteLater()
share_page._set_share("favorite", 10, "percent")
share_page._set_share("multiplier", 10, "percent")
share_page.next_run.batch.setValue(50)
check("the batch from 200 to 50 gives 5, 5 and 40 at once, and the folders are counted again",
      move_words() == "5 favorites · 5 with a Multiplier · 40 drawn from the rest"
      and wait_for(lambda: looked == [1], 2000))
share_page.next_run.batch.setValue(1)
check("a batch of 1", move_words() == "1 favorite · 0 with a Multiplier · 0 drawn from the rest"
      and start_in_view())
share_page.next_run.batch.setValue(200)


def refuse_to_save(self):
    raise OSError("the disk is full")


Config.save = refuse_to_save
share_page.messages.clear()
for value in (11, 12, 13):
    share_page._set_share("favorite", value, "percent")
wait_for(lambda: share_page.messages, 5000)
check("shares that cannot be saved say so once", len(share_page.messages) == 1
      and share_page.messages[0][0] == "danger" and "could not be saved" in share_page.messages[0][1])
Config.save = real_save
share_page._set_share("favorite", 10, "percent")
share_page._save_shares()

share_page._take_facts(NextRunFacts(None, preview(count=1000, available_unique=640), None, None, None))
check("the quota warning is about the batch as it is now, not as it was counted",
      share_page.texts()["next"]["reset"] == "" and "200 drawn" not in move_words())
share_page.next_run.batch.setValue(1000)
check("and comes at once with a larger one", share_page.texts()["next"]["reset"]
      == "Only 640 wallpapers with quota — this batch contains 640")
share_page.next_run.batch.setValue(200)
share_page._facts_timer.stop()

counted_as(problem="favorites.sqlite: file is not a database", favorites=0)
check("favorites that cannot be read are a warning, and Start stays on",
      split.caption("favorite") == "cannot be read"
      and share_page.texts()["next"]["selection"].startswith("Favorites cannot be read")
      and share_page.next_run.selection.property("tone") == "warn"
      and share_page.plan.start.isEnabled() and start_in_view())
share_page.history.notice = "history.json was missing: 38 runs put back from the newest snapshot."
share_page._take_facts(NextRunFacts(None, preview(
    count=200, available_unique=0, will_reset=True, protected=2, favorites_problem="x"),
    ("custom",), 900, 3))
check("with everything there is to say, Start is still in view", start_in_view()
      and share_page.next_run.reset.isVisible() and share_page.next_run.notice.isVisible())
wait_for(lambda: False, 50)         # the scroll bar has made its room
check("Next run scrolls then, and the two panels keep one width",
      share_page.side_scroll.scrolls() and share_page.next_run.width() == share_page.plan.width()
      == theme.ROTATOR_SIDE)
steps_scroll = share_page.plan.steps.parentWidget().parentWidget()
steps_scroll.setFocus(Qt.TabFocusReason)
QTest.keyClick(steps_scroll, Qt.Key_Down)
check("the steps can be reached with Tab and scrolled by key where they scroll",
      bool(steps_scroll.focusPolicy() & Qt.TabFocus) and steps_scroll.focus_visible()
      and steps_scroll.verticalScrollBar().value() > 0
      and steps_scroll.accessibleName() == "What a run does")
share_host.resize(984, 1000)
app.processEvents()
check("and are no stop for Tab where they do not", steps_scroll.focusPolicy() == Qt.NoFocus)
share_host.resize(984, 600)
share_page.history.notice = ""
counted_as()

seen_in_question: dict = {}


def change_there(dialog) -> bool:
    """Someone changes the shares in the question, and starts."""
    seen_in_question["before"] = (dialog.split.outcome("favorite"), dialog.share_note.text())
    dialog.split.field("favorite").setValue(70)
    dialog.split.unit("multiplier").set_current_index(1)
    dialog.split.field("multiplier").setValue(100)
    seen_in_question.update(
        after=(dialog.split.outcome("favorite"), dialog.split.outcome("multiplier")),
        step=dialog.step_caption(1).text(), note=dialog.share_note.text(),
        panel=split.outcome("favorite"))
    return True


started_with: list = []
share_page._answer = change_there
share_page._rotate = lambda p, number: started_with.append(
    (share_page.config.favorite_share, share_page.config.multiplier_share, saved_shares()))
share_page._set_state("running")
share_page._confirm_with(share_page.facts)
check("the question shows the shares", seen_in_question["before"]
      == ("= 20", "A change here is kept for the runs that follow."))
check("changed there, its step and note follow at once, and the panel too",
      seen_in_question["after"] == ("= 140", "= 60")
      and seen_in_question["step"] == "140 favorites · 60 with a Multiplier · 0 drawn from the rest"
      and seen_in_question["note"] == "The shares ask for 240 of 200. Favorites go first."
      and seen_in_question["panel"] == "= 140")
check("and the run starts with them, saved by then",
      started_with == [(70, 100, (70, "percent", 100, "number"))])
del share_page._answer


def in_the_question(act) -> None:
    """The real question, open and waiting, and someone at the keyboard."""
    def now() -> None:
        dialog = share_page.last_dialog
        try:
            act(dialog)
        finally:
            if dialog.isVisible():
                dialog.reject()
    share_page._set_state("running")
    started_with.clear()
    QTimer.singleShot(100, now)
    share_page._confirm_with(share_page.facts)


still_open: list = []


def type_and_leave(dialog) -> None:
    field = dialog.split.field("favorite")
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, "25")
    QTest.keyClick(field, Qt.Key_Return)
    still_open.append(dialog.isVisible())
    QTest.keyClick(field, Qt.Key_Escape)
    still_open.append(dialog.isVisible())


def type_and_start(dialog) -> None:
    field = dialog.split.field("favorite")
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, "35")
    QTest.mouseClick(dialog.confirm_button(), Qt.LeftButton)


in_the_question(type_and_leave)
check("in the real question: Enter in a field does not start, Esc closes it and starts nothing",
      still_open == [True, False] and started_with == [])
check("and what was typed is kept", share_config.favorite_share == 25 and saved_shares()[0] == 25
      and split.field("favorite").text() == "25")
in_the_question(type_and_start)
check("Start uses what was typed", [s[0] for s in started_with] == [35] and saved_shares()[0] == 35)
del share_page._rotate
share_page._set_state("idle")
check("back in the panel they are what they were made there", split.field("favorite").text() == "35"
      and split.unit("multiplier").current_index() == 1)
question = start_dialog(confirmation(preview(protected=2, duplicates_expected=2), 39, refresh=True),
                        None)
page_module.show_shares(question, preview(protected=2, duplicates_expected=2), Config())
question.show()
height = question.panel.height()
page_module.show_shares(question, preview(shares={"favorite_share": 70, "multiplier_share": 50}),
                        Config(favorite_share=70, multiplier_share=50))
app.processEvents()
check("a warning in the question moves nothing in it", question.panel.height() == height)
page_module.show_shares(question, None, Config())
check("with nothing counted, the question stays as it is", question.split.outcome("favorite") == "= 700")
question.close()

go_on = threading.Event()
newer = share_page.facts


def older_look() -> NextRunFacts:
    go_on.wait(20)
    return NextRunFacts(error="an older look at the folders")


share_page._facts_token = share_page._offload.run(older_look, share_page._take_facts)
share_page._answer = lambda dialog: False
share_page._begin_check(then_rotate=False)
wait_for(lambda: share_page.state == "running")
go_on.set()
wait_for(lambda: share_page.state == "idle")
wait_for(lambda: False, 200)
check("a look at the folders from before the check does not come in over it",
      share_page.facts is newer)
del share_page._answer
share_host.close()

# ==== the fixtures =============================================================================

print("-- every fixture loads --")
fixture_page = RotatorPage(Config(source="", destination="", duplicates=""), svc)
holder = Host()
holder.column.addWidget(fixture_page)
holder.show()
fixture_page.make_header_actions()
said = {}
for state in RotatorPage.FIXTURES:
    fixture_page.load_fixture(state)
    said[state] = fixture_page.texts()
    if state == "idle":
        shown_model = fixture_page.models["reserve"]
        idle_marks = {shown_model.cell(shown_model.item_at(r), 0).mark for r in range(5)}
    dialog = getattr(fixture_page, "fixture_dialog", None)
    if dialog is not None:
        dialog.close()
        fixture_page.fixture_dialog = None
check("idle: the next run, its steps and the reserve",
      said["idle"]["state"] == "idle" and said["idle"]["next"]["run"] == "run 39"
      and said["idle"]["summary"][:2] == [f"33{NB}421 folders", f"8{NB}204 with quota"])
check("the made-up reserve has favorites, some of them on the first screen, and says how many",
      any(item.endswith("favorites") for item in said["idle"]["summary"]) and idle_marks == {"on", "off"})
check("running: the run, its count and its time left",
      said["running"]["run"]["count"] == f"412 / 1{NB}000"
      and said["running"]["run"]["left"] == "≈6 min left"
      and said["running"]["subtitle"] == "Run 39 · started 13:41 · step 3 of 4")
check("done-clean: finished cleanly, the Tracker counting again",
      said["done-clean"]["result"]["title"] == "Run 39 finished cleanly"
      and said["done-clean"]["result"]["tone"] == "ok")
check("done-problems: two problems, a retry, the playlist to rebuild",
      said["done-problems"]["result"]["title"] == "Run 38 finished with 2 problems"
      and said["done-problems"]["result"]["retry"] == "Retry the 2 failures")
check("current: what is in rotation", said["current"]["subtitle"] == f"1{NB}000 folders in rotation")
check("history: the runs", said["history"]["summary"][0] == "38 runs")
check("will-reset: the warning", said["will-reset"]["next"]["reset"].startswith("All quotas exhausted"))
check("each names the frame's state it goes with",
      [fixture_page.frame_fixture(s)["frame"] for s in ("idle", "running", "done-clean",
                                                        "done-problems")]
      == ["idle", "running", "clean", "problems"] and fixture_page.frame_fixture("nope") is None)
try:
    fixture_page.load_fixture("nonsense")
    check("a state it does not have is refused", False)
except KeyError:
    check("a state it does not have is refused", True)
holder.close()

library_worker = page._library
# on_hidden clears the worker reference, so join it before hiding the page.
page._stop_library(wait=True)
page.on_hidden()
check("the library worker has stopped before Qt teardown",
      library_worker is None or not library_worker.isRunning())
host.close()
app.processEvents()
print()
print("PASSED %d/%d" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
