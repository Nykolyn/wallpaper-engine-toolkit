# Wallpaper Engine Toolkit

A Windows desktop application for people whose Wallpaper Engine library has
outgrown Wallpaper Engine: tens of thousands of wallpapers, a reserve that has
to be cycled through `myprojects`, clips waiting to become wallpapers, and a
weekly pile of new items whose authors are the part actually worth tracking.

Tools in one window, in the order of the loop they make — rotate, watch
the playlist run down, review what is new — with a sidebar that says what each
is doing, a status line for whatever is running, and one Settings page for
what is set once.

![The Overview, in made-up data: the reserve, the rotation, the playlist and
what is new; the loop's three tools with a run under way; recent activity; the
monitors and the newest log lines](docs/images/overview.png)

| Page | What it does |
|---|---|
| **[Rotator](docs/rotator.md)** | Moves a batch of wallpapers at a time between a reserve and `myprojects`, each once per cycle or as often as its Multiplier says, and rebuilds Wallpaper Engine's playlist. Shows how far the cycle is, and can start it over. Each batch keeps a share for your favorites and for those with a Multiplier. |
| **[Tracker](docs/tracker.md)** | Reports how far Wallpaper Engine has got through the active playlist — `112/208` — and lets you change a wallpaper's Multiplier and see how many times the Rotator can still draw it. A heart shows and changes each wallpaper's favorite: Steam's own for a Workshop wallpaper, the Toolkit's for a local copy. |
| **[Review](docs/review.md)** | Groups the week's new wallpapers by author, says what each has published since you last looked, and opens a gallery to subscribe from. |
| **[Creator](docs/creator.md)** | Turns video clips into Wallpaper Engine projects, rendering each preview from the video itself. |
| **[Cleaner](docs/cleaner.md)** | Finds downloaded Workshop wallpapers whose Steam records are unavailable; opens their folders, recycles them or keeps verified copies in the reserve. |
| **[To reserve](docs/reserve.md)** | Copies subscribed wallpapers missing from both the reserve and current wallpapers folder, with selection, author names, sizes and progress. |
| **[Widget](docs/widget.md)** | Customizable desktop widgets for each monitor, with the countdown, playlist progress, current wallpaper details and its favorite's heart. |
| **[Settings](docs/settings.md)** | The folders, Wallpaper Engine's settings file, counting in the background, the Steam key. |

**[Full documentation →](docs/)**

A wallpaper's **Multiplier** says how many times it may be drawn in one cycle. It is
1 unless you change it, in the Rotator or the Tracker, and it replaces the physical
copies once used for that. A new cycle begins when every wallpaper has been shown, or
when you start one. Consolidating existing physical copies is a separate, one-time
manual operation; the application does not provide a migration tool.

## Install

Download **`WallpaperEngineToolkit-Setup-X.Y.Z.exe`** from the latest
[release](https://github.com/Nykolyn/wallpaper-engine-toolkit/releases/latest)
and run it. No Python, no administrator rights; it installs for your account,
puts **Toolkit** in the Start menu, and can start the tray tracker with
Windows. Check, download and install new versions from **Settings > Updates**.
The program checks at startup and asks before installing — your
data is kept, and copied aside first. **[Installing →](docs/installing.md)**

The tray tracker lives in the notification area, without a window; clicking
it opens the main window on the Tracker page.

### From source

```
git clone https://github.com/Nykolyn/wallpaper-engine-toolkit.git
cd wallpaper-engine-toolkit
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run_app.py
```

…or double-click `run.cmd`; `run_app.py --tracker` is the tray tracker. To
build the `.exe` and the installer yourself, see
**[Building](docs/building.md)**.

**[Getting started →](docs/getting-started.md)**

## Requirements

- **Windows.** Several features call Windows directly: DPAPI for the stored
  Steam key, Task Scheduler for autostart, and a read-only process-memory probe
  behind the Tracker's countdown.
- **Nothing else** with the installer; **Python 3.11+** to run from source.
- **Wallpaper Engine** via Steam. Steam's registry entry and
  `libraryfolders.vdf` are read to locate it, so folder settings arrive already
  filled in.
- **Optionally, a Steam Web API key** — for the Review page, which works
  without one but sees less. Its authors database is a local file made on first
  use; there is nothing to install or host.

## What it will not do

Rotation writes to Wallpaper Engine, and says so first. A
rotation rebuilding its playlist closes it, rewrites that playlist in `config.json` and the pass in
`bin/playliststate.bin`, and starts it again — with both files copied aside
beforehand, and a checkbox to turn it off. The Tracker reads
`config.json` and the two state files in `bin/`, and its memory probe is opened
read-only. Rotation moves your folders between your own directories. Three
actions change something outside the machine, in your Steam account, and each is
a deliberate click: subscribing to a workshop item, unsubscribing from one, and
the heart of a Workshop wallpaper, which changes your favorite in Steam.

Nothing writes to the authors database without showing you the change first,
as a line of English, and backing the whole database up after.

## Design

The three original tools were each written against a different GUI toolkit
(tkinter, CustomTkinter, PySide6). This project unifies the **interface** onto
PySide6/Qt with the *Fusion* style, and leaves the **implementations alone** —
each original engine is reused as-is, with the GUI layer re-hosting it behind Qt
widgets.

Most of what is unusual in the codebase is unusual because a simpler version was
tried and measured worse. Those measurements are in the comments and in
[`docs/`](docs/), because they are the reason the code looks the way it does:

- Why the playlist probe sweeps every item instead of stopping at the first
  locked one — [Tracker](docs/tracker.md#where-the-numbers-come-from)
- Why access times are grouped by rate before being believed —
  [Tracker](docs/tracker.md#time-nobody-was-watching)
- Why reading another process 64 KB at a time matters —
  [Tracker](docs/tracker.md#the-countdown-ring)
- Why a signed-out workshop listing is not the listing —
  [Review](docs/review.md#what-a-steam-web-api-key-is-for)
- Why the authors database is a SQLite file and not JSON —
  [Authors database](docs/authors-database.md#where-it-is)
- Why only eight previews animate at once —
  [Gallery](docs/gallery.md#it-animates-but-not-thirty-at-once)
- Why a vanity name is not an identity —
  [Authors database](docs/authors-database.md#why-an-author-can-have-two-keys)

**[Architecture and tests →](docs/development.md)**

## Tests

There is no test framework. Each file is a script that runs its own checks and
exits non-zero if any fail:

```
.venv\Scripts\python.exe tests\test_tracker.py
```

Most need PySide6, because they build real widgets. None need Wallpaper Engine,
windows on screen, or a network — the parts that do are behind an opt-in
`--live` flag.

## Contributing

Source changes go through a pull request and the **CI** checks. Publish merged
changes with **Actions → Release → Run workflow** on `main`; it prepares the
patch version and changelog automatically. See **[CONTRIBUTING.md](CONTRIBUTING.md)**.

## Licence

[MIT](LICENSE).

Wallpaper Engine is a product of Kristjan Skutta / Wallpaper Engine Team. This
project is not affiliated with, endorsed by, or connected to it or to Valve.
