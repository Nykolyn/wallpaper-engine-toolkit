# To reserve

**Utilities → To reserve** (Ctrl+0) keeps copies of subscribed wallpapers in the
same reserve used by Rotator. Set that folder in Settings first, and keep Steam
running so the app can verify the current account's subscriptions.

Opening the page scans in the background. It looks at the Workshop library
and checks both the reserve and the current wallpapers folder set in Settings
(Rotator's destination). Only active,
fully downloaded wallpaper projects with readable `project.json` and nonempty
content are listed. Copies already in either folder are excluded by Workshop ID,
including renamed folders. A folder named after the same Workshop ID in either
location also blocks another copy. Both folders are checked again before copying;
changing either setting requires a fresh scan. A configured folder that cannot be
read stops the operation rather than allowing duplicates.

Compiled scene projects may name `scene.json`, `gifscene.json` or another scene
file stored inside the corresponding `.pkg`. The matching nonempty package is
accepted when the named scene file is absent, including files in subfolders.

The table shows a preview, title, author, type and folder size. Author names use
the existing Steam cache; missing names are looked up through the same Steam
client as Review. A name Steam cannot supply is shown as a dash and does not
prevent copying. The footer shows the total size and the size of the selection.

- **Copy all to reserve** copies the whole list.
- **Copy selected** copies checked rows; **Select all**, Ctrl+A and Space work as
  in the other tables.
- The **+** on a row copies that wallpaper. Clicking its title opens its folder.
- The **heart** beside a title says whether the wallpaper is a
  [favorite](#favorites). A click on it, or Ctrl+D on the current row, changes
  that and never checks the row; the small heart in the column's title sorts by it.
- **Refresh** checks subscriptions, the reserve and current wallpapers again, and
  reads your favorites from Steam.
- **Stop** interrupts scanning or copying, and the wait for Steam's favorites.
  Completed copies remain in the reserve,
  and unfinished rows remain in the list.

Copying preserves the Workshop originals and subscriptions. Progress shows the
current wallpaper, bytes and wallpaper count, both on this page and in the shared
status line, refreshed up to five times a second. Scanning and copying use
background CPU, disk and memory priority. Copying has no application speed limit;
animated previews pause during the operation. Each copy is staged beside the
reserve, checked against the source file list and sizes, then published without
replacing an existing folder. Failed or cancelled copies are cleaned up; any
cleanup failure reports the location.
Failed rows keep their error message for retry.

## Favorites

The hearts here are Steam's own favorites, the ones Wallpaper Engine shows. **A copy
gets the favorite its original has**: the heart shown when the copying starts, a
click still being saved included. From then on the two are separate: the copy's is
kept by the Toolkit, as in the [Rotator](rotator.md#favorites), and changing one
leaves the other alone. A wallpaper that is not a favorite gives a copy that is not
one: a mark left by an older copy of that name goes. It stays if a folder of that
name, `[protected]` or not, is among the current wallpapers, because the mark is that
folder's too, or if the current folder is not set or cannot be read. The hearts can be clicked during a
copy; that changes Steam's favorite, not the copy being made.

If Steam's list was never read, it is read first (*Reading Steam's favorites…*,
about half a minute), and the copying starts after it. If it cannot be read, or the
Toolkit's favorites file cannot be read or written, the wallpaper is copied all the
same and the result says that *its favorite was not carried over*, or for several
how many are without their favorite; the log names them. Set those in the Rotator.
If only the removal of an old mark failed, it says that the copy *may show an old
favorite mark*. A favorites file in use by another process does not slow the copying:
its marks are written with the next wallpaper, or at the end, after a wait of up to
ten seconds.

## While it copies

Rotator and Cleaner cannot change the reserve during a copy. Reserve settings
are read-only until that job finishes. The utility has no scheduling, rotation,
unsubscribe or source deletion options.
