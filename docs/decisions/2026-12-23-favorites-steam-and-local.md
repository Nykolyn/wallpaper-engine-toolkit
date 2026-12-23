---
date: 2026-12-23
status: accepted
source: "owner, in chat, on the favorites branch"
tags: [data, steam, rotator]
---

# A Workshop wallpaper's favorite is Steam's; every copy has its own

**Decision.** The folder's path decides whose favorite it is. In Steam's
Workshop folder (`431960/<id>`) it is Steam's own, read and changed through
Steam. Anywhere else, in the reserve or `myprojects`, it is a local value the
Toolkit keeps, whatever id the copy's name or `project.json` has.

- **It moves with the wallpaper.** To reserve's copy and Cleaner's **Move to
  reserve** give the local copy the value the original had. Steam's own favorite
  is left as it is. A value that is not known never stops the move; the result
  says that it was not carried over.
- **A copy in use keeps its mark.** A wallpaper that is not a favorite clears an
  old mark under its name, but not while a folder of that name is among the
  current wallpapers, or when that folder is not set or cannot be read. A stale heart takes one
  click to put right; a lost one is not noticed.
- **Copies made before there were hearts were marked once.** When Steam's list
  has been read whole and the reserve and `myprojects` have been walked, a copy
  whose folder name, or the id in its `project.json`, is in that list becomes a
  local favorite. The file records that it was done. The owner said yes to this.
- **One file, `data/favorites.sqlite`, for the window and the tray.** It holds the
  local values, Steam's list as last read whole, and the marks of items Steam no
  longer has, which Steam cannot store. The three are apart, because a Workshop
  folder and its copy usually have the same name. A file that cannot be read is
  reported, never replaced.
- **Steam is asked by a process of its own that ends in seconds**, for the window
  and the tray alike: the program itself, started as `--steam-favorites`. It is
  started for a click or a read, does a whole read alone, and ends when it is let go,
  when the one who asked is gone, or after three idle seconds.
- **"No favorites" is believed only when it was asked for.** An empty answer does not
  replace a list that has some, unless the owner pressed Refresh, and it neither makes
  nor uses up the one marking of the copies; nor does a heart clicked after it.

**Why.** Wallpaper Engine's favorite is Steam's Workshop favorite, and it has none
for a local wallpaper, while everything the Rotator draws is a local copy. Steam
cannot be asked about one item, and reading the whole list took about half a
minute for 5 700, so it is cached. *Everything local, imported once,* would work
offline, but the hearts would differ from Wallpaper Engine's after the first
click. *A Wallpaper Engine folder called Favorites* would hold local wallpapers
too, but its `config.json` can only be rewritten
[while it is closed](2026-09-19-rewrite-playlist-while-closed.md). Without the one
marking, the [batch's share](2026-12-23-batch-shares.md) of favorites would have
had almost nothing to draw: in one real library about 5 000 of 38 000 reserve
folders were copies of favorites. Marking them again would bring back hearts
removed since. SQLite, not JSON, because two processes write: each changes one
row, and neither overwrites the other's.

Steam counts a process as the running game from its first `SteamAPI_Init` until that
process ends. Its own `gameprocess_log` shows it: twelve `SteamAPI_Shutdown` calls
within one read did not end it. A tray that lives all day would have shown the owner as
playing Wallpaper Engine all day, gathered play time, and kept `steam_api64.dll` loaded,
so that an update of Wallpaper Engine could not replace it. Wallpaper Engine itself does
the same for its language (`wallpaperui.exe -op getsteamlanguage`). A start costs about
0.1 s.

**Consequences.** Steam shows Wallpaper Engine as running for the half minute of a read
and for a few seconds after a click. The window's older calls (subscribing, To reserve's
check, unsubscribing) are still made in the window, so Steam counts it until it is
closed. A click on a Workshop wallpaper's heart changes the owner's Steam
account and needs Steam running; a rotation never does. A copy and its original
are changed apart. Restoring the file from a backup is the only way to get lost
local hearts back. The walk is the Rotator page's, so old copies are marked once
that page has been open long enough to read the folders. See
[Rotator](../rotator.md#favorites), [Tracker](../tracker.md#favorites) and
[To reserve](../reserve.md#favorites).
