---
date: 2026-12-20
status: accepted
source: "owner, in chat"
tags: [engine, tracker]
---

# Saved timers from before the boot are removed at logon

**Decision.** When the tray starts, it removes Wallpaper Engine's
`bin/playliststatetime.bin` if the file was last written before Windows booted.
This runs on the tracker feed's worker, not the GUI thread. A file written since
the boot is left alone.

**Why.** Wallpaper Engine reads the file as it starts and carries each
playlist timer on by the time since it was saved. Measured on 2.9.0: a timer
saved at 399 s came back 61 s later at 460 s, and one at 556 s went straight to
the next wallpaper with 17 s run. A Windows shutdown ends Wallpaper Engine
without writing the file, so after a reboot it reads the file from the last
clean quit, usually the Rotator's restart. On 2026-12-20 that file was 18 hours
old, and the first wallpapers changed after a minute or two instead of the
playlist's ten. With no file, both timers started at 0. Saving the file at
shutdown would not help, because the gap until the next start would still be
added. A Rotator or Restore restart writes the file seconds before the start
and needs it, which is why the file's age is compared with the boot.

**Consequences.** `wallpaper_timer.drop_stale_saved_timer` and
`TrackerFeed.noted`, which logs the removal to `tracker.log`. If Wallpaper
Engine starts before the tray at logon, it has already read the old file and
that start still runs short. Quitting Wallpaper Engine from its own tray and
starting it again without a reboot keeps its own carry-on behaviour. See
[Tracker](../tracker.md).
