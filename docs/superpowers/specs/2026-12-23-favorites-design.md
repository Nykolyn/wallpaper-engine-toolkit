# Favorites, and shares of a rotation's batch — design

**Status.** Built, 2026-12-23. Chosen by the owner for the tables: the lit row (variant C);
for the shares: the split of the batch (variant B); for the widgets: the lit
glass (variant C) with a living gradient, movement **Tide**, strength **Clear**.

**Why.** The owner marks the wallpapers they like and wants every generation to
bring some of them back, instead of leaving it to a draw from a reserve of
38 000. The same goes for the wallpapers they gave a Multiplier above 1.

## What was found

**How Wallpaper Engine does it** (read from the 2.9 UI's own script):

- Favorite is Steam's own Workshop favorite, set through
  `ISteamUGC::AddItemToFavorites` / `RemoveItemFromFavorites`.
- Only a wallpaper with a Workshop id can have it. A local one is always
  `favorite: false`, and the menu item is not offered.
- The mark is a heart: on the preview when set, a toggle button in the details,
  "Add to / Remove from Favorites" in the menu. It changes at the click, before
  Steam answers.
- "My Favorites" is a filter, and Favorite is a sort order.

**Read from Steam on the owner's machine, nothing written:**
`CreateQueryUserUGCRequest` with the Favorited list works through the DLL the
Toolkit already uses. It returned 5 722 items in 115 pages, 27 s one page at a
time. Steam has no "is this one a favorite" call, so the list has to be cached.

**Local copies lose their link to Steam.** Of 3 075 subscribed folders read, 566
name their Workshop id in `project.json`; 26 of those name another item's. A copy
in the reserve is mostly known only by its folder name, which is the id.

**Scale.** Of 38 181 reserve folders, 4 997 are copies of Steam favorites (by
folder name or `project.json`), 4 765 of them with quota left. 295 have a
Multiplier above 1 and quota left. The batch is 200, so a full cycle is about 190
runs; 20 favorites a run use up 4 765 in 238 runs, so they last the whole cycle.

## Goals

1. **A favorite value for every wallpaper in the library**, decided by where the
   folder is:
   - in Steam's Workshop folder (`431960/<id>`): Steam's favorite, read and
     written. The path decides, as it does for unsubscribing today;
   - anywhere else (the reserve, `myprojects`): the wallpaper's own local value,
     kept by the Toolkit.
2. **The value moves with the wallpaper.** To reserve's copy, and Cleaner's
   **Move to reserve**, give the local copy the value the Workshop one had.
3. **In the tables:** the Rotator's Reserve and Current, the Tracker (table and
   grid), Cleaner, To reserve. Favorite and not favorite are told apart at a
   glance, one click changes it, and the table sorts by it. The Rotator and the
   Tracker also get a favorites-only filter.
4. **In the desktop widgets:** both designs, compact and expanded, show whether
   the wallpaper on screen is a favorite, and it can be changed from there.
5. **The change is animated and immediate**, as in Wallpaper Engine. When Steam
   refuses, the mark goes back and says why.
6. **The Rotator asks for two shares of the batch:** favorites, and wallpapers
   with Multiplier above 1. Each is a number of wallpapers or a percentage.
   Both start at 10 %. A change is remembered for the runs that follow.

**Non-goals.** Favoriting from Review's gallery (those are not the owner's
wallpapers yet). Changing many at once. Steam's votes. Writing local favorites
into Wallpaper Engine, which has nowhere to put them.

**Anti-goals.** Losing a local favorite. Showing a value Steam does not have.
Removing Steam favorites the owner did not click. A slower table.

## Behaviour

**Local favorites** are keyed by the folder identity the multipliers use, so
they survive moves between the reserve and `myprojects` and a `[protected]`
rename. They live in `data/favorites.sqlite`, because the window and the tray
both write them. A file that cannot be read is reported, never replaced with an
empty one.

**Moving from the Workshop.** The value is read before the copy and written for
the new folder's name once the copy is published, before the Workshop folder and
its subscription go. A copy that fails leaves nothing behind. If the value is not
known (Steam's list never read), the list is read first; if that fails too, the
wallpaper is still copied and the result says that its favorite was not carried
over. Steam's own favorite is left as it is: neither utility removes it.

**Copies made before this feature** get their value once, when Steam's list is
first read whole: a folder outside the Workshop whose name, or the id in its
`project.json`, is in that list becomes a local favorite. From then on the copy
and the Workshop item are separate, and a change to one does not touch the other.
The file records that this was done, so a heart removed later does not return.

**Steam's list** is cached in the same file, in a table of its own: a Workshop
folder and its copy in the reserve usually have the same name, and their marks
must not meet. Pages show the cache at once and it is read again in the background
when it is older than a day as the window opens, and on Refresh. A partial read
never replaces a whole one. A click made during a read wins over what that read
returns. An empty answer replaces a list that has some only on Refresh, and never
starts the marking of the copies. Clicks made meanwhile go between groups of pages;
Steam may show Wallpaper Engine as running meanwhile. Steam is asked by a process that
lives for seconds, because Steam counts a process as the running game until it ends. Without Steam the cached
values stay visible, and a click on a Workshop wallpaper says that Steam is not
running.

**Items Steam no longer has** (not found, access denied, deleted: the three
answers Cleaner already treats as unavailable). Steam cannot store a change for
them, so their mark in Cleaner is kept in the same file, in a third table by
Workshop id, and Move to reserve carries it over like any other.

**The Rotator needs no Steam.** Everything it draws is a local copy. If
`favorites.sqlite` cannot be read, a run still goes ahead: the ordinary draw fills
the share, and the page, the question and the log warn.

**The widgets** are drawn by the tray's process and the tables by the window's.
Both use the same file and notice a change the other made, so a heart clicked in
one shows in the other, and neither overwrites the other's change.
The widget has no toast: it shows a refusal by itself, with the reason in its tool
tip. When the wallpaper changes by itself, the mark follows quietly.

**The widget's glass is a living gradient** while the wallpaper plays and its
timer runs, for favorites and the others alike, each in its own colours. It is
seen, but does not draw the eye. Paused, finished or timer unknown: it eases to a
stop where it is. With Windows' animations off it stands still. It does not run
while the widget is hidden.
Favorites run from coral through rose to plum, the others from teal-blue through
indigo to lilac. **Tide**: soft bands of these colours travel the way progress
does — left to right across the Rectangles, clockwise around the Rings, through
the lit row in Expanded — one loop in 14 s, two monitors out of step.

**States of the mark:** not favorite, favorite, hover, keyboard focus, saving,
failed (back to the old value), unknown (Steam's list was never read: neutral
and not clickable, never shown as "not favorite").

**Shares.** With a batch of N, taken after the `[protected]` folders are left
where they are:

1. A percentage is a percentage **of the batch**, rounded up: 10 % of 200 is 20.
   A number is taken as it is, up to N.
2. Favorites with quota are drawn first, weighted by Remaining as today.
3. Then wallpapers with Multiplier above 1 and quota, from those not yet drawn.
   One that is both counts as a favorite.
4. The rest of the batch is drawn as today, from everything left. The shares
   are therefore a **guaranteed minimum**; 0 means "nothing reserved".
5. Too few to fill a share: the ordinary draw fills the gap, and the page, the
   question before the run and the log say so. If the two shares ask for more
   than N, favorites are filled first and the page says what the second gets.

Multiplier quotas keep their meaning
([decision](../../decisions/2026-10-12-multiplier-quotas.md)): a favorite spends
an appearance like any wallpaper, and the cycle ends as it does now.

**The bar glides** (owner's request): when a share changes by typing, the arrow
keys, the unit, the batch or the other panel, its edges ease to their new place
instead of jumping. An edge under the pointer keeps up with it. A change on the way
goes on from where the edge is. The numbers step, as everywhere.

**Where it asks.** Under Batch in **Next run**, and in **Start run N?** before
anything moves: both shares are visible and can be changed in both places. A
change is saved to `config.json` as it is made. "What a run does" and the
question say the outcome in numbers (*20 favorites · 20 with a multiplier · 160
drawn from the rest*). The run's log says the same, and `run_meta.json` keeps
the counts; `history.json` keeps its shape.

## Constraints

- No Steam or disk work on the GUI thread; no Python per painted frame
  ([decision](../../decisions/2026-09-18-python-off-gui-paths.md)). The
  animation repaints one cell only and can be drawn from prepared frames.
- With Windows' animations off, the change is instant and still clear.
- The living gradient is the one animation that runs all day, so it moves a few
  prepared images under the lens's mask about 12 times a second and does not
  repaint the widget. Measured offscreen at 150 %, without the cost of handing the
  picture to Windows: 0.4–0.6 ms a tick (0.5–0.8 % of one core), against 2.2–3.7 ms
  (2.6–4.4 %) for painting today's widget in full. As built: 0.2–0.95 ms a tick
  offscreen, and on a real desktop 1.4–2.9 % of one core for a widget's process with
  the light moving, 0.9–1.3 % without. The rule it lives by, *nothing runs Python per
  frame*, gets this exception in
  [a decision note of its own](../../decisions/2026-12-23-living-widget-glass.md).
- There can be one Steam connection at a time in a process. Subscribing uses the
  window's; favorites have a process of their own.
- The tables are already wider than their panel, so the mark must be visible
  without scrolling sideways. A click on a row opens its folder, so the mark
  needs a target of its own.
- `Config.from_dict` accepts whole numbers above 0 only, so a saved share of 0
  would come back as the default. The loader has to accept 0 for the shares.
- Colour is never the only difference between favorite and not favorite.

## Approaches considered

1. *Steam for Workshop wallpapers, a local file for the rest* — **picked**: it
   is what the owner asked for, and Wallpaper Engine shows the same hearts.
   A copy is separate from its Workshop item, so a rotation never waits for Steam.
2. *Everything local, imported once from Steam* — simpler and works offline,
   but the two drift apart from the first click.
3. *A Wallpaper Engine folder called Favorites* — would hold local wallpapers
   too, but Wallpaper Engine has to be closed to write it.

## Calls made here, and how they were settled

- The percentage is of the batch, not of all favorites (which would be 477
  today).
- "Count > 1" is the Multiplier column, with quota left.
- The Multiplier share always respects the quota. It lasts: those wallpapers
  have about 5 400 appearances left, 270 runs at 20 a run.
- A favorite respects its quota like any wallpaper; at the present numbers the
  share never runs dry inside a cycle.
- Writing to Steam had not been tried. It was, with the owner's yes: one item was
  added, read back and removed, each change taken in about 0.3 s, and the list
  ended as it began.
- "Copies made before this feature" get their hearts from Steam once; the owner
  said yes.
- The Multiplier share is sized during the run, from what is left once the
  favorites are drawn. Before it the page can only promise a floor ("at least").
- A copy that is not a favorite does not clear the mark of a folder of the same
  name among the current wallpapers: losing a local favorite is worse than a stale
  one.
- The tray asks for Steam's list a minute after it starts and then every hour, only
  while a widget is shown. A list less than a day old is left alone; Steam is often
  not up yet a minute after logon.
- The mark keeps 3:1 against its ground, so four tones differ from the approved
  picture ([decision](../../decisions/2026-12-23-heart-contrast.md)).

The decisions that came of this:
[where a favorite lives](../../decisions/2026-12-23-favorites-steam-and-local.md),
[the shares of a batch](../../decisions/2026-12-23-batch-shares.md) and
[the living glass](../../decisions/2026-12-23-living-widget-glass.md).
