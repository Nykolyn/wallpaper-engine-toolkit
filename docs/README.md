# Wallpaper Engine Toolkit — documentation

Tools in one window, each solving a different part of the same problem:
keeping a large Wallpaper Engine library moving without doing it by hand.

Start with [Installing](installing.md), then [Getting started](getting-started.md)
for what the first run already knows.

## Getting around

The window is a fixed frame: a sidebar of pages on the left, the page's title
and its buttons across the top, and a status line along the bottom. The
sidebar lists the pages in the order of **the loop** — rotate, watch the
playlist run down, review what is new — then **Tools** (Widget and Tray), **Utilities**
(Cleaner, Creator, To reserve and Restore), and Settings at the foot. **Ctrl+1 … Ctrl+9**
keep their existing destinations; **Ctrl+0** opens To reserve; Restore has no shortcut.

The sidebar is live: each page says what it is doing without being opened —
the Rotator's progress while it runs (`41%`) or `ready · run 39` when it is
not, the leading monitor's count (`4/201`), `idle` or `working` — and under it
**Next in the loop** says what comes next (`197 left on Monitor1 — rotate
again ≈21 Sep`). The status line says what is running from any page, with
**Show** to go to it, and how the last job ended — cleanly in green, with
problems in amber — until you have looked at its page. Below 1 200 px wide the
sidebar folds into a rail of icons; their names are in the tool tips.

![The Overview](images/overview.png)

By keyboard: **Tab** goes down the sidebar, then the page's buttons and the
page itself in reading order, then the status line; **Ctrl+F** jumps to the
page's filter (Tracker, Rotator, Review); **Enter** answers a question and
**Esc** cancels it — except one that deletes, where Enter cancels too. With
Windows' animation effects off, nothing in the window moves: spinners stand
still beside the word "working".

## The pages

| Page | What it is for | Reach for it when |
|---|---|---|
| [Overview](overview.md) | The loop at a glance: the reserve, what is in rotation, the playlist's count and what is new since the last review; what each tool is doing; recent activity; the monitors and the newest log lines. | You open the window. |
| [Rotator](rotator.md) | Moves a batch of wallpapers at a time between a reserve and `myprojects`, each once per cycle or as often as its Multiplier says, and rebuilds the playlist. Shows how far the cycle is, and can start it over. Each batch keeps a share for your favorites and for those with a Multiplier. | Your library is far larger than one playlist, and you cycle through it. |
| [Tracker](tracker.md) | Reports how far Wallpaper Engine has got through the active playlist, and shows and changes which wallpapers are favorites. | You want to know when the playlist is finished, so the next rotation is due. |
| [Review](review.md) | Groups the week's new wallpapers by author, and says what each has published since you last looked. | You triage new wallpapers weekly and care who made them. |
| [Cleaner](cleaner.md) | Finds downloaded Workshop wallpapers whose Steam records are unavailable, with a count beside the menu entry; and subscribed wallpapers in no playlist. | You want to inspect them, keep them in the reserve or unsubscribe and recycle them — or drop the new wallpapers you did not keep. |
| [Creator](creator.md) | Turns video clips into Wallpaper Engine projects, **no preview needed** — it renders one from the video. | You have a folder of clips and want them usable as wallpapers now. |
| [To reserve](reserve.md) | Lists active, downloaded subscriptions missing from the reserve and copies all or selected wallpapers. | You want to keep copies without changing subscriptions. |
| [Restore](restore.md) | Puts back a playlist pass Wallpaper Engine threw away, by button or automatically per monitor. | Wallpaper Engine started a half-shown playlist over. |
| [Widget](widget.md) | Playlist progress, countdowns and the favorite's heart on the desktop, compact or for all monitors. | You want the count visible with the main window closed. |
| [Tray](tray.md) | Rectangle colors and independent wallpaper/playlist progress. | You want to customize the tray icon. |
| [Settings](settings.md) | The folders, Wallpaper Engine's settings file, counting in the background, the Steam key, and the selfcheck. | Setting up, or when a folder moves. |

## Everything else

| Page | Covers |
|---|---|
| [Installing](installing.md) | The installer: what it does, your data through updates and uninstalls, coming from an earlier copy. |
| [Getting started](getting-started.md) | First run, running from source, what needs setting up before which page works. |
| [Configuration](configuration.md) | Every setting, every file written, where each one lives, and what to back up. |
| [Gallery](gallery.md) | The wall of previews the Review page opens: what the badges mean, and subscribing. |
| [Authors database](authors-database.md) | The file behind Review — what is in it, its backups, and restoring one. |
| [Building](building.md) | Producing a standalone `.exe`, and the installer. |
| [Development](development.md) | Architecture, the frame and its pages, the test suite, and the look and feel: tokens, type, icons, motion, the kit preview, snapshots. |
| [Troubleshooting](troubleshooting.md) | What each failure looks like and which file answers it. |
| [Decisions](decisions/README.md) | Every decision that shapes the project, with the reason — the source of truth when code and docs disagree. |

This folder is an [Obsidian](https://obsidian.md) vault: open `docs/` as a
vault to browse the pages and decisions with backlinks and graph view. It is
the project's source of truth for what the Toolkit does and why; a change to
either is written here in the same pull request.

## What this does not do

Rotation writes to Wallpaper Engine — see
[the Rotator](rotator.md#wallpaper-engines-playlist). The Tracker reads
`config.json` and the files in `bin/`; it never changes them, except that the
tray removes a `playliststatetime.bin` saved before this boot (see
[the Tracker](tracker.md)). Rotation moves
*your* folders between *your* directories. Three actions change something outside the machine,
in your Steam account, and each is a deliberate click: subscribing to a workshop
item in the [gallery](gallery.md#subscribing); unsubscribing, which
[Cleaner](cleaner.md) and **Delete** on a Workshop wallpaper do after asking; and
the heart of a Workshop wallpaper, which changes
[your favorite in Steam](tracker.md#favorites).
