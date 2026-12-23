# Cleaner

Two tabs above the table: **Unavailable** — downloaded Workshop wallpapers
whose Steam records are unavailable — and **[Outside playlists](#outside-playlists)**
— subscribed wallpapers you did not put in any playlist.

## Unavailable

**Downloaded Workshop wallpapers whose Steam records are unavailable.**

The table includes **Tags** and **Age**, read from the local `project.json`
even when Steam cannot describe the wallpaper. Missing values show a dash.

Cleaner is the first page under **Utilities** (Ctrl+5). Its sidebar chip is
the total number of wallpapers still to process, including those hidden by
the current folder filter. A completed check with no matches shows **0**.

The check starts automatically when the application window opens. It lists
downloaded Workshop folders with `project.json`, then asks Steam for item
details in batches of up to 200. Cached answers are reused for at most one
day; **Check again** forces a fresh check, and reads your favorites from Steam. No Steam Web API key is needed.
Disk and network work runs off the window's thread; local metadata and sizes
are read only for matches, and previews are loaded only for visible rows.

Steam must explicitly report FileNotFound, AccessDenied or ItemDeleted to
put an item in this table. These codes mean the record is unavailable to the
public API; they do not establish why it disappeared. Timeouts, connection
failures and other inconclusive answers do not become cleanup candidates.
If a check fails, previous results remain visible with an error notice.

Choose **All wallpapers** (the default) or a Wallpaper Engine browser folder
above the table. Folder membership comes from Wallpaper Engine's saved
`config.json`; it may lag changes made before Wallpaper Engine saves it.
The reserve and `myprojects` copies are not scanned: they do not need a live
Workshop record to remain usable.

| Column | Meaning |
|---|---|
| FOLDER | Local preview, the [favorite's](#favorites) heart, wallpaper title and Workshop folder ID. Hover for its full path. |
| AUTHOR | The author's last known name from the shared Steam cache, or — when unknown. |
| TYPE | Type from the local `project.json`. |
| SIZE | Total size of the folder's files, including its preview. |
| DATE | Windows folder creation date and time in your local timezone; not a verified subscription date. |
| Actions | Trash unsubscribes and recycles; + moves to the reserve. |

Click a row, or focus it and press Enter, to open its folder in Explorer.
Column headings sort the table; SIZE and DATE sort by their actual values.

Tick the first column to select rows. **Select all** (or Ctrl+A in the table)
selects every visible row; repeat to clear the selection. Space toggles the
focused row. **Delete selected** and **Move selected to reserve** ask once for
the entire selection and process it in the background. Steam is opened once
for the whole selection: unsubscriptions are asked for 50 at a time, because
Steam forgets requests past about 100 pending, and each batch is awaited
together; a wallpaper Steam kept is asked for once more
([why](decisions/2026-12-01-cleaner-unsubscribe-batches.md)), and the folders go
to the Recycle Bin one by one (or are
[deleted permanently](settings.md#deleting) if Settings says so).
Steam drops them one after another, about 0.4 s each, so the wait lasts as
long as Steam keeps dropping them and gives up only after 5 s without one
([why](decisions/2026-11-26-cleaner-batch-steam-and-rename.md)).
Changing the folder filter drops selections that are no longer visible.
Successful rows disappear; failed rows remain selected for retry, with details
in the Cleaner log. Individual row actions still work.

**Trash** asks before unsubscribing through the running Steam client and
sending the folder to the Windows Recycle Bin, as Tracker and Rotator do (or it
is [deleted permanently](settings.md#deleting) if Settings says so).
If Steam cannot unsubscribe, the source stays on disk.

**+** uses the Rotator's reserve folder, configured in Settings. It asks
first. A matching destination name is an error; nothing is overwritten.

- **Reserve on the Workshop folder's drive** (the usual case): the folder is
  moved, not copied — renamed into a holding folder beside the reserve, then
  Steam is asked to unsubscribe, then it is renamed into the reserve under its
  Workshop ID. If Steam will not let go, the folder is put back where it was.
  A folder Wallpaper Engine is showing cannot be moved; then nothing changes
  and Steam is not asked. Nothing goes to the Recycle Bin: the wallpaper is in
  the reserve. If a rename fails halfway, the error names the holding folder
  that keeps it.
- **Reserve on another drive**: it checks available space, copies into a
  temporary sibling folder, verifies the source and destination file lists
  and sizes, then publishes the copy under its Workshop ID. Only then is the
  Workshop subscription dropped and the source recycled. If removing the
  source fails after copying, the verified reserve copy is kept and the error
  reports its path.

The wallpaper's [favorite](#favorites) goes with it.

Only one Cleaner action runs at a time. Rotation and Cleaner actions wait
for each other, so the Rotator cannot take a wallpaper while it is moving.
Successful actions remove the row and decrease the sidebar count.
The sidebar badge is hidden when no unavailable wallpapers remain.

Steam result meanings: [Steamworks EResult documentation](https://partner.steamgames.com/doc/api/steam_api#EResult).

## Favorites

In both tabs the heart beside a title says whether the wallpaper is a favorite. A
click on it, or Ctrl+D on the current row, changes that and never opens the folder;
the small heart in the column's title sorts by it. The favorites are Steam's, as in
[To reserve](reserve.md#favorites). Steam cannot store a change for an item it no
longer has, so for those the Toolkit keeps the change itself.

**Move to reserve gives the copy the favorite the wallpaper has** when the move
starts. The marks are written together once every wallpaper is in its place, so they
never hold up a folder; one that is put back carries nothing, and Steam's own
favorites are not changed. A folder of the same name among the current wallpapers
keeps its favorite ([details](reserve.md#favorites)). If Steam's list was
never read, it is read before anything moves (the status line says *Reading Steam's
favorites…*). If a favorite is not known or cannot be written, the wallpaper is
moved all the same, and the result and the log say that *its favorite was not
carried over*, or that it *may show an old favorite mark*.

## Outside playlists

**Subscribed wallpapers of a folder that are in no Wallpaper Engine playlist.**

For the daily habit: subscribe to new wallpapers, add the ones you like to a
playlist, and let this tab unsubscribe from the rest.

A wallpaper is listed when its Workshop folder (`…/431960/<id>` with a
`project.json`) is on disk, it is in the chosen folder, and no playlist holds
it. *A playlist* is every saved playlist and every monitor's running playlist,
for every user in Wallpaper Engine's `config.json`; you do not name one. A
wallpaper a monitor shows on its own, outside a playlist, is not kept by that.
Ids a folder still remembers after you unsubscribed are not listed: there is
nothing on disk to remove. The reserve and `myprojects` are not scanned.

The check is local — no Steam call — and runs the first time the tab is shown,
then on **Check again**, which also reads your favorites from Steam.

**Folder** offers Wallpaper Engine's folders and **All wallpapers** (every
subscribed one). Your choice is remembered. Until you choose, and when the
remembered folder no longer exists, the tab starts at the folder that is
[Review's source](review.md#what-gets-reviewed); a Review source that is not one
folder starts at All wallpapers.

**Trash** and **Delete selected** unsubscribe through the running Steam client
and send the folder to the Recycle Bin, as on the Unavailable tab. There is no
move to the reserve here.

Wallpaper Engine writes `config.json` some time after you change a playlist,
so a playlist you saved a moment ago may not be in the file yet. Two things
guard against unsubscribing from a wallpaper you just added:

- the confirmation says when Wallpaper Engine last saved its playlists, and
- right before unsubscribing, the playlists are read again; anything now in one
  is kept, leaves the list, and the result says how many. If `config.json`
  cannot be read at that moment, nothing is unsubscribed.

Neither helps when Wallpaper Engine has not written the file at all — check the
time in the confirmation. See
[the decision](decisions/2026-11-25-reread-playlists-before-unsubscribe.md).

The sidebar badge counts only unavailable wallpapers.
