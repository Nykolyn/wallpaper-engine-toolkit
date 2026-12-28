# Rotation cycle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Rotator draws what has not been shown first, shows how far the cycle is, and lets the owner reset one wallpaper, a group, or everything.

**Architecture:** Cycle use stays derived from `history.json`; a reset is kept in `multipliers.json` (a credit per wallpaper, or a new baseline for everything). One small table of counts, `Tally`, is taken off the window's thread and answers every question the page asks (split, last batch, runs left, "after the reset") without looking at a folder again. The page's new parts live in a file of their own.

**Tech Stack:** Python 3.14, PySide6 (6.11 in `.venv`, **6.12.0 in releases and CI**), plain test scripts in `tests/`.

**Spec:** `docs/superpowers/specs/2026-12-27-rotation-cycle-design.md`. The approved mock-ups are kept on the owner's machine, not here: `a.html` (the page) and `b.html` (the two resets); open with a `#hash`: midway, last, complete, fresh, running, counting, unreadable, lost (`#anchor` in b), reset, row, after.

## Global Constraints

- `history.json` keeps its shape; an older version must still read `multipliers.json` (`version` stays 1, only a new optional key).
- Unreadable quotas are never taken as defaults: no numbers, no reset, no run.
- Nothing on the window's thread reads a disk or loops over all folders per frame; no Qt call per row outside painting. 38 000 rows.
- Colours, sizes and type come from `app/theme.py` tokens; controls from `app/ui/kit`. Colour is never the only difference. Text 4.5:1, marks 3:1.
- UI copy is English, plain, thousands by `fmt.count`. Words: *shown*, *not shown*, *partly*, *used up*, *cycle*, *reset*. "Quota" no longer appears in the UI.
- Nothing replaced is left behind (`docs/decisions/2026-09-21-no-leftovers.md`).
- Made-up data only in fixtures and tests; never the owner's paths or data.
- Every new test runs under Qt 6.12.0 as well as `.venv`.
- `shortcut:` comments mark a known limit. Comments say only why.

## Review Focus

- The history is restored from an older snapshot, so the anchor run or credited runs are gone → never negative, never a crash; the lost anchor offers a new cycle.
- A reset pressed twice, or with nothing to reset → no change, no second question.
- A wallpaper reset while it is in `myprojects`, then returned and drawn → Remaining goes down by one, once.
- A Multiplier changed after a reset (up, down, to 1) → Remaining is Multiplier less what was drawn since the reset.
- Shares of 100 % and 0 %, favorites fewer than their share, a library smaller than one batch → a batch, right words, no endless empty runs.

---

### Task 1: The ledger of resets

**Files:** Modify `app/engines/multipliers.py`; Test: `tests/test_cycle_reset.py` (new).

**Interfaces — Produces:**
- `class CycleLost(ValueError)` — raised by `usage()` when the baseline's run is not in the history.
- `QuotaUsage.used_at(key: str) -> int` (identity already made); `QuotaUsage.shown(name: str) -> bool`; `QuotaUsage.resettable(*, ordinary: bool, multiplied: bool) -> list[str]` — identities drawn in this cycle, by whether their Multiplier is 1 or above.
- `MultiplierStore.reset(runs, names: Iterable[str]) -> int` — how many changed; names not drawn are ignored.
- `MultiplierStore.new_cycle(runs) -> None` — also when `usage()` raises `CycleLost`.
- On disk: `"resets": {"cycle": <cycle id>, "used": {<identity>: <appearances forgiven>}}`, absent until used.

Rules: Remaining = max(Multiplier − max(drawn − forgiven, 0), 0). Credits of another cycle count for nothing and are dropped at the next write. `new_cycle` writes the baseline `{"run_id": newest run's id or "", "moved_count": len(its moved), "active": []}`, no `resets`, `retries: []`. A malformed `resets` is refused as the rest of the file is.

- [ ] Write `tests/test_cycle_reset.py` in the style of `tests/test_multipliers.py`, asserting: reset of a Multiplier 3 drawn once gives 3 and `shown` False, another draw gives 2; Multiplier 1 drawn, reset, drawn → 0; `reset` returns 0 for a wallpaper not drawn, and the file is not written; `new_cycle` restores all, a later run counts, a retry appended to the anchor run counts once, a second `new_cycle` without a run between forgets retries of the first; with no runs at all `new_cycle` works and the next run counts; credits do not survive an automatic new cycle (`history_reset`); a shorter history than when the credit was made gives Remaining = Multiplier, not more; Multiplier changed 3→5→1 after a reset; the lost anchor raises `CycleLost`, `new_cycle` cures it; `{"resets": {"cycle": 1}}` and a count of 0 or `true` are refused and the file is left byte for byte; a store that failed to save keeps its old values.
- [ ] Run it; expect ImportError on `CycleLost`.
- [ ] Implement. Run it and `tests/test_multipliers.py`; both pass.
- [ ] Commit.

### Task 2: The draw, the counts and the end of a cycle

**Files:** Modify `app/engines/rotator/core.py` (Shares section, `preview`, `_move_phase`, `_retry_moves`), `app/engines/rotator/config.py` (remove what only the New chip used, if nothing else uses it after Task 5: leave until then); Test: `tests/test_batch_shares.py`, `tests/test_multipliers.py`, `tests/test_cycle_draw.py` (new).

**Interfaces — Consumes:** Task 1. **Produces:**
- `Tally` (frozen dataclass): `cells: Mapping[tuple[bool, str, bool], int]` keyed (has a Multiplier above 1, `"not" | "partly" | "used"`, favorite), `left: int`, `appearances: int` (of those with a Multiplier). `count(*, multiplied=None, state=None, favorite=None) -> int`; properties `total`, `shown`, `unseen`, `available` (Remaining above 0); `after_reset(*, ordinary: bool, multiplied: bool) -> Tally`; `after_one(multiplier: int, remaining: int, favorite: bool) -> Tally`; `resettable(*, ordinary, multiplied) -> int`.
- `take_tally(keys, quotas: QuotaUsage, favorites: Favorites) -> Tally`.
- `Split`: `batch` (the fewest that will come), `batch_most`, `favorites`, `multiplied`, `rest`, `favorites_asked`, `multiplied_asked`, `favorites_ready`, `multiplied_ready`, `multiplied_most` as today; new `new_cycle: bool`, `last: bool`, `short: bool`, `full: bool`, `runs_left: int | None`.
- `split_batch(config: Config, tally: Tally | None) -> Split` — None: not counted, the shares as asked.
- `preview()`: `pools` gives way to `tally`; `available_unique` stays (Remaining above 0); `will_reset` = `split.new_cycle`; new `cycle_lost: bool` is not here but in Task 5's facts.

Exact rules, N = `config.count`:
- f = min(share of N for favorites, all favorites in the pool); m asked = share of N, at most N − f.
- Favorites' draw: not shown first at random, then all the others, used up included, equal chances. Multiplier's draw: Multiplier above 1 and Remaining above 0, not taken; not shown first, then equal chances. Rest: Remaining above 0, not taken; when those not shown fit the places left they go first; then weighted by Remaining. The picks are shuffled at the end, as today.
- x = used-up favorites drawn: x_low = max(0, f − not-shown favorites − partly-shown favorites), x_high = min(used-up favorites, max(0, f − not-shown favorites)). `batch` = min(N, available + x_low), `batch_most` = min(N, available + x_high).
- `new_cycle` when nothing is not shown, or nothing has Remaining, and the library is not empty; the split is then made from `tally.after_reset(ordinary=True, multiplied=True)`.
- `last` = not new_cycle and unseen ≤ N − f − `multiplied_most`. `short` = `batch` < N. `full` = f + m asked ≥ N and the library has more than N. `runs_left` = None when `full`, else ceil(unseen / N), at least 1; for a new cycle ceil(total / N).
- The run decides `history_reset` by the same rule over the reserve and what is still in `myprojects` (as today), or when nothing in the reserve has Remaining.
- A retry moves a used-up wallpaper when it is a favorite now.

Log copy: `Every wallpaper has been shown. A new cycle begins.` · `{f} favorites · {m} with a Multiplier · {r} drawn from the rest` · `Only {n} favorites in the reserve; the ordinary draw fills the other {k}.` · `The last batch of this cycle: {n} wallpapers.` The Multiplier shortages keep their lines with "Remaining" in place of "quota".

- [ ] Write `tests/test_cycle_draw.py`: the spec's sample as a `Tally` (34 100 ordinary, 300 with a Multiplier, 4 775 favorites) gives midway `runs_left` 109, batch 200, 20 · 20 · 160, not last; last: `(batch, batch_most)` = (90, 95), last and short; complete: new_cycle, batch 200. On folders, over 20 seeds each: favorites not shown come before any shown; shown favorites, used up included, are drawn with equal chances (counts over 400 seeds within a factor 1.5) and stay at Remaining 0; Multiplier 1 000 and 2 have equal chances in the Multiplier's share once shown; one used up is not drawn by that share; a wallpaper that is both is drawn at most once and can come from either; unseen that fit all come; the promise test of `test_batch_shares.py` (150 random worlds) extended with `batch ≤ moved ≤ batch_most` and "`last` promised → nothing unseen after"; whole cycles run to the end in 30 random small worlds, each cycle showing everything once and no run moving nothing; favorites 100 % with more favorites than N: `full`, `runs_left` None; a library under N: new cycle every run; a used-up favorite whose move failed is moved by a retry, any other used-up one is not.
- [ ] Run; expect failure on `Tally`.
- [ ] Implement; rewrite the assertions in the two older tests that state the superseded rules, keeping every case that still means something.
- [ ] Measure `take_tally` for 38 000 keys: under 100 ms on this machine. Run the four engine tests and `test_rotator_engine.py`, `test_rotator_history.py`; pass. Commit.

### Task 3: The words elsewhere

**Files:** Modify `app/services/snapshot.py`, `app/pages/overview.py`, `app/tray_words.py`; Test: `tests/test_overview.py`, `tests/test_services.py`, `tests/test_tray_icon.py`.

**Interfaces — Consumes:** Task 2's `preview()`. **Produces:** `ReserveCounts.never_used` = not shown in this cycle; new `ReserveCounts.next_batch: int` = `split.batch`; both in `reserve_count.json` (a file without `next_batch` is read as no count).

Copy: card `8 204 not shown this cycle`; loop sentence `The next run draws 200 wallpapers; 8 204 are not shown yet in this cycle.` and `Every wallpaper has been shown. The next run begins a new cycle and draws 200.`; balloon `Rotate to swap in 200; 8 204 are not shown yet in this cycle.` and `Rotate to swap in 200: every wallpaper has been shown, so a new cycle begins.` A new cycle or a last batch says the number `next_batch`.

- [ ] Change the expected words in the three tests, run them, see them fail; implement; pass; commit.

### Task 4: The kit's parts

**Files:** Modify `app/ui/kit/tables.py`, `app/ui/kit/marks.py`, `app/ui/kit/icons.py` (a `reset` glyph, if none fits), `app/ui/kit/__init__.py`, `app/theme.py`, `tools/kit_preview.py`; Test: `tests/test_kit_data.py`, `tests/test_kit_marks.py`.

**Interfaces — Produces:**
- `state_pixmap(state: str, share: float, dpr: float) -> QPixmap` — 14 px; `"not"` hollow ring, `"partly"` ring with `share` of it (what has been drawn) in accent, `"used"` filled disc with a check, `"unknown"` dashed. Cached.
- `StateCell(state: str, share: float, words: str, meta: str, button: CellButton | None = None)` — a table cell drawn by the row's delegate: mark, word over mono meta, the button at the right end. Its button works as one of a `ButtonsCell` (`Table.action_clicked`, hover, tool tip), and its text is `words, meta` for screen readers.
- `TableSummary.set_items(items, states=())` with `states: Sequence[tuple[key, state, text, tip]]` — toggles after the headline, one checked at most; signal `state_picked(str)` (`""` when cleared); `picked() -> str`, `pick(key)`; disabled as a whole by `set_states_enabled(bool)`.

- [ ] Tests first: each state's pixmap differs in shape when both are turned grey; a `StateCell` reports its button's click and not a row click, and paints within a row 38 px and 250 px high; picking, picking again, picking another, Tab and Space on the toggles, focus ring visible; no Qt call added for tables without a `StateCell`. Implement; pass on Qt 6.11 and 6.12; add both to `kit_preview.py`. Commit.

### Task 5: The page from A

**Files:** Create `app/pages/cycle_ui.py`; modify `app/pages/rotator.py`, `app/pages/multiplier_ui.py`, `app/theme.py`, `tests/fixtures/ui/rotator.json`, `app/engines/rotator/config.py`; Test: `tests/test_rotator_page.py`, `tests/test_cycle_page.py` (new), `tests/test_batch_split.py`.

**Interfaces — Consumes:** Tasks 1, 2, 4. **Produces:**
- `cycle_ui.CycleCard(GlassPanel)`: `show(tally, split, runs: int)`, `show_counting()`, `show_problem(words, lost: bool)`, `set_running(number)`; signals `reset_wanted()`, `new_cycle_wanted()`; `texts() -> dict`.
- `cycle_ui.state_of(multiplier, remaining) -> "not" | "partly" | "used"`; `cycle_ui.batch_size(split) -> str` (`200`, `90–95`); `cycle_ui.next_note(split, tally, number) -> tuple[tone, words, offers_new_cycle]`.
- `NextRunFacts.cycle_lost: bool`; `FixtureQuota.shown`.
- Page fixtures: `midway` is `idle`; new `last-batch`, `short-batch`, `new-cycle` (was `will-reset`), `cycle-lost`, `counting`.

Behaviour and copy as in the spec's *The chosen look* and `a.html`, with: callouts `Run 65 ends this cycle with 90–95 wallpapers, not 200: the 90 left, and favorites.` / `A short batch: 90–95 wallpapers, not 200.` / `Every wallpaper has been shown: run 65 begins a new cycle by itself.` / `The shares fill the whole batch: the rest gets no place, and this cycle may never end.`; a library that fits in one batch says `Every run shows the whole library and begins a new cycle.` in the neutral line, no callout. The question before a run says the same, and for a new cycle also how many appearances are dropped. The card stays above the run and its result, without Reset, `waits for run 65`. The state filter works with the words and Favorites; a footer says `62 of 34 200 folders`; the empty table says `No folder here is partly shown.` A row that changes state under the filter stays until the filter or sort is used again, as Favorites' do. `[protected]` folders show a dash and count nowhere. Sorting by Remaining still sorts by the number.

- [ ] Tests first in `tests/test_cycle_page.py`: the card's words in every fixture; badge and callout in each; the filter alone, with words, with Favorites, in Reserve and Current; one-batch library; shares set to 60 and 40 in the panel change the card's runs left and the callout at once; the numbers of the card, the split, the question and the run's record agree; counting 38 000 names leaves no main-thread call over 50 ms. Update `test_rotator_page.py`.
- [ ] Implement. Remove the New chip, `Usage.never_used`, `History.used_set` and their tests if nothing else uses them; the chip column shows only when a folder is Unidentified.
- [ ] `tools/ui_snapshot.py --page rotator` for every state at 1280x860 and 1040x720, compared with `a.html` by eye: nothing cut off, Start rotation in view, no scroll bar in the left column at 1280x860. Commit.

### Task 6: The resets from B

**Files:** Modify `app/pages/cycle_ui.py`, `app/pages/rotator.py`, `app/pages/multiplier_ui.py`, `app/pages/__init__.py`, `app/theme.py`; Test: `tests/test_cycle_page.py`.

**Interfaces — Consumes:** Task 1's `reset` / `new_cycle` / `resettable`, Task 2's `Tally.after_reset` / `after_one`, Task 5.
**Produces:** `cycle_ui.ResetQuestion(ConfirmDialog)` — `ask()` gives `(ordinary, multiplied)`; `cycle_ui.RowResetPopup` — `open_for(table, row, …)`, signals `confirmed(str)`, `new_cycle_wanted()`; `MultiplierEdits.reset(names: list[str] | None)` (None: a new cycle), signal `was_reset(int)`.

Rules: the write is off the window's thread and re-reads the history first; Reset is off while the Rotator is busy (`_busy()`), while counting, when nothing was shown and when the numbers are not known, and the reason stands beside it; a question open when a run or a recount changes the numbers shows the new ones. After it the page, the Tracker's Remaining, Overview and the tray's count are right without a restart. Toasts: `New cycle: 12 640 wallpapers reset, and run 65 is its first. No folder was moved.` / `12 460 wallpapers reset. No folder was moved.` / `Lantern Alley Loop reset: 13 left → 20.`; a failure: `The reset could not be saved: …`, nothing changed. Focus after: the row's Multiplier, or Start rotation.

- [ ] Tests first: titles, numbers and Now/After for each combination of ticks against `Tally`; Enter on every control of the question does not confirm, Escape cancels, Cancel has focus; nothing ticked disables the button; a held Enter in the row popup; reset of a row, a group, all, on real temporary folders, then a run, and Remaining as Task 1 says; `cycle-lost` cured by the card's button; a save that fails; a reset asked while a run starts is refused; both pages show the new number.
- [ ] Implement; add fixtures `reset` and `row-reset`; snapshots as in Task 5 against `b.html`. Commit.

### Task 7: The vault

**Files:** `docs/rotator.md`, `docs/overview.md`, `docs/tracker.md`, `docs/tray.md`, `docs/configuration.md`, `docs/development.md`, `docs/README.md` if a page is added, `docs/images/rotator*.png`, `docs/decisions/2026-12-28-rotation-cycle.md` (new; supersedes multiplier-quotas and batch-shares, carrying over what still holds), `docs/decisions/2026-12-28-spinbox-without-nobuttons.md` only if a rule for later work is worth it, `docs/decisions/README.md`, `CHANGELOG.md` under `[Unreleased]`, `README.md` if it describes the draw.

- [ ] Every sentence in `docs/` with quota, exhausted, never used, New chip or weighted by Remaining is right again; the superseded notes keep their text. Images come from `tools/ui_snapshot.py`. Commit.

### Task 8: The whole

- [ ] Every test file under Qt 6.11 and 6.12; `run_app.py --selfcheck`; `tools/release.py check`.
- [ ] Simulate 650 runs with the shipped `_draw` on the owner's counts, read only: each cycle ends by itself, `last` is kept every time.
- [ ] Whole-branch review, fixes, scan for personal data, pull request.
