# The rotation cycle: who is drawn first, progress and reset — design

**Status.** Built, 2026-12-28. Rules settled with the owner in chat, 2026-12-27. The look was chosen by the
owner on 2026-12-28 from three working mock-ups: A ("the ring") for the page, B ("the
cycle map") for both resets.

**Why.** The owner gives wallpapers a Multiplier and marks favorites, and wants the
shares kept for them to bring what has not been shown yet before anything repeats.
They also want to see how far through the library the Rotator is, and to start any of
it over when they like, not only when the application decides to.

## Words

- **Multiplier** — how many times a wallpaper may be drawn in one cycle. Default 1.
- **Remaining** — Multiplier less the times it was drawn in this cycle, never below 0.
- **Shown** — moved into `myprojects` by the Rotator at least once in this cycle. It
  is not whether Wallpaper Engine has had it on screen; the Tracker knows that.
- **Cycle** — the time in which every wallpaper goes through the Rotator once.
- **Reset** — Remaining goes back to the Multiplier, and the wallpaper is *not
  shown* again.

Every wallpaper is in one of three states:

| State | Ordinary (Multiplier 1) | With a Multiplier above 1 |
|---|---|---|
| Not shown | Remaining 1 | Remaining = Multiplier |
| Partly shown | — | 0 < Remaining < Multiplier |
| Used up | Remaining 0 | Remaining 0 |

## What was found

Measured on the owner's library, nothing written: 38 368 wallpapers, 5 037 favorites,
298 with a Multiplier above 1 (from 2 to 1 000), 69 that are both, 15 runs of 200.

| The owner's rule | Today |
|---|---|
| Favorites: not shown first, then all equal | No. Weighted by Remaining; a used-up one is never drawn |
| Multiplier: not shown first, then all equal | No. Weighted by Remaining: one with 1 000 comes in every run, one with 2 waits for dozens |
| A favorite with a Multiplier can come from either share | Yes. It is in both pools; the batch holds it once |
| Reset, progress | Neither exists |

**The end of a cycle does not work today.** It waits for Remaining 0 everywhere. In a
simulation of that library the batch falls from 200 to 28 after about 195 runs, then
to 3, and stays there for some 800 runs: three wallpapers with 1 000 hold the cycle
open. By the rule below it ends with one or two short batches and nothing left unshown.

## Rules

A batch of N (Folders per run) is drawn in this order. A wallpaper is in a batch once.
`[protected]` folders take no part.

1. **Favorites' share.** From every favorite in the reserve: the ones not shown, at
   random; then, if the share is not full, all the others with equal chances, **used up
   included**. A used-up one stays at Remaining 0.
2. **Multiplier's share.** From wallpapers with a Multiplier above 1 and Remaining
   above 0 that step 1 did not take: the ones not shown, at random; then the others with
   equal chances.
3. **The rest.** From everything left with Remaining above 0, weighted by Remaining, as
   today. More favorites and more with a Multiplier can come in here. Once all those not
   shown fit in the places left, they go first, so that a cycle does finish.

A favorite with a Multiplier can be drawn by either step, so a batch of 200 with 10 %
and 10 % brings 20 for favorites **and** 20 for the Multiplier. Each wallpaper drawn
fills one place and spends one appearance. The shares are a percentage of N, not of
what is left.

**A short batch** is made of what there is. With N = 200 and 90 wallpapers with Remaining
it holds those 90 and the used-up favorites their share still has room for once the ones
not shown are in: at most 110, and 90 to 95 when 15 favorites are not shown. It is not topped
up from the next cycle.

**The last batch of a cycle** is the one certain to bring every wallpaper not shown. It is
often short, but need not be: many with a Multiplier may still have Remaining. The page
says *last* only when it is certain, and *short* only when fewer than N can come.

**A new cycle begins by itself** at the first run that finds every wallpaper shown (or
nothing in the reserve with Remaining). Every Remaining goes back to its Multiplier;
appearances that large Multipliers had left are dropped. The page and the question
before the run say so before it happens. The history of runs is kept. A library that fits
in one batch starts a new cycle at every run; that is said as a note, not a warning.

**A folder that cannot be moved** does not hold a cycle open: when those are all that is
not shown, the cycle counts as finished. The ones that failed in the last run are drawn
last. (Found while building: one such folder would have stopped the Rotator for good.)

**Shares that fill the whole batch** leave the rest no place, and the cycle may never end.
That is the owner's to set: the page warns, and says no number of runs left.

**A reset by hand**, at any time but during a run:

- **one wallpaper**, from its row;
- **ordinary wallpapers**: every one with Remaining 0 goes back to 1;
- **wallpapers with a Multiplier**: every one with Remaining below its Multiplier goes
  back to it;
- **both groups together**, which is a new cycle.

A group reset says how many wallpapers it changes and asks first. A reset does not
move folders, change Multipliers or favorites, or remove runs from the history. A
wallpaper now in `myprojects` can be reset too, and may be drawn by the next run.

A reset of one wallpaper or one group after everything was shown reopens the cycle, so the
next batch may hold little more than what was reset. The question says what the next batch
will be, and offers the new cycle beside it.

**Retrying a run's failures** also moves a used-up wallpaper that is a favorite, since its
share may have drawn it. It stays at Remaining 0.

## What the owner has to see

1. **Progress of the cycle:** shown of all, in numbers and as a share (*1 984 of
   38 368 · 5 %*); about how many runs are left (not shown ÷ batch, said as a floor).
2. **The same by kind:** ordinary (shown, not shown); with a Multiplier (not shown,
   partly, used up, and appearances left of all); favorites (shown of all).
3. **Each wallpaper's state** in the Reserve and Current tables, beside its Multiplier,
   and a way to leave only the wallpapers in one state.
4. **What the next run is:** an ordinary batch, the last of the cycle and its size, or
   the first of a new one. A short batch offers the reset beside it.
5. **The resets**, each with what it will change before it is pressed, and what it did
   after.

States to draw: being counted; nothing shown yet; part-way (the usual); the last batch
of the cycle; everything shown; after a reset; a run under way (reset not offered,
with the reason); history or multipliers cannot be read (no numbers, no reset, and why);
both read, but the run the cycle was counted from is gone from the history (no numbers and
no run, but a new cycle can be started, which puts it right).

It lives on the Rotator page, which is what the owner has open when they think about
the next run. The window is 1280 × 860, at least 1040 × 720.

## The chosen look

**From A: the page.**

- **This cycle**, a card at the top of the left column in every state of the page: a ring
  with the share, shown of all, at least how many runs are left; then the kinds (ordinary,
  with a Multiplier, favorites) by state; **Reset…** in its head, with the reason beside
  it when it is off.
- The same ring, 14 px, marks each wallpaper in **Remaining**: hollow is not shown, part
  of a ring is partly, a filled disc with a check is used up; beside it the word and *13
  left*. It replaces the **New** chip.
- The counts by state in the line over the table are its filter: one at a time, a second
  press clears it.
- **Next run**: the two folders share one line, whole paths in their tool tips. A badge
  (*Last of the cycle*, *First of a new cycle*) and, over **Start rotation**, one callout:
  the last batch and its size, a short batch, a new cycle, or shares that fill the batch.
  The first two offer **New cycle instead…**.
- **What a run does** is three one-line steps in the same panel, the check for a
  `project.json` in the tool tip of the first. It gives way in a low window and to a
  callout; **Start run N?** always has the steps in full.

**From B: the resets.**

- **Reset…** opens one question: the two groups ticked, each with its bar by state and how
  many it changes, and a table *Now / After* of what is shown, runs left and the next
  batch. The title follows the ticks (*Start a new cycle?* with both). The button names the
  number. Cancel has the focus and Enter never confirms.
- **One wallpaper**: a button in its row, always there unless it is not shown, opens a
  small popover: *13 left → 20 left, not shown*, what the next batch becomes when that
  matters, and **Reset**. A held Enter does not run through it.

## Non-goals and anti-goals

Not included: resetting a hand-picked selection or the rows a filter leaves, undo, a
reset by schedule, counting what Wallpaper Engine really had on screen, charts over
time, changes to the widgets and the tray beyond their words.

Failures even if it works: losing a run, a Multiplier or a favorite; a number on the
page that the next run does not keep; a reset pressed by accident; a slower table.

## Constraints

- **The history is not touched.** `history.json` keeps its shape, and a reset is kept in
  `multipliers.json`, which versions before this must still read. A reset of both
  groups can use the cycle baseline that file already has; the others are a count, by
  wallpaper, of appearances no longer held against it, valid for the cycle it was made in.
- A cycle is anchored to a run in the history. If that run is lost every rotation is
  refused today, with no way out; starting a new cycle anchors it again.
- Unreadable quotas are never taken as defaults: no numbers, no reset, no run, as today.
- **New** on a row, the page, Overview and the tray must all use *shown* as defined here.
  Today **New** comes from the history alone and would not notice a reset.
- What the page promises before a run is a floor the run keeps. Where the size of the
  last batch depends on the draw it is said as a range, *90–95*.
- Counting and saving stay off the window's thread; tables of 38 000 rows must not slow
  down ([decision](../../decisions/2026-09-18-python-off-gui-paths.md)).
- The kit's tokens and controls; colour is never the only difference between states.

## Approaches considered

**Where a reset is kept.**
1. *Beside the multipliers, as described above* — **picked**. The history stays the
   record of what happened, and older versions go on reading both files.
2. *Marking or removing runs in the history* — loses what the Tracker and the log need,
   and cannot reset one wallpaper.
3. *A counter of its own for every wallpaper, instead of working it out from the runs* —
   simple to reset, but a second truth that can drift from the history.

**When a cycle ends.**
1. *When every wallpaper has been shown* — **picked**, the owner's definition.
2. *When every Remaining is 0* — today's; fails as measured above.

## Decisions this changes

- [Multiplier quotas](../../decisions/2026-10-12-multiplier-quotas.md): the cycle no
  longer waits for every quota to run out.
- [Batch shares](../../decisions/2026-12-23-batch-shares.md): the shares are no longer
  weighted by Remaining, and favorites may come in used up.

Both are superseded by a new note in the same pull request; what they say about physical
copies, minimum shares and percentages is carried over into it.

## Calls made here, for the owner to check

- **The rest of the batch stays weighted by Remaining.** The rules given were for the two
  shares. So a wallpaper with Multiplier 1 000 still comes in nearly every run, through
  the rest. With equal chances there too, a Multiplier would set only how many times in a
  cycle, no longer how often.
- **The Multiplier's share needs Remaining above 0**, unlike the favorites'. Otherwise the
  Multiplier would limit nothing.
- **New wallpapers hold a cycle open.** One added to the reserve is not shown, so if some
  arrive every week near the end, batches stay short until there is a pause. The page
  offers the reset beside a short batch.
- **A failed run counts what it moved**, as today; a batch returned before it was played
  through still counts as shown. The reset of one wallpaper is the way back.
