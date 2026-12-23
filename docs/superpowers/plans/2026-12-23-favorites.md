# Favorites and batch shares — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every wallpaper in the library has a favorite mark, shown and changed in the tables and the desktop widgets, and a rotation brings a chosen share of favorites and of wallpapers with a Multiplier above 1.

**Architecture:** `app/engines/favorites.py` answers "is this folder a favorite" from one SQLite file that the window and the tray share: Steam's list for folders in the Workshop folder, a local value for every other folder. `app/favorites_service.py` is the one Qt object per process that changes marks (at once on screen, then in Steam or locally) and reads Steam's list in the background. The Rotator's engine reads local values only and never talks to Steam.

**Tech Stack:** Python 3, PySide6, `sqlite3`, `ctypes` over Wallpaper Engine's `steam_api64.dll`; tests are plain scripts.

**Spec:** [2026-12-23-favorites-design.md](../specs/2026-12-23-favorites-design.md)

**Approved look:** `build/favorites-design/rotator.html` and `build/favorites-design/widget-live.html` (movement Tide, strength Clear), in the worktree and outside git. Take colours, sizes, words and timings from these files.

## Global Constraints

- Python is the project's `.venv\Scripts\python.exe`; tests run as `<python> tests/test_x.py` from the worktree and print no failure. `run_app.py --selfcheck` checks the imports.
- Never build: `build.cmd` is not part of this work.
- No Steam, SQLite or disk work on the GUI thread; no parentless kit widget; colours, sizes and durations are tokens in `app/theme.py` / `app/animations.py`.
- Tests and fixtures: `WALLPAPER_TOOLKIT_DATA` set to a temporary folder, fake Steam, made-up names. No test contacts Steam.
- `RunRecord` / `history.json` keep their shape. Unknown keys in `config.json` and `run_meta.json` survive a save.
- Defaults, exact: favorites 10 %, Multiplier above 1 10 %. A percentage is of the batch, rounded up. 0 is a valid share.
- UI words: "Favorites", "With a Multiplier", "Add to favorites", "Remove from favorites".
- Colour is never the only sign. With `animations.ENABLED` False every change is instant and the gradient stands still.
- Each task adds its lines under `## [Unreleased]` in `CHANGELOG.md` and updates the docs page of what it changes, in the same commit. No version bump.

## Review Focus

- The same number is a subscribed Workshop folder and its copy in the reserve → changing one leaves the other alone. (Task 2, `test_copy_and_workshop_are_separate`)
- The heart is clicked quickly several times while Steam answers slowly → the last click wins, on screen and in Steam. (Task 3, `test_fast_clicks_last_wins`)
- The window and the tray change different hearts at the same moment → both survive. (Task 2, `test_two_processes_keep_both`)
- Steam's list changes while its pages are being read, or the read stops half-way → the old list stays. (Task 1, `test_short_read_is_an_error`; Task 2, `test_click_during_read_wins`)
- A saved share of 0 after a restart → still 0. (Task 4, `test_zero_share_survives`)

---

### Task 1: Read and write favorites in Steam

**Files:**
- Modify: `app/engines/steam_ugc.py`
- Create: `tools/favorite_check.py` (developer tool, not bundled)
- Test: `tests/test_steam_favorites.py`

**Interfaces:**
- Produces, in `steam_ugc.py`:
  - `class FavoriteRefused(UgcError)` with `result: int` (Steam's EResult) and `gone: bool` (`result in (9, 15, 86)`, imported by `unavailable.UNAVAILABLE` from here so the numbers exist once).
  - `SteamUgc.set_favorite(item_id, on: bool, wait: float = 10.0) -> None` — raises `FavoriteRefused`, or `UgcError` when no answer comes in `wait`.
  - `SteamUgc.favorites_page(page: int) -> tuple[list[str], int]` — ids of one page (50) and the total.
  - `read_favorites(*, connect=lambda: SteamUgc(), group: int = 10, between: Callable[[], None] = lambda: None, cancelled=lambda: False) -> set[str]` — opens Steam per group of pages, calls `between()` with the connection closed.

Facts, checked read-only against the live DLL on 2026-12-23: accessors `SteamAPI_SteamUtils_v010`, `SteamAPI_SteamUser_v023` (try neighbours when missing, else `UgcError`); `CreateQueryUserUGCRequest(ugc, account_id, 5, 0, 0, 431960, 431960, page)` with `account_id = steamid & 0xFFFFFFFF`; `SetReturnOnlyIDs(ugc, handle, True)`; `SendQueryUGCRequest`; poll `IsAPICallCompleted` with `RunCallbacks`; `GetAPICallResult` with callback 3401 and struct `{u64 handle, i32 result, u32 returned, u32 total, bool cached, char cursor[256]}`; `GetQueryUGCResult` into a 16 KB buffer whose first 8 bytes are the id; `ReleaseQueryUGCRequest`. 115 pages took 27 s. The write is **not** checked yet: `AddItemToFavorites` / `RemoveItemFromFavorites(ugc, u32 app, u64 id) -> u64 call`, callback 3407, struct `{u64 id, i32 result, bool was_add}`.

- [ ] **Step 1: Write failing tests** with a fake `_lib` (a class with the used exports as Python callables, installed by overriding `SteamUgc._connect`):
  - `test_pages_until_total`: 120 ids over 3 pages → the same set; handles released 3 times.
  - `test_groups_let_go`: `group=1` → `between` called twice, connection closed each time.
  - `test_short_read_is_an_error`: the total says 120, 119 distinct ids arrive, twice → `UgcError` (one retry of the whole read).
  - `test_set_favorite_ok`, `test_set_favorite_refused` (result 10 → `gone is False`), `test_set_favorite_gone` (result 9 → `gone is True`), `test_set_favorite_no_answer` (`wait=0.2` → `UgcError`).
- [ ] **Step 2:** Run `<python> tests/test_steam_favorites.py` → fails on the missing names.
- [ ] **Step 3:** Implement. Share one private `_call_result(call, struct, callback, wait)` between both.
- [ ] **Step 4:** The new test, `tests/test_cleaner.py`, `tests/test_reserve.py` and `tests/test_gallery.py` pass.
- [ ] **Step 5: Live check — only with the owner's yes in chat.** `tools/favorite_check.py <id>` prints whether the id is a favorite, changes it, reads it back, puts it back, reads it again. If Steam's answer differs from the facts above, correct them here before going on. Without the yes, stop and report: later tasks can go on, but the pull request says that writing is untested.
- [ ] **Step 6:** Commit `Read and write Workshop favorites through Steam`.

### Task 2: The favorites store

**Files:**
- Create: `app/engines/favorites.py`
- Modify: `app/selfcheck.py` (add the module to its list)
- Test: `tests/test_favorites.py`

**Interfaces:**
- Consumes: `wallpaper_delete.workshop_id(folder) -> str`, `multipliers.identity(name) -> str`.
- Produces:
  - `@dataclass(frozen=True) Favorites: local: frozenset[str]; steam: frozenset[str] | None; gone: dict[str, bool]; read_at: float | None; problem: str = ""` with `value(folder) -> bool | None` (Workshop folder: `gone` first, then `steam`, None when never read; others: `identity(basename) in local`) and `is_local(name: str) -> bool`.
  - `class FavoritesStore(path: Path | None = None)` (default `app_data_dir() / "favorites.sqlite"`): `snapshot() -> Favorites` (never raises; an unreadable file gives `problem` and is left as it is), `stamp()` (mtime_ns and size), `set_local(name, on)`, `set_steam(item_id, on)`, `set_gone(item_id, on)`, `replace_steam(ids, started: float)`, `carry(on: bool, target_folder)`, `imported() -> bool`, `import_copies(names: Iterable[str])`.
- Schema, `PRAGMA user_version = 1`: `local(name TEXT PRIMARY KEY)`, `steam(id TEXT PRIMARY KEY)`, `gone(id TEXT PRIMARY KEY, favorite INTEGER NOT NULL)`, `clicks(id TEXT PRIMARY KEY, favorite INTEGER NOT NULL, at REAL NOT NULL)`, `meta(key TEXT PRIMARY KEY, value TEXT)`. A connection per call, `timeout=10`, writes in `BEGIN IMMEDIATE`. `set_steam` also writes `clicks`; `replace_steam` applies the clicks made since `started` over the new list and drops the older ones, in one transaction.

- [ ] **Step 1: Write failing tests:** `test_missing_file_is_empty` (`steam is None`, a Workshop folder → None, a local one → False); `test_local_follows_moves_and_protected` (`"[protected] A"` and `"a"` share the value); `test_copy_and_workshop_are_separate` (`…/431960/123` and `X:/reserve/123`); `test_click_during_read_wins` (both directions); `test_gone_wins_over_list`; `test_unreadable_file_is_kept` (bytes unchanged, `problem` set, `set_local` raises); `test_two_processes_keep_both` (two `subprocess` runs writing 50 names each → 100); `test_import_once` (a second import, and a heart removed after the first, change nothing).
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Run it, `tests/test_multipliers.py` and `run_app.py --selfcheck` → pass.
- [ ] **Step 5:** Commit `Keep favorites of local and Workshop wallpapers`.

### Task 3: The favorites service

**Files:**
- Create: `app/favorites_service.py`
- Modify: `app/pages/__init__.py` (one instance, given to the pages), `app/tracker_tray.py` (one instance)
- Test: `tests/test_favorites_service.py`

**Interfaces:**
- Consumes: Tasks 1 and 2.
- Produces `class FavoritesService(QObject)`:
  - signals `changed()`, `mark_changed(str folder, str how)` with `how` in `add | remove | refused`, `refused(str folder, str reason)`, `read_failed(str reason)`;
  - `value(folder) -> bool | None` (the clicked value while saving), `state(folder) -> str` in `on | off | unknown | saving-on | saving-off | refused-on | refused-off` (refused for 5 s), `count(folders) -> int`;
  - `toggle(folder) -> None`, `refresh(force: bool = False)` (reads Steam's list when older than 24 h or forced), `poll()` (takes over another process's change when `stamp()` differs), `stop()`.
- One worker thread. Clicks go before pages: `read_favorites(between=…)` drains them. A newer click on the same folder replaces a waiting one. `gone` answers go to `set_gone` and count as saved. The Steam connection stays open for 1.5 s after a click, as `SubscribeQueue` does. A Workshop click while `steam is None` is ignored.
- `poll()` is called by the pages when shown and every 2 s while the window is visible, and by the tray on its own tick.

- [ ] **Step 1: Write failing tests** (fake `connect`, real store): `test_value_changes_at_once`; `test_refusal_goes_back_and_says_why`; `test_fast_clicks_last_wins` (5 clicks, slow fake → final value on screen, in the store and in the fake agree); `test_click_during_a_read`; `test_local_click_never_connects`; `test_gone_is_kept_locally`; `test_other_process_change_is_seen`; `test_failed_read_keeps_the_list`; `test_stop_leaves_no_thread`.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Run it, `tests/test_shell.py`, `tests/test_startup.py` → pass.
- [ ] **Step 5:** Commit `Change favorites from the window and the tray`.

### Task 4: Shares in the Rotator's engine

**Files:**
- Modify: `app/engines/rotator/config.py`, `core.py`, `runner.py`, `meta.py`
- Test: `tests/test_batch_shares.py`

**Interfaces:**
- Consumes: `FavoritesStore().snapshot()`.
- Produces:
  - `Config` fields `favorite_share: int = 10`, `favorite_unit: str = "percent"`, `multiplier_share: int = 10`, `multiplier_unit: str = "percent"`; units `percent | number`; shares accept 0, a percentage above 100 or a wrong type falls back to the default; `count` still needs 1 or more.
  - `core.share_size(value: int, unit: str, batch: int) -> int` — `ceil(batch * value / 100)` in integers, or `min(value, batch)`.
  - `@dataclass(frozen=True) core.Split: batch, favorites, multiplied, rest, favorites_asked, multiplied_asked, favorites_ready, multiplied_ready: int`.
  - `core.split_batch(config, *, available: int, favorites: int, multiplied: int, both: int) -> Split`; the counts are wallpapers with quota. Favorites first; `multiplied` gets at most what is left of the batch and at most `multiplied - min(favorites taken, both)`, the number that is certain before the draw. The run sizes its second race from what is really left after the favorites are picked, so it brings at least this many.
  - `Rotator.preview()` gains `split: Split` and `favorites_problem: str`; `Rotator.drawn_favorites`, `Rotator.drawn_multiplied`: int, of the folders moved in.
  - `RunMeta.favorites: int = 0`, `RunMeta.multiplied: int = 0`.

The draw in `_move_phase`: the existing exponential race runs three times — over favorites with quota, over Multiplier above 1 not yet picked, over everything not yet picked — and the picks are shuffled together, so a run stopped part-way is not all favorites. On a cycle reset "with quota" is everyone, weighted by Multiplier as now. The log's `select` lines say what was asked, what was found, and any shortage.

- [ ] **Step 1: Write failing tests:** `share_size(10, "percent", 200) == 20`, `(10, "percent", 5) == 1`, `(0, "percent", 200) == 0`, `(300, "number", 200) == 200`; `test_zero_share_survives` (save, load → 0); `test_old_config_gets_defaults`; `test_bad_values_fall_back`; `split_batch` for 70 % + 50 % of 200 → 140 / 60 / 0; `test_run_takes_at_least_the_shares` (100 folders, 10 favorites, 10 with Multiplier 3, batch 20, 50 % + 50 %, ten seeds → 10 favorites and 10 multiplied each time); `test_shortage_is_filled_by_the_rest`; `test_exhausted_favorite_is_not_drawn`; `test_both_counts_once`; `test_protected_favorite_stays_and_is_not_counted`; `test_shares_after_a_reset`; `test_unreadable_favorites_still_runs` (warning in the log); `test_meta_keeps_counts`; `test_no_wallpaper_twice`.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Run it, `tests/test_multipliers.py`, `test_rotator_engine.py`, `test_rotator_history.py`, `test_rotator_cleanup.py` → pass.
- [ ] **Step 5:** Commit `Reserve shares of a batch for favorites and multipliers`.

### Task 5: The mark in the table kit

**Files:**
- Modify: `app/ui/kit/tables.py`, `app/ui/kit/thumbgrid.py`, `app/ui/kit/icons.py` (`heart`, `heartFull`), `app/theme.py`, `tools/kit_preview.py`
- Create: `app/ui/kit/marks.py` (the prepared frames)
- Test: `tests/test_kit_marks.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) tables.MarkCell(Cell)` with `mark: str = "off"` (the service's states) and `mark_tip: str = ""`; a frozen value, so row tiles stay right.
  - Clicks: `Table.action_clicked(row, column, "favorite")`, never a row click; 28 × 28 px. **Ctrl+D** does the same for the current row. `ThumbGrid.mark_clicked(int row)`.
  - `Table.play_mark(row: int, how: str)` and `ThumbGrid.play_mark(row, how)` with `how` in `add | remove | refused`.
  - `TableModel.mark_key(item) -> bool | None` (override), `TableModel.sort_by_mark(order)`, `mark_order() -> Qt.SortOrder | None`; `Column.mark: bool = False` puts the small sorting heart in the header above the marks.
  - `marks.frames(how: str, size: int, dpr: float) -> list[QPixmap]`.
- Look and motion from `rotator.html`: heart between preview and name; favorite = full heart, rose name, framed preview, rose wash fading out before the next column; off = hollow heart; unknown = dotted; saving = arc; refused = amber "!". Add 340 ms, remove 160 ms. The wash lies under the text and inside the cell, over zebra, hover, selection and the Tracker's on-screen row; a dimmed row dims it too.
- The animation draws over the row's tile, as `_paint_frames` does, on one timer that runs only while a mark plays and repaints that cell only. Rows do not re-sort at a click.

- [ ] **Step 1: Write failing tests** (offscreen, `QT_QPA_FONTDIR` set, widget moved off 0,0): on and off differ in shape with colour removed; click → `action_clicked` and no row signal; click beside the mark → the row; `unknown` takes no click; Ctrl+D; `play_mark` repaints only the cell's rectangle and stops its timer; with `ENABLED = False` no timer starts; `sort_by_mark` both ways and back to a column sort; a tile is drawn again when only `mark` changes; `ThumbGrid` click and paint.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Run it, `test_kit_data.py`, `test_row_tiles.py`, `test_keyboard.py`, `test_icons.py`, `test_theme.py` → pass. `tests/perf_pages.py` before and after: scrolling is not slower by more than 10 %; write both numbers in the commit message.
- [ ] **Step 5:** Commit `Add a favorite mark to tables and grids`.

### Task 6: Favorites in the Rotator's and the Tracker's tables

**Files:**
- Modify: `app/pages/rotator.py`, `app/pages/tracker.py`, `tests/fixtures/ui/rotator.json`, `tests/fixtures/ui/tracker.json`
- Test: `tests/test_rotator_page.py`, `tests/test_tracker_page.py`

**Interfaces:**
- Consumes: Tasks 3 and 5. Both pages take `favorites: FavoritesService | None = None`; with None the marks are `unknown`.
- Produces: `LibraryModel.favorites_only: bool`, `PlaylistModel.favorites_only: bool`.
- Rotator: Reserve and Current; summary gains `N favorites`; the **Favorites** filter button beside Filter. Tracker: table, grid and the same filter; a playlist row may be a Workshop folder or a local one, and the service decides by its path. A `refused` signal becomes a toast with the reason and **Try again**.
- Steam's list: `refresh()` when the window opens, `refresh(force=True)` with the Refresh button of the Tracker, Cleaner and To reserve (Task 8). `read_failed` is one quiet line in the status line, not a dialog.

- [ ] **Step 1: Write failing tests:** a click on the mark calls `toggle(folder)` and does not open the folder; the filter leaves favorites only and works together with the text; sort by mark; a refusal shows one toast and Try again calls `toggle` again; `mark_changed` plays on the visible row; a change in one page shows in the other; `unknown` is drawn as such; Refresh forces a read; the fixtures show favorites.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Both tests, `test_keyboard.py` → pass; `tools/ui_snapshot.py --page rotator --state idle` and `--page tracker --state tracking` match `rotator.html`; look at both, at 1280×860 and 1040×720.
- [ ] **Step 5:** Commit `Show and change favorites in Rotator and Tracker`.

### Task 7: The split of the batch

**Files:**
- Create: `app/ui/kit/split.py`
- Modify: `app/pages/rotator.py`, `app/ui/kit/__init__.py`, `tools/kit_preview.py`
- Test: `tests/test_batch_split.py`, `tests/test_rotator_page.py`

**Interfaces:**
- Consumes: `core.Split`, `core.share_size`, `Rotator.preview()["split"]`.
- Produces: `class BatchSplit(QWidget)`: `set_split(split: Split, config: Config)`, signal `share_changed(str which, int value, str unit)` with `which` in `favorite | multiplier`; bar with two edges to drag or move by arrow keys, two fields with a `% | number` switch, the outcome (`= 20`) and the shortage words of `rotator.html`.
- One is in Next run under Batch, one in the **Start run N?** dialog. Both write through `RotatorPage._set_share(which, value, unit)`, which saves `config.json` as `_set_batch` does and updates the other, the plan and the dialog's body. Switching the unit keeps the outcome (20 of 200 ↔ 10 %). Dragging in percent moves by whole percents.
- The bar glides: a change from typing, arrow keys, the unit, the batch or the other panel eases both edges to their place over `animations.SLOW` with `animations.ease()`, from where they are now, so quick changes do not jump back. While an edge is dragged it follows the pointer with no delay. With `animations.ENABLED` False, hidden, or on the first `set_split`: at once. The numbers and words change at once. One `QVariantAnimation` repaints the bar only.
- Words: `20 favorites · 20 with a Multiplier · 160 drawn from the rest`, in "What a run does", the dialog and the log.

- [ ] **Step 1: Write failing tests:** typing, dragging, arrow keys and the unit switch emit the right share; 70 % + 50 % shows 60 and the warning; 0 and 0; the batch from 200 to 50 gives 5 / 5 / 40; 10 → 50 is part-way after 60 ms and there after 300 ms, a second change on the way starts from the drawn place, a dragged edge is under the pointer at once, and with motion off nothing glides; panel and dialog stay in step and both save; a new page reads the saved shares; a damaged favorites file shows the warning and Start stays on; at 1040×720 Start rotation is inside the window in every one of these states.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Both tests, `test_kit_controls.py`, `test_keyboard.py` → pass; snapshots `--state idle` and `--state confirm` compared with `rotator.html`.
- [ ] **Step 5:** Commit `Choose the batch's favorites and multiplier shares`.

### Task 8: To reserve and Cleaner, and carrying the mark over

**Files:**
- Modify: `app/engines/reserve.py`, `app/engines/unavailable.py`, `app/pages/reserve.py`, `app/pages/cleaner.py`
- Test: `tests/test_reserve.py`, `tests/test_cleaner.py`

**Interfaces:**
- Consumes: `FavoritesStore`, `FavoritesService`, `MarkCell`.
- Produces: `reserve.copy_to_reserve(..., favorite: bool | None = None, store: FavoritesStore | None = None)`; `unavailable.move_many(..., favorites: dict[str, bool | None] | None = None, store=None)`. After the copy is published and before the Workshop folder goes, a known value is written with `store.carry(value, target)`. A failed write does not undo the copy; the result says `its favorite was not carried over`.
- The page reads the values before the job starts. If Steam's list was never read, the job reads it first; if that fails, copying goes on and every affected result says so.
- Both tables show the mark in their Wallpaper / Folder column and sort by it; Cleaner in both its tabs.

- [ ] **Step 1: Write failing tests:** a favorite's copy is a favorite, a non-favorite's is not, even when an old local mark of that name existed; the target's own name is used when the reserve renames it; a failed or cancelled copy writes nothing; an unknown value copies and says so; a store that cannot be written copies and says so; `move_many` with one success and one failure carries only the success; Steam's own favorite is not changed by either; marks and clicks in both pages.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Both tests, `test_outside_playlists.py`, `test_folder_actions.py` → pass.
- [ ] **Step 5:** Commit `Carry favorites over when wallpapers move to the reserve`.

### Task 9: Hearts for the copies that are already there

**Only if the owner said yes to it. Otherwise skip, and take the paragraph "Copies made before this feature" out of the spec.**

**Files:**
- Modify: `app/engines/favorites.py`, `app/pages/rotator.py`
- Test: `tests/test_favorites.py`

**Interfaces:**
- Produces: `copies_of_favorites(steam: frozenset[str], folders: dict[str, FolderInfo]) -> list[str]` — names that are in `steam`, or whose `FolderInfo.workshop_id` is.
- Runs once, on the worker, when Steam's list is whole and `LibraryIndex.complete(root)` is true for the reserve and `myprojects`; then `import_copies` and a toast `4 997 copies of your Steam favorites are marked`.

- [ ] **Step 1: Write failing tests:** by name; by `project.json`; neither; not before the index is complete; not twice; not when the read failed.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Run it and `test_rotator_page.py` → pass.
- [ ] **Step 5:** Commit `Mark existing copies of Steam favorites once`.

### Task 10: The widget's lit, living glass

**Files:**
- Create: `app/widget_glass.py`
- Modify: `app/desktop_widget.py` (its glass painting moves out; what is replaced goes), `app/theme.py`
- Test: `tests/test_widget_living.py`, `tests/test_widget_glass.py`, `tests/test_widget_material.py`, `tests/test_widget_rectangles.py`

**Interfaces:**
- Produces:
  - `widget_glass.tide(family: str, shape: str, size: int, dpr: float) -> QPixmap` — cached; `family` `favorite | plain`, `shape` `strip | cone`, seamless.
  - `class widget_glass.Living`: `phase: float`, `strength: float`, `advance(ms: int, moving: bool) -> bool` (False once at rest); eases to a stop and on again over 3 s and dims at rest; one loop is 14 000 ms.
  - `MonitorRow.render(..., favorite: str = "unknown")` with the service's states.
- One `QTimer` per widget at 83 ms, running only while the widget is visible, `animations.ENABLED`, and a row is moving. A tick draws prepared pictures — the glass below, the moving pixmap under the lens's clip, the text and rims above — and draws no text or path again. Two monitors start half a loop apart. The fill's edge stays visible at every phase.
- States, colours, the heart's place, the refusal words and the transitions (add 380 ms, remove 190 ms, wallpaper change 400 ms) are in `widget-live.html`. Paused, finished and unknown keep their own look.

- [ ] **Step 1: Write failing tests:** the seam (phase 0 equals phase 1); favorite and plain differ, on and off differ in shape without colour; `advance` stops within 3 s without a jump and starts again from the same phase; the timer runs for running + known only, and never when hidden or with animations off; at 24 phases, on white, black, `#ff2d55` and mid-grey: text at least 4.5:1, heart at least 3:1; a tick calls no `drawText`; painting outside the lenses stays fully transparent at 112, 144 and 176 px.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** All `tests/test_widget_*.py` and `test_desktop_widget.py` pass. Measure a tick as `build/favorites-design/measure_living.py` does: at most 1 ms offscreen at 150 %, else report before going on.
- [ ] **Step 5:** Commit `Light the desktop widget's glass and let it move`.

### Task 11: Favorites in the widgets

**Files:**
- Modify: `app/desktop_widget.py`, `app/tracker_tray.py`
- Test: `tests/test_widget_controls.py`, `tests/test_desktop_widget.py`

**Interfaces:**
- Consumes: Task 3's service in the tray, Task 10's states.
- Produces: `DesktopWidget.favorite_requested(str folder)`; the tray connects it to `FavoritesService.toggle` and renders `state(folder)` for each row, `folder` from `wallpaper_meta.folder_of(progress.current)`.
- The heart acts on release, at least 24 px in Compact and 26 px in Expanded. Moving further than `QApplication.startDragDistance()` drags the widget and changes nothing; a double-click on the heart counts once and does not switch the view. **Add to / Remove from favorites** is the third item of the right-click menu, off while the state is unknown. Space changes the focused monitor's favorite. The accessible description and the tool tip say it.
- The tray reads Steam's list only if nobody did for a day, 60 s after its start at the earliest.

- [ ] **Step 1: Write failing tests:** click, drag from the heart, double-click, Space, the menu's words in both states; unknown takes no click; a refusal shows its words for 5 s and the reason in the tool tip; a wallpaper change shows the new one's value; a change written by another process appears after `poll()`; no wallpaper on the monitor → unknown.
- [ ] **Step 2:** Run → fails. **Step 3:** Implement. **Step 4:** Both tests, `test_widget_lifecycle.py`, `test_tray_icon.py`, `test_tracker_feed.py` → pass.
- [ ] **Step 5: On the real desktop,** with a throwaway data folder and made-up readings, never the owner's tray: both designs, both sizes of view, over a bright and a dark wallpaper; CPU of the process over 60 s, written into the pull request. Close only what this step started.
- [ ] **Step 6:** Commit `Show and change favorites on the desktop widgets`.

### Task 12: Vault, whole check, pull request

**Files:**
- Create: `docs/decisions/2026-12-23-favorites-steam-and-local.md`, `docs/decisions/2026-12-23-batch-shares.md`, `docs/decisions/2026-12-23-living-widget-glass.md`
- Modify: `docs/decisions/README.md`, `docs/rotator.md`, `docs/tracker.md`, `docs/reserve.md`, `docs/cleaner.md`, `docs/widget.md`, `docs/configuration.md`, `docs/development.md`, `docs/troubleshooting.md`, `docs/images/rotator.png`, `docs/images/tracker.png`, `CHANGELOG.md`

- [ ] **Step 1:** Write the notes. The third is an exception to [Python off GUI paths](../../decisions/2026-09-18-python-off-gui-paths.md), which stays accepted and links to it; it carries the measured cost.
- [ ] **Step 2:** Read each page against the spec; the pages say what the app does now. Images come from `tools/ui_snapshot.py`.
- [ ] **Step 3:** Run every `tests/test_*.py`, eight at a time, and `run_app.py --selfcheck` with a temporary data folder. All pass; name any that already failed on `origin/main`.
- [ ] **Step 4:** Scan the diff for personal data (names, paths, ids) before anything is pushed.
- [ ] **Step 5:** Commit `Document favorites and batch shares`. Push and open the pull request only when the owner says so; merging is the owner's.
