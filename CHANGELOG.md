# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [4.13.0] - 2026-12-28

### Added

- **The Rotator shows how far through your library it is.** **This cycle**, at the top
  of the page, says how many wallpapers have been shown of all and at least how many
  more runs it takes, and counts ordinary wallpapers, those with a Multiplier and
  favorites apart. In Reserve and Current every wallpaper is marked *Not shown*, *Partly* or
  *Used up* beside how many times it is left, and the counts over the table show only
  the ones in that state. This replaces the **New** mark.
- **You can start any of it over.** **Reset…** resets the ordinary wallpapers, those with
  a Multiplier, or both, which begins a new cycle; it shows what changes before you
  agree. A button in a wallpaper's row, or Ctrl+R, resets that one alone. No folder
  moves, and Multipliers, favorites and the run history stay.
- **The page says when the next run is not an ordinary one**: the last of the cycle and
  how many wallpapers it brings, a short one, or the first of a new cycle. **New cycle
  instead…** beside it is there if you would rather have a full batch. The question
  before the run says the same.

### Changed

- **What has not been shown comes first.** The shares of a batch kept for favorites and
  for wallpapers with a Multiplier take the ones not shown in this cycle before any
  other, then any of the others with equal chances. Once all favorites have been shown,
  their share goes on bringing favorites back, also used-up ones.
- **A cycle ends when every wallpaper has been shown**, not when every Multiplier has
  run out. A few wallpapers with a very large Multiplier could keep it open for hundreds
  of runs of almost nothing. A folder that cannot be moved no longer holds it open
  either.
- **Overview and the tray's "Playlist finished" say how many wallpapers are not shown
  yet** in this cycle, and how many the next run brings.
- **The Rotator's Next run takes less room.** The two folders share a line, with the whole
  path in the tool tip, and the run's steps are short, with the details in theirs.
- **The desktop widget is calm again.** Its glass is plain and dark for every wallpaper
  and nothing in it moves; only the heart, full or hollow, says whether the wallpaper
  is a favorite, and it alone is animated when you change it.

### Fixed

- **The numbers in Split of the batch are visible again.** In 4.12.0 the two fields
  beside Favorites and With a Multiplier looked empty, though they held their numbers.

## [4.12.0] - 2026-12-23

### Added

- **Favorites.** Every wallpaper in the Rotator's Reserve and Current and in the
  Tracker's playlist has a heart, and a favorite's row is lit. A click on the
  heart, or Ctrl+D, changes it: in Steam for a Workshop wallpaper, where
  Wallpaper Engine shows the same favorites, and in the Toolkit's own file for a
  local copy. **Favorites** beside the filter shows only them, the small heart
  in the title sorts by them, and a change Steam refuses goes back and says why.
  Cleaner and To reserve have the hearts too. Copies you made earlier of your
  Steam favorites get their heart once, when Steam's list has been read and the
  Rotator has read your folders.
- **The desktop widget is lit, and its light moves.** A favorite's glass runs from
  coral through rose to plum with a full heart, any other wallpaper's from teal-blue
  through indigo to lilac with a hollow one, in both designs and in Expanded. While
  the wallpaper plays, soft bands of these colours travel slowly the way progress
  does; paused, finished or without a timer the light comes to rest and dims. With
  Windows' animations off it stands still. A click on the widget's heart, Space, or
  the third item of its right-click menu changes the favorite, and the menu is now
  for the monitor whose row was clicked.
- **A wallpaper keeps its favorite when it moves to the reserve.** The copy To
  reserve makes, and the wallpaper Cleaner's **Move to reserve** moves, is a
  favorite if the Workshop one was. Steam's favorites are not changed. One whose
  favorite could not be read or written is moved all the same, and the result says so.
- **A rotation brings a share of favorites and of wallpapers with a
  Multiplier.** At least 10 % of each batch is drawn from favorites with quota
  and 10 % from wallpapers with a Multiplier above 1. **Split of the batch**, in
  Next run and in the question before a run, changes both: drag an edge of the
  bar, or type a percentage or a number; 0 reserves nothing. A change is kept for
  the runs that follow. A shortage is filled by the ordinary draw and said there
  and in the run's log.
- **Start rotation stays in view** in a short window: what a run does scrolls
  above it.

## [4.11.9] - 2026-12-20

### Fixed

- **The first wallpaper after Wallpaper Engine starts runs its full delay.**
  Wallpaper Engine carries each playlist timer on from `playliststatetime.bin`
  by the time since it was saved, but a Windows shutdown never saves it, so
  after a restart of the computer it used the file from the last clean quit,
  hours old, and the first wallpaper changed after a minute or two instead of
  ten. The tray now removes that file when it starts if it predates the boot;
  a Rotator run or a Restore still carries its timers through.

## [4.11.8] - 2026-12-11

### Fixed

- **The countdown and the Tracker work with Wallpaper Engine 2.9.** Its update
  changed the layout of `playliststate.bin` (now `PLPV0008`) and of the
  playlist timer in its memory, so the toolkit could read neither: the
  countdown fell back to an estimate and the Tracker stopped following
  changes. Both layouts are now read, the 2.8 one and the 2.9 one.
- **Restore works for the Rotator's monitor again.** A Rotator run rewrites the
  playlist a few seconds after the pass it starts is dated, and that rewrite
  was taken for a rebuild in the middle of the pass, so every reset there was
  refused as "The Rotator rebuilt this playlist". A rewrite within two minutes
  of the pass's start is now taken for the one that began it.

## [4.11.7] - 2026-12-01

### Fixed

- **Cleaner unsubscribes from the whole selection, however large.** Steam
  keeps only about 100 unsubscription requests pending and forgets the rest,
  so selections over 100 always failed on the excess ("Steam still lists it as
  subscribed"). Cleaner now asks 50 at a time and asks once more for any that
  Steam kept.

## [4.11.6] - 2026-11-30

### Added

- **Settings → Deleting: Recycle Bin or permanently.** Delete on the Tracker,
  Rotator and Cleaner rows still sends a folder to the Recycle Bin by default;
  **Delete permanently** erases it instead. The question and the toast say
  which.

## [4.11.5] - 2026-11-30

### Fixed

- **Cleaner no longer fails on about half of a large selection** with "Steam
  still lists it as subscribed". Steam unsubscribes one wallpaper after
  another (~0.3–0.7 s each), and Cleaner stopped waiting after a few seconds
  plus 0.1 s a wallpaper; Steam finished the rest later. Cleaner now waits as
  long as Steam keeps unsubscribing, and gives up only after 5 s without
  progress.

## [4.11.4] - 2026-11-26

### Changed

- **Creator builds four wallpapers at once**, and renders each GIF preview in
  one ffmpeg pass instead of two (the same file, ~13% faster). A batch that
  took ~1.6 s a clip now takes about a third of that. **Pause** lets the
  wallpapers in progress finish.
- **Cleaner opens Steam once per selection**: every unsubscription is asked
  for first and awaited together, instead of opening Steam and waiting for each
  wallpaper in turn. Folders still go to the Recycle Bin.
- **Cleaner's Move to reserve renames instead of copying** when the reserve is
  on the Workshop folder's drive: no bytes are copied and nothing goes to the
  Recycle Bin. If Steam will not unsubscribe, the folder is put back. A reserve
  on another drive is copied and verified as before.

## [4.11.3] - 2026-11-25

### Added

- **Cleaner → Outside playlists**: a second Cleaner tab lists the subscribed
  wallpapers of a folder that are in no Wallpaper Engine playlist, and
  unsubscribes and recycles them. The folder starts at Review's source and
  your choice is remembered; playlists are read again right before
  unsubscribing, so a wallpaper just added to one is kept.

### Changed

- **The documentation is an Obsidian vault**: open `docs/` in Obsidian. A new
  `docs/decisions/` folder records every decision that shapes the project and
  why, and `CLAUDE.md` makes the vault the source of truth that each change
  keeps up to date.

### Changed

- **Put on screen** on a Tracker row acts on the click: the wallpaper changes at once,
  with no confirmation.

## [4.11.2] - 2026-11-19

### Added

- **Player controls** for Wallpaper Engine. The Tracker's leading monitor card
  has **Pause** (every monitor; Wallpaper Engine has no per-monitor pause) and
  **Next** (that monitor), the other cards have both in their ⋯ menu, the tray
  menu has **Pause all monitors** and **Next wallpaper**, and the widget has
  them on each expanded row and in its right-click menu.
- **Put on screen** on every row of the Tracker's playlist: shows that wallpaper
  now on the table's monitor, as a click in Wallpaper Engine does. The monitor
  keeps its playlist and its pass.

## [4.11.1] - 2026-11-15

### Fixed

- Widgets reliably restore at Windows logon when both **Start with Windows** and
  **Show widgets** are enabled, even if their startup request times out while
  the background tracker is still starting.

## [4.11.0] - 2026-11-08

### Added

- Restore page (Utilities): puts back a playlist pass Wallpaper Engine threw
  away — closes it, writes the rest of the pass as that monitor's queue, starts
  it again — by button, or automatically from the tray a minute after the reset
  (on by default for the Rotator's monitor). The Tracker now keeps the list of
  shown wallpapers when Wallpaper Engine starts a playlist over; older resets
  fall back to file access times.

## [4.10.4] - 2026-11-03

### Fixed

- The Tracker finish-time test uses a fixed snapshot time, avoiding intermittent
  CI and release failures when the wall clock crosses a minute during the check.
- Workflows are named **CI** for pull-request checks and **Release** for manual
  publication. Manual releases prepare the next patch version and dated changelog automatically,
  reuse that version on retry, and build and publish the same prepared commit.
- To reserve checks both the reserve and current wallpapers folder for existing
  Workshop IDs, including renamed folders, so wallpapers already in the current
  playlist are not copied into the reserve again.

## [4.10.3] - 2026-11-01

### Fixed

- Windows opened from the background tray have their disk and memory priorities
  restored immediately when their process is created. Previously they inherited
  the tracker's low priorities until after loading Qt and settings, which could
  delay a cold start while the disk was busy.

### Changed

- Releases are made by hand. A pull request writes its change up under
  `[Unreleased]` and leaves the version alone; merging runs no CI. A release
  pull request raises the version and dates the waiting entries, then a manual
  run of the `tests` workflow on `main` builds the installer and publishes the
  release, so several changes ship in one and CI runs far less.

## [4.10.2] - 2026-10-21

### Changed

- CI builds and checks the installer once on `main`, or on a manual workflow
  run, while pull requests retain the full Windows source checks. Superseded
  PR runs are cancelled, dependency versions are pinned for the pip cache,
  and job timeouts bound stuck runs. Temporary installer artifacts expire
  after one day; published release installers remain available.

## [4.10.1] - 2026-10-20

### Fixed

- The rear Rectangles lens fills from the left with a pearl tint as the
  playlist is viewed, like the front lens does for the wallpaper, instead of a
  slim vertical bar. The mock-up's thin strip was a 6 % fill.

## [4.10.0] - 2026-10-20

### Changed

- Desktop widgets are redrawn to match the Liquid Glass mock-ups: neutral smoke
  lenses with light rims, a top highlight and soft shadows; bold proportional
  countdown numerals; soft text shadows instead of black outlines; and a muted
  lilac elapsed fill. The rear Rectangles lens now shows playlist progress as a
  slim vertical bar that fills from the top. The expanded state dot sits beside
  its label, and keyboard focus follows the glass instead of drawing a box.

### Removed

- Native Windows Acrylic behind widgets. Windows blurred the whole window
  rectangle, which showed as a dark box around the lenses, and its window mask
  gave stepped corners. Widgets now paint their own glass with smooth edges and
  fully transparent surroundings at every display scaling.

## [4.9.1] - 2026-10-20

### Fixed

- Liquid Glass widgets now request native Windows Acrylic blur and use a
  transparent smoke overlay, reflective lens rims and highlights instead of
  an almost opaque painted surface. The native region follows overlapping
  rectangles, rings and the expanded panel. A readable painted fallback remains
  available when native composition is unsupported or rejected.

### Changed

- Widget colours and material transparency now use the fixed pearl-blue and
  lilac design palette. Removed colour and whole-window opacity controls from
  settings and the widget menu; legacy saved values no longer alter rendering.
  Design, view, size, monitor binding, placement and countdown behaviour remain
  available. Text outlines and header shading preserve bright-wallpaper contrast.

## [4.9.0] - 2026-10-20

### Changed

- Desktop widgets now use the Liquid Glass design: translucent overlapping
  lenses for Rectangles, a glass lens with two independent arcs for Rings,
  and a shared rounded Glass Panel in expanded mode. Larger monitor rows,
  subtle status dots and brighter metadata improve readability. New profiles
  use ice-blue and lavender accents; saved colours, opacity, monitor bindings,
  placement and countdown behaviour are preserved.

## [4.8.3] - 2026-10-20

### Fixed

- Reserve scanning and verified copying now accept compiled scene wallpapers
  whose `project.json` names a scene file stored in its matching `.pkg`, including
  renamed and nested scene files. Cleaner uses the same validation. Empty,
  missing, unrelated or out-of-folder payloads remain rejected.

## [4.8.2] - 2026-10-20

### Changed

- Removed the 16 MiB/s speed limit from reserve copies, including Cleaner.
  Background worker priority, coalesced progress updates, reused step widgets
  and paused previews remain in place.

## [4.8.1] - 2026-10-20

### Fixed

- Long reserve copies now run at background CPU, disk and memory priority, with
  a 16 MiB/s copy limit and cancellable waits, to reduce contention with games.
- Reserve progress keeps only the latest update and displays it at most five
  times a second. Unchanged step lists reuse their widgets instead of repeatedly
  rebuilding hidden pages, and animated table previews pause during the operation.
- Windows thread-priority calls use full-width handles and restore priority
  correctly across nested scan/copy operations, cancellation and errors.

## [4.8.0] - 2026-10-19

### Added

- To reserve, under Utilities: list active, fully downloaded Workshop wallpapers
  missing from the reserve, regardless of Wallpaper Engine folders. Copy all,
  selected or individual wallpapers with previews, authors, sizes, byte progress
  and a Stop button. Originals and subscriptions stay in place; incomplete
  projects are excluded and existing reserve copies are matched by Workshop ID.
- Shared verified reserve copying stages output outside the reserve and publishes
  only complete copies. Failed rows remain available for retry; Rotator and
  Cleaner wait while a reserve copy is running. Existing Ctrl+1…9 shortcuts are
  preserved; Ctrl+0 opens To reserve.

## [4.7.1] - 2026-10-19

### Fixed

- Review settings closes with Cancel, Save, Escape and the window close action
  again. Its background Steam-key reply handler no longer hides the dialog's
  completion method, which previously raised an exception before closing.

## [4.7.0] - 2026-10-18

### Added

- The Tracker's playlist can be shown as a Grid of preview cards — preview,
  title and state — beside the Table. The switch is at the right of the
  table's bar, and the last view chosen is remembered.
- Settings has an Appearance panel, with the first of its options: the size of
  the wallpaper previews in the tables and the Tracker's grid (120 to 300 px).
  A new size is applied at once, in every page.

### Changed

- Table previews are 250 × 250 by default, up from 200 × 200.
- The window remembers its height and whether it was maximised, not just its
  width, and opens the same way. The size is saved as soon as you stop
  resizing, so an update, which closes the window from outside, no longer
  brings it back at its first-start width.

## [4.6.0] - 2026-10-18

### Added

- Review galleries can filter wallpaper types with All (the default), Video,
  Scene and Other in both Grid and List. Switching types clears the selection
  and returns to page one; Subscribe page uses only the filtered wallpapers.
  The authors list, scan and visit dates are unaffected.

## [4.5.1] - 2026-10-18

### Fixed

- Review no longer hides authors or their available works because removed
  wallpapers left shader-cache directories behind. Scanning and subscription
  watching now require a downloaded project, while subscriptions accepted in
  the window still count before their files arrive.

## [4.5.0] - 2026-10-17

### Added

- Desktop widgets default to the tray's overlapping rectangles: the rear outline
  shows playlist progress and its percentage, and the front fills as wallpaper
  time passes with a numeric countdown. Countdown text stays readable across
  filled and empty areas, including custom colors.
- Choose Rectangles or the existing Rings design in Widget settings or its
  context menu, independently for each widget and in either view.

## [4.4.1] - 2026-10-15

### Fixed

- Separate tray progress fills the visible rectangle width, accounting for the
  front border. A quarter of the wallpaper interval is now a quarter of the
  visible front rectangle, within one display pixel at every supported size.
- The initial unknown-state badge uses a vector question mark, avoiding cold
  Windows font discovery that could block widget startup requests.
- The tray refreshes at actual rectangle pixel boundaries for every DPI size,
  including changes the old shared progress cache skipped.

## [4.4.0] - 2026-10-15

### Added

- Tools sidebar group with Widget and Tray settings, before Utilities.
- Tray rectangle colors, live preview and separate wallpaper/playlist progress
  in either rectangle; the original combined fill remains the default.

## [4.3.1] - 2026-10-15

### Fixed

- Switching from Expanded back to Compact immediately restores a circular
  widget at its selected size, without an oval background left by the expanded header.

### Changed

- Compact widgets omit the state text beneath the remaining count. The status
  stays available in the tooltip and accessibility description; Expanded keeps its label.

## [4.3.0] - 2026-10-15

### Added

- Each monitor can have its own widget, with independent visibility, position,
  size, opacity, ring colours and movement lock. A single widget can still
  follow the tray's selected monitor or a chosen monitor.
- Widgets support **On desktop** (the default), **Normal** and **Always on top**.
  Right-click and keyboard menus expose their settings, and the tray offers
  show/hide and a shortcut to Utilities > Widget.

### Changed

- Compact widgets are circular: the outer ring drains towards the next
  wallpaper change and the inner ring drains as the playlist is shown.
- Expanded widgets use smaller rows and include the current wallpaper's name
  and file size, loaded in the background without previews.

## [4.2.0] - 2026-10-14

### Added

- A desktop widget shows the tray's selected monitor in compact mode, or all
  monitors in expanded mode: monitor and playlist names, playlist progress,
  a numeric countdown and a ring that empties as the next change approaches.
  It shares the tray's running, paused, unknown and finished states, without previews.
- Utilities > Widget controls visibility, compact/expanded mode and a separate
  Windows startup switch. The widget keeps working with the main window closed;
  its position is remembered relative to its screen and stays reachable after
  changes to monitor resolution, scaling or connections.

### Fixed

- Updating or uninstalling while the widget is opening waits for its process
  to finish starting or stop, so it cannot survive the installer's quit request.
  A quit received before the tracker's event loop starts is preserved.
- Widget startup waits for the background tracker to finish initializing,
  including simultaneous launches that find another tracker already running.

## [4.1.4] - 2026-10-14

### Fixed

- In-app updates open the window only after the data backup succeeds. A failed
  backup leaves both the window and tracker stopped, including during startup.
- Installer validation waits for the uninstaller's final file deletion before
  reinstalling, and checks that the reinstalled uninstaller works too.
- Source runs check update eligibility without probing an installed copy on
  the GUI thread.

### Changed

- GitHub Actions use current stable actions with the recommended Node 24 LTS
  runtime instead of deprecated Node 20 actions.

## [4.1.3] - 2026-10-13

### Fixed

- Select controls keep the same size, font and padding while focused, open
  and after selection, including table editors. Focus and hover borders and
  the opening chevron ease over 140 ms, respecting reduced motion.
- Select popups close before reporting a choice. Enter and Space open them,
  typing finds an option, and Tab/Shift+Tab moves focus after closing.

## [4.1.2] - 2026-10-13

### Fixed

- Table select editors show one value and one arrow while editing; the
  underlying cell no longer shows through the translucent control.

## [4.1.1] - 2026-10-13

### Fixed

- Hide the Cleaner sidebar badge when no unavailable wallpapers remain.

## [4.1.0] - 2026-10-12

### Added

- Cleaner supports row checkboxes, selecting all visible rows and batch deletion
  or verified moves to reserve with one confirmation. Failed rows remain for retry.
- The window opens 500 px wider on first launch and remembers its last normal
  width on close, limited to the available screen space.

### Fixed

- Table select editors stay centred at control height instead of stretching
  across tall wallpaper rows.
- The leading Tracker monitor preview is now 200 × 200, half its previous size.

## [4.0.2] - 2026-10-12

### Fixed

- **Install and restart updates in the background** without a setup wizard
  or installation progress window. Toolkit closes and reopens after the
  update; data backups and visible failure messages are preserved. Copies
  older than this version still show progress once while updating to it.

## [4.0.1] - 2026-10-12

### Removed

- Remove the in-app copy migration, its Rotator action, recovery workers and quota-edit locks. Copy consolidation is a one-time manual operation outside the application; multiplier editing and rotation quotas are preserved.

## [4.0.0] - 2026-10-12

### Changed

- Replace physical wallpaper copies with persistent multipliers and remaining quotas. Rotation selects distinct wallpapers by remaining quota, drains smaller final batches, and refills only after every quota is exhausted.
- Tracker and Rotator include an editable Multiplier select and a read-only Remaining column. Raising a multiplier immediately adds future appearances without changing the active playlist.

### Added

- Content-verified copy migration with a reviewable plan, playlist path repair, interrupted-operation recovery, and rollback. Existing history is preserved; active wallpapers consume one appearance in the new cycle.

### Removed

- Copier, its settings and Send to Copier actions. Cleaner retains its verified copy protections.

## [3.23.2] - 2026-10-11

### Fixed

- Updating a slow-starting tracker retries the quit request until its socket
  is ready, within the existing shutdown timeout. Delivered requests are not
  repeated to busy windows.
- Concurrent window and tracker launches no longer overwrite each other's
  `tracker.log` lines, including the shutdown trace checked by installer CI.
  The log still retains its last 300 lines.

## [3.23.1] - 2026-10-11

### Fixed

- Review author lists now show cached Steam profile avatars.
- Horizontal scrolling moves table contents and column headings together.
- Monitor previews are square, 400 × 400 for the leading Tracker monitor and
  100 × 100 for summaries, and play GIFs while visible with motion enabled.
- Background page updates no longer reveal inactive header buttons over
  Overview's actions when switching quickly from Rotator.

## [3.23.0] - 2026-10-11

### Added

- **Update from Settings > Updates**: check for stable releases at startup or
  on demand, read release notes, download with progress, cancel and retry.
  Install and restart asks first and waits for active tasks to finish before
  setup closes the window and tray. Source runs and standalone builds can
  check releases but do not replace another installed copy.

### Security

- Downloaded installers must match the exact release asset, size and SHA-256
  from GitHub. Their contents are checked again immediately before execution.

### Fixed

- In-app setup opens Toolkit again after success and reports data-backup
  failures with an error exit code. Downloaded installers are excluded from
  backups of user data. Automatic rollback is deferred.

## [3.22.0] - 2026-10-11

### Added

- Tags and Age columns in Tracker, Rotator's Reserve and Current, Review's
  wallpaper list, Cleaner and Creator's source table.
- Creator offers Wallpaper Engine's Everyone, Questionable and Mature age
  ratings for the batch or an individual file. The batch starts unset and
  remembers the last choice. Unrated files show Needs age and can be filtered;
  selected ratings are written to `project.json` as `contentrating`.

## [3.21.0] - 2026-10-11

### Added

- **Cleaner** lists downloaded Workshop wallpapers whose Steam records are
  unavailable. It checks the library in the background at startup, reuses
  cached batched Steam answers for up to a day, and shows the unprocessed
  count in the Utilities sidebar. Filter by Wallpaper Engine folder or view
  everything; the table shows previews, titles, authors when known, types,
  folder sizes and folder creation dates. Click a row to open it in Explorer.
- Cleaner can unsubscribe and send a wallpaper to the Recycle Bin, or keep
  a verified copy in the Rotator's reserve before unsubscribing and recycling
  its Workshop source. Both actions ask first; existing reserve folders are
  never overwritten. Network failures are reported without flagging healthy
  wallpapers as unavailable.

### Changed

- The Utilities section starts with Cleaner. Keyboard shortcuts now run from
  Ctrl+1 through Ctrl+8, with Settings last.

## [3.20.0] - 2026-10-10

### Added

- **Review shows how many wallpapers the selected source will scan**, beside
  the page title. The count updates when Review opens or its settings change,
  includes only wallpapers still present, and counts shared folder entries
  once. Reading the count runs in the background, without asking Steam.

### Changed

- CI test logs now flush each check immediately and report process exit
  codes and Python fault traces, so a GUI crash does not leave an empty log.

## [3.19.1] - 2026-10-10

### Fixed

- **The installer no longer misses a copy that is still starting.** A window
  or tray tracker takes its "running" mark a few seconds after it starts, and
  hears the request to quit only from then on. An uninstall or update in those
  seconds — right after an update had started the tracker again — saw nothing
  running, went ahead, and could not remove the tracker's program file, which
  it was still running from. The installer now waits for a starting copy to
  come up, then asks it to quit as usual.
- **A copy installed where only an administrator can write — under Program
  Files, with the installer run as administrator — is told so up front.** An
  update or uninstall run without administrator rights now says at once that it
  needs them, and changes nothing, instead of closing Toolkit and then failing
  on the files. Choosing such a folder without those rights is caught on the
  folder page.

## [3.19.0] - 2026-10-10

### Added

- **An installer.** Every release now carries
  `WallpaperEngineToolkit-Setup-X.Y.Z.exe`: download it, run it, done — no
  Python, no clone, no build. It installs for your Windows account only, into
  `%LOCALAPPDATA%\Programs\WallpaperEngineToolkit`, and asks for no
  administrator rights. It puts Toolkit in the Start menu, can start the tray
  tracker with Windows, and has an uninstaller in Settings > Apps. Its wizard
  speaks English, Russian and Ukrainian. See [Installing](docs/installing.md).
- **Your data is kept through every update, and copied aside before one.**
  The installer never deletes, moves or overwrites the data folder. Before an
  update's new version does anything else, the data is copied into
  `update_backup\` in the data folder, every file checked against its
  original; the newest five copies are kept, older ones go to the Recycle Bin.
  Uninstalling leaves the data where it is, and installing again picks it up.
- **An earlier copy's data comes along.** On a first install the installer
  asks for the folder of a copy you ran before — a git clone run from source,
  or a build from before 3.0.0, which keep their data beside themselves — and
  fills it in from that copy's autostart entry when it has one. The data is
  copied in and checked; the original is not touched.
- **Updating no longer means quitting Toolkit first.** The installer asks the
  running window and tray tracker to quit, and waits. A window in the middle
  of a run, a scan or a question does not quit; it comes forward, and the
  installer asks you to finish and close it. Nothing is ended by force.
- New command-line options, for the installer: `--quit`, `--adopt-data
  <folder>`, `--backup-data`, `--autostart release` (removes autostart only if
  it starts this copy), and `--report <file>`.
- `build.cmd installer` makes the installer too, with Inno Setup 6.3 or later.
  CI makes it on every pull request, then installs it on a fresh Windows from
  an earlier copy, updates it over a running copy, uninstalls it and installs
  it again, checking the data at every step.

### Changed

- **The Start-menu entry stays with the installed copy.** A build run from
  somewhere else, `dist\` for one, no longer points it at itself while an
  installed copy exists.
- `build.cmd` now refuses to start only while the copy in `dist\` runs, not
  while an installed copy does, and waits for no key press on CI.

## [3.18.4] - 2026-10-09

### Fixed

- **A rotation made with Wallpaper Engine closed no longer counts a wallpaper
  nobody saw.** The rotation deals the new pass's first wallpaper into
  Wallpaper Engine's record, and the Tracker counted it at once, while
  Wallpaper Engine was still closed — dated by its file's last access, a year
  and a half earlier, so its row said it had been shown for 540 days. Started
  later, Wallpaper Engine moved on to another within seconds, as it does on
  every start after a while closed, and that one came up as the second.
  Nothing is on screen while Wallpaper Engine is closed now: the dealt
  wallpaper waits, and counts from the start if Wallpaper Engine keeps it for
  a minute; if it moves on, the first wallpaper is the one it moved on to. The
  one passed over was never shown and is out of Wallpaper Engine's pass, so it
  is held out of the count and the queue: the pass still runs to its end, and
  the card says why it is one shorter. A wallpaper a rotation moved in is also
  never dated from a file time older than the rotation.

## [3.18.3] - 2026-10-09

### Fixed

- **The Tracker's playlist stays in one piece to its end.** Each wallpaper
  shown moves the Queue's header a row down, and the row it left kept a
  header's height: Qt keeps its rows' sizes when a list is read again with as
  many rows as before. The rows were then painted taller than Qt had them, so
  under the first such row everything was drawn off its place, more so with
  every wallpaper shown: rows overlapped, flickered as previews played, and
  near the end of a pass the last few queued ones could not be seen or clicked.
  A row that stops being a header is made a full row again, in every table
  with groups.

## [3.18.2] - 2026-10-04

### Fixed

- **The tray icon is full only when the next wallpaper is due.** On a
  10-minute delay it looked full with a minute and a half still to go: the
  fill's scale ran on to the outside of the front frame's edge, which is drawn
  over the fill, so its last pixels could never be seen, and a step was shown
  once it was half reached. The scale now ends where the fill can be seen to
  end, a step shows only once it is reached, and the frames are filled whole
  only the moment the fill is 100 %.
- **The tray icon no longer flicks to paused while the wallpaper plays.** A
  timer read out of Wallpaper Engine was judged paused whenever one read
  matched the one a second before, and Wallpaper Engine does not move its
  number on every second of ours, so the icon went grey with a pause badge
  about every third second. It is now paused only when the timer has not moved
  for five seconds.

## [3.18.1] - 2026-10-04

### Fixed

- **The tray icon is as big as the tray's other icons.** The mark kept the
  margins it has on the Branding page's tile, so it filled about two thirds of
  the square and looked small next to Steam's. It now spans the icon's width,
  centred top to bottom, and its badge grows with it. The fill moves a pixel
  at a time: 16 steps at 16 px.

## [3.18.0] - 2026-10-04

### Changed

- **The tray icon is the app's mark, filling with colour as the next wallpaper
  nears.** The ring with a number gave way to the two frames of the mark,
  which fill from left to right, from the back frame's left edge to the front
  frame's right edge: empty just after a change, both frames filled whole
  (100 %) the moment the next one is due. Paused freezes the fill in grey with
  a pause badge, unknown is the muted mark with an amber "?", and a finished
  playlist turns both frames green with a tick. The fill's edge sits on whole
  pixels, and the icon is redrawn only when it moves one. The colours are the
  same on a light and a dark taskbar, so the tray no longer watches Windows'
  theme.
- **The tray's tooltip starts each monitor's line with its playlist's share**:
  `▸ 55% · Monitor1 · 81 of 192 shown · next in 4:29`, and `100% · … · 192 of
  192 shown · finished` once it is done, since the icon no longer shows it.

## [3.17.1] - 2026-10-04

### Fixed

- **Review's grid shows every preview after moving to the next author.** The
  grid and the list share one preview loader, and the list, though hidden,
  still answered the new author's rows 90 ms later by dropping whatever was
  queued: only the previews already downloading arrived, and the rest stayed
  empty until switching to the list and back. The hidden list now asks for
  nothing, and asks for its rows when it is shown.
- **The window no longer freezes for good when Review's list is switched back
  to the grid** while previews are landing. A download worker decoded Steam's
  preview from a buffer made in Python, which needs Python's lock, while
  holding Qt's image lock; the grid, starting a player, held Python's lock and
  waited for Qt's. Nothing decodes from such a buffer any more: the still is
  read from the downloaded file, a grid player plays that file, and a table's
  player plays a copy of the folder's `preview.gif` kept under
  `data/thumbs/local/anim/` (256 MB at most), so a playing row never holds its
  folder open.

## [3.17.0] - 2026-10-04

### Added

- **Delete, on the Tracker's and the Rotator's rows.** A trash button at the end
  of each row sends the wallpaper's folder to the Recycle Bin, after asking. A
  Workshop item (a folder under Steam's `workshop\content\431960`) is
  unsubscribed first, through the running Steam client, so Steam does not
  download it again; if Steam is not running or will not drop it, nothing is
  deleted and the toast says why. It runs off the window's thread and is
  refused while a rotation runs.
- **The Rotator's rows act as the Tracker's**: a click opens the folder in
  Explorer, and each row has **Send to Copier** and **Delete**.
- **SIZE on the Tracker's playlist**: each wallpaper's folder, measured on the
  reader's thread after the titles and kept until "Read again". The Rotator's
  tables, the Copier and Review's list had it already.
- **Animated previews play in the tables**: a GIF preview plays while its row
  is on screen, eight at most, read off the window's thread and played from
  memory; none with Windows' animations off.

### Changed

- **The tables' previews are square, 200 × 200**, the picture filling the
  square rather than letterboxed in it (the Tracker, the Rotator, the Copier,
  the Creator's results, Review's list). A window too narrow to leave the
  title room draws them at 120 or 72. The still kept for each preview is now
  up to 480 × 480, so each is read again once.
- **The Tracker's `#` undoes a sort**: clicking its title puts the playlist
  back in its own order rather than sorting by number.
- **The window opens without flashing.** It comes up at once with the mark and
  "Opening Toolkit…", makes its pages once that is on screen, and fades them
  in. Before, 21 labels were shown for a moment as windows of their own while
  the pages were made (each a small window with a title bar, at the corner of
  the screen), then an empty frame came up, and only then the window.

### Removed

- **The Tracker's AUTHOR column and author list.** The filter looks in the
  title. The lead card still names the author.

## [3.16.0] - 2026-10-04

### Added

- **The tray's balloons say they come from Toolkit**, not from
  `WallpaperEngineToolkit.exe`. Windows takes a notification's sender from the
  process's AppUserModelID and the Start-menu shortcut that carries it: the
  built exe now makes `Toolkit.lnk` in the user's Start menu (itself, its icon,
  the ID), and then sets the ID, in the window and in the tray alike, the
  logon task's start included. A process that cannot make the shortcut keeps
  its old name rather than take an ID nothing registers, which can make
  Windows drop a notification. Source runs are unchanged.

## [3.15.0] - 2026-10-04

### Added

- **The Overview's monitor cards show each display's size and the
  wallpaper's author**, as the design's frame 01 does: `2560×1440` beside the
  name, "Marlow · 14 min in" under the title. The size is worked out from
  config.json's monitor map (already in memory) and Windows' list of displays
  (`wallpaper_timer.monitor_resolutions`, which the Tracker page's cards now
  share), the author by the Tracker page's own reader, on its thread. Each is
  left out until it is known.

## [3.14.0] - 2026-10-04

### Added

- **"Playlist finished" says how many folders have never been used**, as the
  design has it: "Rotate to swap in 1 000 of the 4 210 folders that have never
  been used", or, with fewer left than a run moves, that the run draws from the
  whole reserve again. The tray never lists the reserve (it is on the wallpaper
  disk); the window's Snapshot, which already counts it off the GUI thread,
  leaves the count in `data/reserve_count.json`, and the tray says it only
  when it is under a day old, no rotation has run since, and it was counted
  for the batch size a run now moves. Otherwise the balloon keeps its words.

## [3.13.0] - 2026-10-04

### Changed

- **The Tracker's playlist, Review's authors and the Rotator's tables scroll
  smoothly while other work runs.** Each row is now drawn once into a tile and
  copied after, the table and the lists paint their visible rows in one pass,
  and what sits behind a scrolled list (the window's gradient, a glass panel,
  its shadow) is no longer drawn afresh on every step. With two busy threads,
  a scroll step went from 40 / 53 ms (p50 / p95) to 10–12 / 15–17 ms on the
  playlist, 47 / 68 to 7–9 / 13–15 on the authors, and 26 / 36 to 12 / 17 on
  the reserve. `tests/test_row_tiles.py` checks that a tile is never stale and
  copies to the same pixels as the row drawn directly.

## [3.12.2] - 2026-10-03

### Fixed

- **The window and the tray no longer wait for Steam's disk before they
  appear.** Importing the settings looked Steam up on the spot (its registry
  entry, `libraryfolders.vdf`, Wallpaper Engine's folder and `config.json`) to
  fill in the default folders, on the main thread of both programs, before
  either had drawn anything; with Steam on a hard disk that had spun down,
  both waited for it to wake. Steam's folders are now found on a thread of
  their own from the moment either program starts. Until they are known the
  default folders are empty, as with no Steam, so nothing can start writing
  to them; when they arrive, the Settings page, the Copier, the Creator, the
  Rotator and the Tracker fill in where nothing else was chosen. A first
  run's Rotator settings are saved only then, never with an empty myprojects.
  `tests/test_startup.py` starts the window and the tray with `gui_guard` on
  from the first import and Steam made up on a guarded folder that answers
  late, and finds nothing on its disk from either GUI thread; the old import
  made four such calls and waited for every one.

### Fixed

- **The tray and the window no longer freeze while the wallpaper disk spins
  up.** The tracker's every look, read of `config.json` and probe of the
  playlist's wallpapers ran on the GUI thread of both programs, so with the
  library's hard disk asleep each waited for it: the tray's hang log caught
  54 seconds inside the probe. The look is now taken on a thread of the
  tracker's own, which owns the tracker and hands back what it saw, and the
  countdown rings follow the two files through a copy it keeps up to date
  rather than stat'ing them themselves. **New cycle** and **Rebuild from file
  times** keep their questions and their words, and are answered once the
  count they changed has landed; a failure says so instead of vanishing.
  `tests/test_tracker_feed.py` runs a real tracker against made-up files that
  `gui_guard` treats as the wallpaper disk, and finds no file call on the
  window's thread (the old feed made eight in its first look).

## [3.12.0] - 2026-10-03

**The redesign, whole.** Since 2.2.0 the window has been rebuilt, one page per
release, to a design made in Claude Design. Five tools ported from three
toolkits, each a stack of forms under a tab bar, are now one product organised
around the loop they make — rotate, watch the playlist run down, review what is
new — in a frame that never moves:

- a sidebar that says what every page is doing without opening it, "Next in the
  loop" under it, and a status line that says what is running from any page;
- **Overview** (the loop at a glance) and **Settings** (everything set once),
  both new; the **Rotator**, **Tracker**, **Review**, **Creator** and
  **Copier** rebuilt with every state the design draws — empty, reading,
  running, finished cleanly, finished with problems, failed — and a
  confirmation that says what will happen before anything moves;
- a kit of components drawn from one set of colour, type, space and motion
  tokens, and services every page reports to: the jobs running, a journal of
  what happened, a log file per tool and run, numbers read off the window's
  thread;
- engine work the pages needed: the Rotator's steps, stop, retry, playlist
  rebuild and run facts; Review's scan as one flow and its gallery; the
  Creator's threaded reading, and Move that never deletes a clip before its
  wallpaper is verified; the Copier's queue with verified copies; the tray's
  ring and menu.

Nothing users rely on changed incompatibly: the data folder, its files, the
settings, the program's name, its scheduled task and its command line are what
3.11.0 had. This release is the polish pass over all of it.

### Added

- **Ctrl+F** puts the cursor in the page's filter — the Tracker's playlist, the
  Rotator's tables, Review's authors — with its words selected to type over.
- **The status line says when a job ended well**: "Run 39 finished cleanly ·
  Moved 1000, returned 998", with a green dot, until its page has been looked
  at, as a job with problems already did in amber.
- The broken-folders check names each group's case beside it: *no media
  inside*, *check before deleting*.
- `tests/test_keyboard.py`: every page in every made-up state walked by
  keyboard and checked for names, text sizes and contrast, with
  `tests/gui_guard.py` recording any file call the window's thread makes on the
  wallpaper disk. `tests/perf_pages.py` measures the long lists at real sizes
  (the numbers are in [Development → Performance](docs/development.md#performance)),
  and `tests/perf_gallery.py --items 1200` a whole review's gallery.
- `tools/ui_snapshot.py --reduced-motion`; and the docs have a picture of every
  page, taken from made-up data.

### Changed

- **The frame is the design's size.** The design's boxes are sized by their
  content, so its borders and padding come on top of the sizes it names: the
  sidebar is 267 px wide (it was 246, its items 20 px too narrow), and the
  title bar, page header and status line each gained their 1 px divider.
- **The log reads newest first**, as the design's console does: the newest line
  at the top, followed while you are there; scroll down to read and the lines
  you are on stay put as new ones arrive. Closed, its header shows the newest
  line and a count of problems. The chevron, the All / Problems switch, the
  file it writes to and the copy button are where the design puts them, and
  its columns are the design's. Copying still gives the lines oldest first, as
  the file has them.
- The status line leads every state with a dot in its colour, as the design
  does, rather than a warning glyph.
- **Dialogs** are the design's: a smaller icon tile, the design's paddings, no
  separate strip under the buttons, a run's steps listed in a well, the
  checklist's groups as tinted bands with each row's reason under its name,
  and three rows a group before "N more like these".
- **Toasts** are a dark card with their colour down the left edge.
- A table's thumbnail column narrower than its pictures need steps down to the
  small thumbnail (64 × 36) so the titles still show: at 1 200 px wide the
  Tracker's playlist had room for a picture and no title.
- The Rotator's run history gives RESULT the room for "2 problems".
- The Creator's finished panel carries its tick (or its warning), and *What was
  left out* marks each file in its colour. The Copier's empty page lists the
  known folders under its buttons.
- **Tab** goes as the window reads: down the sidebar, the page's buttons, the
  page from top to bottom and left to right, then the status line. Before, each
  page's controls sat between two sidebar items. Scroll areas are no longer a
  Tab stop of their own.

### Fixed

- **Opening the Rotator page took the keyboard focus away from the window.** Its
  header buttons were shown before they had a parent, so each flashed as a
  window of its own.
- **Tab could not leave a table**: it moved from cell to cell instead.
- The log's console repainted 3× slower while a job streamed and other threads
  were busy: each line is now drawn once and copied (27 ms → 10 ms a repaint,
  measured with two busy threads).
- The Rotator's run history at 1 200 px cut its Log column off.
- Screen readers found no name on a table's header, an empty path field's box
  and the Creator's four tables.
- `tools/kit_preview.py` stopped at its colour section since 3.2.0 (tokens the
  later steps added had no group); `tools/ui_snapshot.py` drew popups above
  their fields (its offscreen screen was smaller than the window) and before
  the page had settled.

### Removed

- `MainWindow.show_tab`, which nothing called (`--tab` is unchanged), and theme
  values nothing used: `sheen.hi`, `STATUS_ICON`, `ROTATOR_TOGGLE_GAP`,
  `REVIEW_FILTER_WIDTH`.
- The `qa/` pictures 3.9.0–3.11.0 kept of the Creator, the Copier and the tray:
  they showed the pages before this release, and `docs/images/` now has a
  picture of every page. The pull requests that added them still link them.

## [3.11.0] - 2026-10-03

### Added

- **A new tray icon.** One ring with four states: running (the accent ring
  draining with the wallpaper's timer, the percentage of the playlist shown in
  the middle), paused (grey, with a pause glyph), unknown (a dotted empty
  track) and finished (a full green ring and a tick). It is drawn on its own
  for every size Windows asks for, 16 to 48 px, so it is crisp at every display
  scale, and it follows a light taskbar (`#2C6BD8` ring, dark glyphs) and
  changes when Windows does.
- **A new tray menu**, headed by what the icon says in words ("tracking · 4 of
  201 shown"): *Open Toolkit*, *Rotate now…* with the number of the next run,
  *Review* with the authors waiting, *Settings* and *Quit*. *Rotate now…* opens
  the window on the Rotator and its start question ("Start run 39?"): nothing is
  moved until that is answered. (A window command, `rotate:confirm`, and a
  `--command` start-up argument carry it.)
- **The app icon is the design's mark**: two overlapping rounded rectangles on
  a dark tile, drawn separately at 16, 20, 24, 32, 40, 48, 64, 128 and 256 px.
  `assets/make_icon.py` draws it with QPainter, without PIL.
- `tools/tray_preview.py` draws the tray's icon, menu and balloon copy.

### Changed

- The two balloons ("Playlist finished", "Playlist started over") use the
  design's wording with the real numbers, and carry the ring as their picture.
  Clicking one opens the Rotator after the first and the Tracker after the
  second. They are still shown once per cycle.
- The tray tooltip says `4 of 201 shown · next in 2:45` per monitor, and drops
  whole lines, not half of one, when Windows would cut it.
- *Refresh now*, *Show on the icon*, *New cycle* and *Start with Windows* are no
  longer in the tray menu; they are on the Tracker page (a monitor's **…**
  menu, **Playlist settings**, Refresh) and on the Settings page.
- The tray process is lighter: it loads none of the window's code, which
  `run_app.py` used to import before it knew which program it was starting, and
  draws its menu without the stylesheet.

### Fixed

- **The tray could stall for most of a minute while its menu was being built.**
  Every rebuild asked Task Scheduler whether autostart was on, and the tray's
  hang log caught that taking 29 seconds. The item is gone from the menu, and
  the menu is built only when it is opened.

## [3.10.0] - 2026-10-03

### Added

- Copier queues wallpaper duplication jobs with editable copy counts and
  optional per-job destinations. Folder sizes and free-space checks run in
  the background, including a combined budget for jobs sharing a drive.
- Pause between files, Stop with partial-output cleanup, optional file-count
  and size verification, and per-job failure isolation with Retry and Skip.
  Retrying completes only copies not already made in this session.
- Empty, queued, running and finished Copier pages, with per-job progress,
  measured speed/ETA, results, logs, journal entries and off-page notifications.

### Changed

- Copier retains playlist weighting: each folder still produces N numbered
  duplicates, defaulting to three. Tracker sends remain supported; Review
  keeps its subscription actions.
- Removed the old Copier tab, callback bridge, legacy page adapters and
  unused hand-styled helpers. Added editable count cells and progress
  captions to the shared table kit.

### Fixed

- Copy numbering continues after the highest existing suffix instead of
  filling gaps. Existing output folders are never overwritten.
- Verification detects missing or truncated files and source changes.
  Failed or stopped copies do not count as completed output.

## [3.9.0] - 2026-10-03

### Added

- Creator reads video dimensions, length and size on a worker, streams its table,
  and supports stopping the read. Select files, use batch or individual tags
  (including custom tags), skip untagged files, and pause or stop a build.
- Creator's completion report shows new previews and folder ids, explains every
  skipped or failed file, and offers a tagged subset retry. Rebuild the playlist
  when the output is the Rotator destination. Jobs, logs, the journal and
  off-page completion notifications follow each build.

### Changed

- Creator uses the redesigned page with source/output panels, state-specific
  progress, tables and a completion list. Removed its old card-based tab and
  unused theme helpers.

### Fixed

- **Move could permanently delete an original video when writing project.json
  failed.** Creator now copies the video, writes and reads back project.json,
  checks the copied video size and preview, then removes the source. Failed or
  cancelled builds remove only incomplete output and keep their source videos.

## [3.8.0] - 2026-10-01

Two things to do from a row of the Tracker's playlist: send the wallpaper to
the Copier, or mark its folder [protected]. See [Tracker](docs/tracker.md#a-rows-actions).

### Added

- **Send to Copier.** The Tracker's playlist ends each row with two small
  buttons, quiet until the pointer is on the row. The first puts the
  wallpaper's folder on the Copier's list for the default 3 copies; you stay
  on the Tracker, and the toast's **Show** goes to the Copier. A folder
  already on the list is not added twice.
- **Mark [protected].** The second, for a folder directly in the Rotator's
  myprojects, renames it to `[protected] <name>` after asking, so rotations
  leave it there. Workshop folders are not offered it; a folder protected
  already shows a lock. The rename runs off the window's thread; if Windows
  refuses (the folder in use, the name taken, access denied) a red toast says
  why and nothing changes. While a rotation runs, it asks you to wait.
- Wallpaper Engine's playlist is left alone: its entry for a folder marked
  this way keeps the old name and stops working until the next rotation
  rebuilds the playlist. The question says so, the toast says so, and the row
  keeps saying so (an amber lock, and *playlist entry broken until the next
  rotation* under the title).
- The Copier takes folders from other pages (`CopierTab.add_folders`), and a
  test fails if it stops taking them from the Tracker.
- Kit: `ButtonsCell` of `CellButton`s (glyph buttons side by side in a table
  cell, an empty slot keeping the rest in line, a mark that takes no click,
  each with its tool tip; `Table.action_clicked(row, column, key)`,
  `Table.action_at`, `buttons_width`), `icon_button_pixmap`; shown in the kit
  preview's tables section.

### Changed

- The two buttons take 59 px from the playlist's WALLPAPER column: beside its
  thumbnail a title has 25 px at a 1 040 px window (84 before), so it shows a
  letter or two, and 85 px at 1 280 px (144 before). Wider windows have room
  to spare.
- Kit: a double-click on a table cell's button presses it again, as on a
  button, instead of also activating the row behind it.

## [3.7.0] - 2026-10-01

The twelfth step of the redesign: Review's gallery, as a grid of cards or a
list, with the design's marks, several cards chosen at once, and the review as
one list when it is finished. See [Gallery](docs/gallery.md).

### Added

- **Grid or List.** Over an author's gallery, **Grid / List**: the cards, or a
  table of the same page — the preview, the title over its date, TYPE, SIZE,
  MARK and a **Subscribe** button that turns blue on the row under the
  pointer. The choice is remembered.
- **Choosing several.** Ctrl-click a card, or click the check that appears on
  the card under the pointer; Shift-click selects up to it; Ctrl+A selects the
  page; Esc lets go. The bar says *3 selected* and offers **Subscribe
  selected** next to **Subscribe page**; the author's row says *14 new · 3
  selected*. A plain click still subscribes.
- **Open review as a list.** A finished review's wallpapers in one list, every
  author's under their name, to look back over or subscribe from; **Back to
  the summary** returns.
- **"Already have"** is a mark of its own: a copy is kept in the Rotator's
  folders, and the card says where (*matches a folder in the reserve*). It
  used to be counted as *was yours*, which now means only "subscribed once
  and dropped". The finished review counts them apart: *already had* and
  *were yours*.
- Kit: `ButtonCell`, `BusyCell` and `DiscCell` for tables, a second line in a
  `Cell` (`sub=`), `Table.button_clicked` and `Table.set_spinning`;
  `button_pixmap` / `button_size`; `disc_pixmap` and `paint_spinner`;
  `animations.LoopTicker`, a loop subscriber that repaints only what turns;
  `ThumbLoader.forget(id)`.

### Changed

- **The cards are the design's.** A 16:9 preview cropped to fill the card
  (Workshop previews are mostly square, and used to be letterboxed in 400 px
  squares), one mark top left — New, Already have, Was yours, Queued,
  Subscribed — *scene · 214 MB* on the picture, the title and its date under
  it, and an edge in the mark's colour. Three to five cards across, as the
  window allows; one used to fit at 1 280 px.
- Under the pointer a card darkens and says **Click to subscribe**. A card
  being subscribed to shows a turning ring and *Subscribing…*; those queued
  behind it *Waiting…*. Subscribed and already-had cards are set back where
  they stand, and stay when you come back to the author.
- **Subscribe to all on this page** is **Subscribe page**, in the bar beside
  the selection's actions.
- The gallery repaints less for the same animation: with eight previews
  playing and two threads busy in Python, a frame takes 11 ms at a 1 280 px
  window (18 ms before, with a fifth of the cards on screen) and 12 ms at
  2 560 px (71 ms before). `tests/perf_gallery.py` measures it.
- `review_last.json` keeps how many each author's new wallpapers you already
  have (`have`), beside `yours`. Older builds ignore it.

### Removed

- The kind colours (`theme.kind_color`, `kind.*` tokens): a card writes its
  type as plain mono text, as the design does.

## [3.6.0] - 2026-10-01

The eleventh step of the redesign: Review as one flow — scan, go through the
authors, finish. The toolbar of buttons is gone; the page says at each point
what it is doing and what comes next. See [Review](docs/review.md). The
gallery itself is unchanged until the next step.

### Changed

- **Review is one flow.** **Scan for new items** finds the authors behind the
  wallpapers in the chosen folder and counts what each has published since
  your last visit, in one go — *34 / 118 authors checked · ≈1 min left*, the
  author it is on, and the authors with something new listed as they are
  found. "Scan" and "Count what is new" were two buttons.
- **The gallery opens when the scan finishes**, on the first author with
  something new. The list on the left holds only those authors — *106 authors
  had nothing new* under it — with *3 / 12* gone through above it.
  **Done with <author> →** ticks one and opens the next.
- **Finish review** writes the visit dates after showing the plan: *3 authors
  to create, 21 visit dates to move, 2 names to bring up to date*, then the
  changes themselves. It replaces **Update the database**. When a visit date
  would move past wallpapers a keyless list left out, it says so and Cancel is
  the default, as before. **Skip for now** leaves without writing anything.
- **When a scan stops it says why**, in plain words, with the last lines of
  its log: Steam not answering, a key Steam refuses, a database that will not
  open. **Carry on from author 34** counts the authors it had not reached,
  keeping the ones it had and asking nobody twice; **Start over** scans again.
  One author Steam has no answer for no longer stands for all the rest: it is
  counted and said, and the scan goes on.
- **A finished review says how it went**: how many authors went through, what
  was subscribed, the new items found and how many were yours before, the
  last scan — and **Reopen review**. No scan runs on its own (gate G4), so
  the page shows the last one rather than a next one.
- **Review settings** replaces **Steam key…**: what a scan reads (Wallpaper
  Engine's folders with how many wallpapers each holds, or the three across
  them), how a click subscribes (Steam directly or Steam's page — it was the
  toolbar's switch), the Steam Web API key with **Show**, **Test** and **Get a
  key**, the second folder for the authors database's backups (it was in
  **Authors database…**), and **Authors database…**. On the Settings page,
  **Review settings…** opens the same dialog.
- **Authors database…** lists the backups in a table, reads them without
  holding the window, and restores one after a confirmation that names the
  count — *Restore 38 897 authors* — with Cancel the default.
- What you had before is worked out once, at the end of the scan, for every
  author with something new, rather than when a gallery is first opened; the
  counts the review finishes with are whole.
- The messages of the old status line are toasts; the scan, a carry-on and
  the write are jobs in the status line and the activity journal, with their
  logs in `logs/review/`.

### Added

- `data/review_last.json`: the last scan — when, what it read, the authors
  with new items and which are done, what was subscribed, when the review was
  finished. Overview's **New since last review**, the sidebar's badge (the
  authors waiting) and the page's own empty state read it. Written whole or
  not at all; a newer file's keys are ignored by an older build.
- In the kit, for later pages: `SkeletonRows`, `ConsoleExcerpt`, `Spinner`;
  `EmptyState.add_content` and `width=`; `ListRow`'s `title_note`, `tick`,
  `dimmed`, `meta_tone`, `thumb_size` and `chips_inline`; `ConfirmDialog`'s
  `lines`, `note` and `safe_default`; `FormDialog.add_widget` and
  `add_action`; `Callout.body()`. In the engine: `ScanFlow`, `Session`,
  `SteamUnreachable`, and `Review.fill(stop_on=)`.

### Removed

- The Review tab and its toolbar (Look at, Scan, Count what is new, Subscribe
  by, Steam key…, Authors database…, Update the database), its status line and
  keyless banner as they were, the Steam key dialog and the old authors
  database dialog.

## [3.5.0] - 2026-10-01

The tenth step of the redesign: the Rotator's page. Its five inner tabs are
gone; the page is the next run on the left and the reserve, what is in
myprojects and the history in one table on the right, and a run in each of its
states. See [the Rotator](docs/rotator.md#the-page).

### Changed

- **The Rotator is a page of its own.** Before a run, **Next run** shows the
  two folders, the batch (changeable here as on the Settings page), how the
  batch is drawn — *Drawn at random from 8 204 never used*, or a warning when
  the history is about to start over — the playlist switch, and how many
  `[protected]` folders stay; **What a run does** lists the run's steps in the
  engine's order, each with what it will do this time, and *Takes about 15
  min* once earlier runs say so.
- **A run shows itself as it goes**: which step of how many, the count and a
  ring, *≈6 min left* from the live rate, the folder last moved, each step's
  result and time as it ends, and the counts — with the run's log beside it,
  All or Problems, written to its own file. The sidebar shows the run's bar
  and percentage, then *clean · run 39* or *2 problems*.
- **A finished run says how it ended**, in its colour — cleanly, with
  problems, stopped, or failed — with what moved and what did not, its steps
  and their times, and the history beside it with the run marked. After a
  clean run with the playlist rebuilt, it says the Tracker is counting again
  and when it will be time to rotate.
- **The broken-folders check asks in one grouped question**: *Safe to
  delete*, ticked, and *Holds media*, in warn and not ticked, each row saying
  what is in the folder and its size; the button counts what is ticked
  (**Delete 9 permanently**) and Enter goes to Cancel. The list of each
  folder's files and the per-folder Explorer button are gone: a row says what
  kinds of file it holds, and **Open folder** opens the library.
- **"Start run 39?"** replaces the old question: what goes back and what is
  drawn, the steps still to come, and the `[protected]` folders, the
  duplicates, a history reset and anything wrong with the history as notes.
- **The Reserve and Current views** list every folder with its preview,
  author, type, size and when a run last moved it in, **New** for the ones the
  next run may draw and **Unidentified** for one without a readable
  `project.json`, and a lock on `[protected]` ones. Rows come as soon as the
  folders are listed; the rest fills in from a cache
  (`data/library_meta.json`), measured on a thread while the page is open,
  the rows on screen first.
- **Stop is "Stop after this step"** (gate G7): the step under way finishes
  and the run stops there. The check still stops at once.
- **The messages that were message boxes are toasts**, and a run that ends
  while another page is shown says so there, with **Show**.
- The LogPanel's kind column fits `returned`, `deleted` and `step 2`, and
  colours `returned` and `deleted` as done, `stop` as a warning.

### Added

- **Retry the N failures**: the folders a run could not move are tried again
  in the step they failed in, after a question naming them.
- **Rebuild playlist now**, when a run did not rebuild Wallpaper Engine's
  playlist — it failed to, or the run stopped or failed first.
- **The History view**: a row per run with when it started, how long it took,
  what it moved, returned and set aside, and how it ended; **Log** reads the
  run's log back — or, for a run from before run logs, what its record says it
  moved — and **Export as CSV** saves the lot.
- **Duplicates · N** in the header, when the duplicates folder holds any: each
  folder with its size, file count and whether the reserve has one of that
  name; **Move & replace → reserve** and **Delete…**, each after a question
  naming the count and the size.
- **Run settings** in the header while a run goes or after one with problems.
- The journal's `retry.*` and `rebuild.*` entries.
- For later pages, in the kit: `IconDisc`; a `Cell`'s `icon`; a
  `TableModel`'s `row_tone`; `Table.refresh_columns()`. In the engine: the
  library index's `listed` signal. `SideScroll` is shared by the Tracker and
  Rotator pages.

### Removed

- The Rotator tab and its five inner tabs (Rotate, Reserve, Transferred,
  History, Duplicates), the old cleanup dialog, `app/ui/widgets.py`, the
  tabs' stylesheet rules and `theme.level_color`.

## [3.4.1] - 2026-09-30

The ninth step of the redesign: what the new Rotator page needs from the
engine, built and tested before the page. Little of it shows yet; what does
is below.

### Changed

- **Every rotation has a log file of its own**,
  `logs/rotator/run-<id>.log`, named by the run's id, instead of sharing the
  day's file. Each step's first and last lines are numbered (`step 2`), and
  each folder gets exactly one line — `returned`, `dupe`, `moved` or `fail`.
  See [the Rotator](docs/rotator.md#how-a-run-goes).
- **What each run did beyond its record goes in `run_meta.json`**, beside
  `history.json`: when it started and finished, how it ended (clean, with
  problems, stopped, failed), which folders failed in the return and which in
  the move, what became of the playlist, when each step ended. Overview and
  the sidebar read a run's result and time from it. `history.json` keeps the
  shape every version since 1.0.0 reads — a version before 3.0.0 read a record
  with a key it did not know as no history at all. See
  [What a run leaves behind](docs/rotator.md#what-a-run-leaves-behind).
- **A stopped rotation is in the history.** Stopped while returning folders,
  it used to be recorded nowhere: the duplicates it had set aside and the
  folders it had returned were in no record. Now any run that moved something
  is recorded — stopped, or ended by an error — so what it moved in is never
  drawn again by mistake.
- The rotation's playlist is found, when nothing matches what is in myprojects
  now, by the batches the last runs moved in: a rebuild that failed leaves the
  playlist listing the batch before, and the next rotation now brings it back
  instead of saying there is none.

### Added

For the new Rotator page (next release), in the engine and its tests:
the steps of a run as events (check → return → move → rebuild), **Stop after
this step**, **Retry** of a run's failures in the step each failed in,
**Rebuild playlist now** on its own, estimates from the times of earlier
runs, the duplicates listed with their sizes, and `library_meta.json` — the
title, type, workshop id, preview and size of each folder in the reserve and
myprojects, read on a worker a folder at a time and only again when it
changes. See [Configuration](docs/configuration.md#the-rotators-run-facts-and-library-index).

### Fixed

- **Nothing the Rotator keeps is saved over when it cannot be read.**
  `history.json` has been set aside rather than overwritten since 3.0.0;
  `config.json` was not, quite: one that could be neither read nor renamed
  gave the defaults, and the next setting you changed saved them over it. It
  now refuses, and the Settings page says the setting was not saved.
  `run_meta.json` is kept the same way.
- A setting of the wrong type in `config.json` (`"count": "many"`) was used as
  it was; it falls back to its default now. A setting written by a newer
  version is kept through a save instead of dropped.
- The rotation log said "Returned" and "Moved" also for folders that had just
  failed to move.
- Saving the history or the settings could fail if the Overview's counts were
  reading the same file at that instant; the save is tried again.
- `library.json` is written whole: a save cut short left half a file, which read
  as no index and meant the four-minute walk again. One that is not an index
  reads as none instead of stopping Review.

## [3.4.0] - 2026-09-30

The eighth step of the redesign: the Tracker page, where the count is read at
a glance.

### Changed

- **Tracker page — the leading monitor in detail, the others as summaries, the
  pace, and the playlist as a table.** See [Tracker](docs/tracker.md#the-page).
  - The leading monitor's card: the ring and `4 / 201` shown this cycle, a
    preview of the wallpaper on screen, its title, its author with a **Known**
    chip when your authors database has them, and **SHOWN FOR**,
    **REMAINING** and **CYCLE STARTED**. REMAINING is the countdown: `≈` when
    it is estimated, "paused" in amber while Wallpaper Engine has paused that
    monitor, "— disconnected" in red while Wallpaper Engine is not running,
    when the card keeps the last known wallpaper and says so. A cycle start
    worked out afterwards is marked `~`. The card's **…** menu: *Show its
    playlist below*, *Show on the tray icon*, *New cycle…*.
  - The other monitors as smaller cards; one whose playlist no rotation built
    says it follows its own order and is not counted for rotation.
  - **Pace**: the average time on screen this cycle, and when the playlist
    runs out at that pace — "At this pace the playlist empties ≈21 Sep, about
    09:10 — time to rotate (run 39)" — once 20 have been shown. Under it, what
    the count rests on, never hidden: how it is counted, how many times are
    reconstructed, how the cycle is dated; in amber, a pass Wallpaper Engine
    started over and wallpapers deleted from disk.
  - **The whole playlist shown** is unmissable: the ring closes in green, the
    count turns green, the card's edge goes green, and a note says "Whole
    playlist shown — time to rotate" with **Open Rotator**. The sidebar's count
    turns green with it.
  - **The playlist** as a table with previews: what this cycle has shown,
    newest first, the one on screen selected, how long each stayed and when it
    came up (`~` when rebuilt); then the queue, "up next, in playing order" or
    "random order, any of these can be next". Filter by title or author, pick
    an author, jump to Shown or Queue; a click opens the wallpaper in Explorer.
    Titles and types come from each wallpaper's project.json, authors from
    what Review has already asked Steam, all read in the background, the rows
    filling in as they come.
  - **Playlist settings** says where the count comes from and links to
    Settings for it, and holds **Rebuild from file times** (now asking first)
    and a **New cycle…** per monitor. The header says whether the count goes
    on with the window closed: "counting in the background" while the tray
    runs, "counting while this window is open" when it does not.
  - With nothing to show the page says why: `config.json` not found, no
    playlist on any monitor, or Wallpaper Engine not running.
  - The old Tracker tab is gone.

### Fixed

- A card's preview with no picture was read from disk again on every refresh
  of the card; it is read once.

## [3.3.0] - 2026-09-30

The seventh step of the redesign: the Overview, the page the window opens on.

### Added

- **Overview — the state of the loop at a glance.** See
  [Overview](docs/overview.md).
  - Four numbers: **Reserve** (folders, and how many were never used),
    **In rotation** (folders in myprojects, and how many today's runs swapped
    in), **Playlist** (the leading monitor's `4 / 201` and what is left; green
    once every wallpaper has been shown) and **New since last review** (what
    the last Review scan found, in amber while it waits). Each opens the page
    it comes from. A count on its way shimmers; one that is not known says why
    — *set the reserve folder in Settings*, as a link there, or *no scan yet* —
    instead of showing 0; one read before but not now is greyed and says
    **last known** (the playlist while Wallpaper Engine is not running).
  - **The loop**: a tile each for the Rotator, the Tracker and Review — what
    each is doing, a thin bar, and its numbers (`412 / 1 000 · ≈6 min left`,
    `4 of 201 shown · ≈21 Sep`, `12 authors waiting`). The tile of the job
    that runs is outlined in blue with a pulsing dot, and a tile opens its
    page. Under them one sentence says what the next run draws: *The next run
    draws 1 000 at random from the 8 204 never used*, or that the history
    resets when too few were never used.
  - **Recent activity**: the journal's eight newest entries, with the time,
    the tool, what happened and its chip; a row opens its tool's page, and
    **Open log folder** opens `data/logs/`.
  - On the right, a card per monitor, the leading one first, and the log: the
    newest lines of the running job's own log file, followed as they are
    written, or of the file written last, with a badge counting its warnings
    and errors. Open it for All / Problems, copy and the log folder.
  - **Refresh now** counts the folders again and has the Tracker look. The
    date beside the title moves on with the minute.
  - The page reads nothing from the disk while it is built; the numbers come
    from the counts the window already keeps, made on a worker.

### Fixed

- `tools/ui_snapshot.py` no longer counts this machine's own myprojects
  folder: a made-up finished job had its Snapshot read the Rotator's folders,
  with the default config. Its Snapshot now reads nothing; so do the frame's
  tests.

## [3.2.0] - 2026-09-29

The sixth step of the redesign, and the first you can see all at once: the
window's new frame. The tools themselves still look as they did, inside it.

### Changed

- **Navigation moves to a sidebar ordered by the loop; a status line shows
  running work from any page; settings live on one Settings page.**
  - The sidebar lists the pages in the order of the loop: Overview, Rotator,
    Tracker, Review, then the Creator and the Copier, and Settings at the
    foot. **Ctrl+1 … Ctrl+7** go to each. It is live: the Rotator's progress
    while it runs (`41%`) or `ready · run 39`, the leading monitor's count
    (`4/201`), `idle` or `working`, and **Next in the loop** under them
    (`197 left on Monitor1 — rotate again ≈21 Sep`). Below 1 200 px wide it
    folds into a rail of icons, their names in the tool tips.
  - The status line at the foot says what is running from any page — the
    tool, what it is doing, a bar and `412 / 1 000 · 41%` — with **Show** to go
    to it; afterwards "Nothing running · last run finished 13:58". A job that
    ends with problems or fails says so in warn or danger, with the way to it,
    until its page has been looked at.
  - The **Settings** page holds what is set once: the Rotator's reserve,
    myprojects, duplicates folder and folders per run; the Copier's
    destination; the Creator's source and output; Wallpaper Engine's
    `config.json` and "Also check every"; counting in the background; the
    monitor that leads; the Steam key and the authors database; and the data
    folder, the log folder and the selfcheck. Each change is saved as it is
    made, into the same files as before (`config.json` for the Rotator,
    `suite.json` for the rest). The Rotator's fields are read-only while it
    runs. See [Settings](docs/settings.md).
  - The Rotator, Copier, Creator and Tracker show their folders instead of
    editing them, with **Change in Settings** beside them. The Rotator's
    "Save settings" box is gone; its "Rebuild the playlist" switch stays on
    the Rotator and saves when changed. The Creator reads a new source as soon
    as you come back to it.
  - The old tabs sit in the frame as they were. Where the window is smaller
    than one of them needs, its page scrolls rather than squeezing it, and
    the window opens wide enough for the widest (the Review), within the
    screen.
  - The window opens on **Overview**, which says it is coming in the next
    release; the sidebar carries its numbers meanwhile. `--tab` takes the page
    names as well as the old tab names, in any case; a name that is no page
    opens Overview.
  - Switching pages cross-fades the page only (140 ms), and is instant with
    Windows' animations off. The sidebar and the status line never move.
- **The window draws its own title bar** (32 px, the app's mark and
  "Toolkit"), and Windows still does the window's work: dragging, Aero Snap,
  the snap layouts over the maximise button, resizing from every edge,
  double-clicking to maximise, Alt+Space. Maximised, it fills the screen's
  work area exactly. It opens at 1280 × 860, and goes no smaller than
  1040 × 720.
- **The window, the tray and its notifications say "Toolkit"**; About says
  "Toolkit for Wallpaper Engine". The program, the logon task and the data
  folder keep their names.
- The window and the tray read `suite.json` again when the other has written
  it, before they rely on or change the monitor that leads, so the Settings
  page's choice reaches the tray, and the tray's **Show on the icon** does not
  write back what the window changed.
- A second launch or the tray can send the window a command (`show:<page>`)
  besides the plain request every version understands.

### Removed

- The tab bar.

### Added

- `tools/ui_snapshot.py`: the real window, offscreen, in a made-up state from
  `tests/fixtures/ui/`, saved as a PNG at a size and scale — for comparing
  with the design. It reads nothing of this machine's. See
  [Snapshots](docs/development.md#snapshots).
- **Run selfcheck** on the Settings page: `--selfcheck` from the window.
- `tests/test_shell.py`.

## [3.1.0] - 2026-09-28

The fifth step of the redesign: the services behind the new frame. The tabs
look as they did, but what they do is now written down as it happens.

### Added

- **An activity journal, and per-tool log files in `data/logs/`, kept for 30
  days.** Every rotation, folder check, clean-up of broken folders, action on
  the duplicates, Creator build, Copier run, Review scan, count of what is new
  and authors database update writes its log to
  `data/logs/<tool>/YYYY-MM-DD.log` while it runs: a line per event (a line
  per folder a rotation moves), as time, kind and message. When it ends, one
  line in `data/activity.jsonl` says how: the rotation's run number, what was
  moved, returned and set aside, what failed. With the window open, the
  leading monitor's playlist advancing to a new wallpaper, reaching its end or
  starting over goes in the journal too. Log files older than 30 days are
  deleted once at start-up, on a thread of their own, and the journal starts a
  new file past 2 MB, keeping one before it. `data/tracker.log` stays where it
  was. See [The journal and the log files](docs/configuration.md#the-journal-and-the-log-files) and
  [Troubleshooting](docs/troubleshooting.md#where-the-logs-are).
- `app/services/`, what the status line, the sidebar and Overview of the next
  steps will read. Nothing shows these yet:
  - `JobCenter` knows what is running, and which job leads (a rotation, then a
    copy or a build, then a Review scan). It gives a rate and time left only
    once the job's own progress has been measured.
  - `ActivityJournal` writes the journal and reads its newest entries from
    the end of the file.
  - `LogStore` writes the log files, reads their tail and sweeps them.
  - `Snapshot` keeps the counts: the reserve and what in it was never used,
    myprojects, the last run, the leading monitor, and the last review. They
    are read on a thread of their own, never on the window's, and each keeps
    its age, so a page can say "last known".
- `tests/test_services.py`: 183 checks. `--selfcheck` reports `app.services`.

### Changed

- The window makes its own look at the tracker and hands it to the Tracker
  tab, so the snapshot and the journal see the same one.

### Fixed

- **The count of never-used folders before a rotation is no longer short.**
  "Unique not-yet-used available" subtracted every folder the history
  remembers, including the ones used once and deleted since. So it came out
  short, and could warn that the history would reset when the rotation then
  did not. It is now counted by name, the way the rotation draws.

## [3.0.3] - 2026-09-28

The fourth step of the redesign: the kit's feedback — what reports work while
it runs, and what asks before anything is written. **Nothing you can see
changes**; the pages that come next are built from these.

### Added

- **`LogPanel`**, a job's log as a card: a line per event in three mono
  columns (time · kind · message), coloured by kind as the console is (moved
  and done ok, skip and dupe warn, fail and error err, the rest mid). It keeps
  the last 5 000 lines in a ring, filters to the problems (All / Problems),
  copies the selected lines or all of them, and follows the newest line only
  while you are at the bottom: scroll up to read and the lines stay put, even
  as the oldest leave. It closes to its header over 220 ms with the count of
  problems in a badge, and shows a live dot while its job runs.
- **`Toast`** and **`ToastHost`**: ok, info, warn and danger, with an action
  link and a close button, stacked in the page's bottom-right corner, at most
  four. A toast rises in over 180 ms and goes after 6 s; a danger toast stays
  until it is closed, and the pointer resting on any toast holds it.
- **`StatusLine`**, the line at the foot of every frame: running (a pulsing
  dot, a 150 px bar, the count and "Show"), idle, warn and error (with a link
  that does something about it). Short of room its words elide; its count
  never does.
- **`ConfirmDialog`** and **`FormDialog`**, over a scrim that covers the
  window, with no motion. A confirmation lists the steps it will take, or the
  very rows it will act on, grouped under headers whose box ticks or clears
  the whole group ("SAFE TO DELETE — 9 FOLDERS · 0 B"), long groups folded
  under "N more like these". Its footer counts what is ticked, the Danger
  button says the same number ("Delete 9 permanently") and is off with none,
  and a size that was not measured makes the total "at least …". In a
  destructive one Cancel is the default and has focus when it opens, so
  Enter cancels; Esc cancels either kind, and a cancelled one returns no rows.
  A form's Save stays off until every field is right, and a field says what
  is wrong once it has been touched. See
  [the kit](docs/development.md#the-kit).
- `LinkButton`, `Elided` (one line cut with an ellipsis) and `LiveDot`, which
  these share; `format.clock(..., seconds=True)` for a log line's time.
- The kit preview gains Feedback, and `--grab dialogs <folder>` saves each
  dialog open over a made-up page.
- `tests/test_kit_feedback.py`: 114 checks.

### Changed

- `theme.py` gains a 14 px type style for dialog titles and the component
  sizes of the log, toasts, the status line and dialogs; `animations.py`
  gains the toast's 180 / 120 ms.

## [3.0.2] - 2026-09-28

### Fixed

- **A start inside another app's sandbox no longer moves the data there.** A
  Store app's terminal — the Claude desktop app's, for one — runs what it
  starts inside that app's sandbox, where files and folders it creates under
  `%LOCALAPPDATA%` land in the app's private copy while reading as if they had
  gone to the real folder.
  The first start of 3.0.0 was a `--selfcheck` from such a terminal. It moved
  the data into Claude's copy, and the tray tracker, started by Task Scheduler,
  found the real folder empty, began a new one, and ran on it for three
  minutes; a window opened in that time showed the Rotator unset and no
  history. The data was copied to the real folder, verified file by file, and
  nothing was lost. Now a start that finds what it creates redirected — it makes
  a folder and looks for it among the apps' private copies — moves, creates and
  marks nothing, names the app in its `data:` line, and warns if that app holds
  a copy of the data folder. The move is left to the next start outside it.
  See [Where things live](docs/configuration.md#moved-out-of-the-program-folder-in-300).

## [3.0.1] - 2026-09-26

Programs the toolkit starts no longer run on its DLLs.

### Fixed

- **Wallpaper Engine no longer loads the build's Visual C++ runtime when a
  rotation restarts it.** In a PyInstaller build, the bootloader sets
  `_internal` as the process's DLL directory, and run-time hooks put `_internal`
  and `_internal\PySide6` at the front of `PATH`. Windows passes both on to
  every process the toolkit starts, and the DLL directory is searched before
  System32. On 26 September, Wallpaper Engine restarted after a rotation was
  running on `_internal\VCRUNTIME140.dll` and `VCRUNTIME140_1.dll`, and
  `build.cmd` could not replace them while it ran (robocopy ERROR 32). Every
  program the toolkit starts now goes through `app/external.py`: Wallpaper
  Engine, schtasks, ffmpeg, Explorer, and the browser or Steam for links. The
  DLL directory is cleared while each process is created, then put back
  (2 ms median). Every path into the bundle is left out of the child's
  environment. Checked on a build: the old code's restart loaded both DLLs from
  the build's `_internal`. After the fix both come from System32, and the
  engine's `PATH` begins with `C:\WINDOWS\system32`. `--selfcheck` reports this
  as `other programs`.
- **Opening a folder or a link no longer goes through the toolkit's own
  process.** `os.startfile` and `webbrowser` call `ShellExecute` in-process, so
  a program they start inherits an environment that cannot be cleaned. The
  authors dialog now opens folders with Explorer. The Review tab opens Steam
  and workshop pages with `cmd /c start`, in a clean child. The URL is quoted
  so that cmd.exe passes the `&`s in a workshop URL through.

## [3.0.0] - 2026-09-26

The data moves out of the program folder, and the Rotator's history can no
longer disappear without a word.

On 2026-09-20 a build run the wrong way emptied
`dist\WallpaperEngineToolkit\data`. The Steam key was noticed and put back; the
Rotator's history, with the runs of 12 and 19 September, was not. Nothing said
so, and the rotation of 26 September began a new history: "History: 1 runs".

### Changed

- **A built toolkit keeps its data in `%LOCALAPPDATA%\WallpaperEngineToolkit`**,
  not in `data\` beside the exe. The program folder is what a build replaces, an
  update overwrites and an uninstall deletes; nothing that happens to it can
  reach the data now. The first start moves the folder, once: every file is
  copied and compared with its original by size and SHA-256, and only then does
  the old `data\` go to the Recycle Bin. If anything fails, nothing is deleted,
  the old folder stays in use, and the next start tries again. `--selfcheck` and
  `tracker.log` say where the data is and whether it was just moved. A source
  run keeps `data\` beside `run_app.py`; `WALLPAPER_TOOLKIT_DATA` names any
  other folder. See [Where things live](docs/configuration.md#where-things-live).
- **Breaking:** a build older than 3.0.0 does not look there. Going back to one
  means copying the folder back first — see
  [Building](docs/building.md#updating-an-installed-copy).
- A source run keeps the Rotator's `config.json` and `history.json` in `data\`
  with everything else, no longer in `app/engines/data/`.

### Fixed

- **The Rotator's history is never lost quietly.** Each save writes the whole
  file under a temporary name that then replaces the old one, and keeps a
  snapshot in `history_backup/` (the newest 30). A missing `history.json` is
  put back from the newest snapshot; an unreadable one is renamed
  `history.unreadable-<time>.json`, never written over, and put back the same
  way. Before, either read as an empty history, and the next rotation saved it
  over the old one. The History tab and the question before a rotation say
  what happened, and a file that can be neither read nor renamed stops
  rotations until it can. See
  [the Rotator](docs/rotator.md#the-history-is-not-lost-quietly).
- A run with a key this version does not know no longer makes the whole history
  unreadable: the run is read and the key written back. Going back to an older
  version after a newer one had added a field lost every run that way.
- An unreadable `config.json` is renamed `config.unreadable-<time>.json` before
  the Rotator's defaults are written, rather than overwritten by them.

## [2.2.3] - 2026-09-25

The third step of the redesign: the kit's data display — the fields, bars,
rings, cards, tables and empty states the pages are made of. **Nothing you
can see changes**; the Review gallery's preview loader moved into the kit and
works as before.

### Added

- **Formatting** in `app/ui/kit/format.py`, so every page writes numbers one
  way: counts with a no-break thousands space (`33 421`), sizes (`214 MB`,
  `1.1 GB`), durations (`4 min 12 s`, `14 min`, `≈6 min left`), the design's
  date styles (`19 Sep 12:44`, `Fri 09:10`, `Saturday 19 September, 13:44`),
  ratios (`4 / 201`, `4/201`, `412 of 1 000`), and the `≈` (estimated) and
  `~` (reconstructed) marks.
- **Kit components**, named as in the design, each with its states:
  `PathField` (empty, compact with the path elided from the left, invalid,
  disabled; a drop target; the folder checked on a worker thread),
  `TagSelect` (the Creator's 25 tags as pills and a four-column popup, and a
  per-clip mode: follows the batch, own tags, or none), `ProgressBar` and
  `ProgressRing`, `StatCard`, `MonitorCard` (compact and detail, filled from a
  `MonitorView`), `Table` with `TableModel`, group rows, sorting and its
  toolbar, summary and footer bars, `ListRow` and `RowList`, `Thumb`,
  `EmptyState` (with a drop-zone variant), `StepList` and `ActivityLine`. See
  [the kit](docs/development.md#the-kit).
- **Tables hold 33 000 rows**: the model keeps indices rather than rows (it
  builds in about 4 ms), and the table paints only the rows on screen, a
  whole row per call, with about fifteen calls into Qt per row, so another
  thread busy in Python does not stall scrolling.
- **Local previews** (`preview.gif`, `.jpg`, `.png` in a wallpaper folder) are
  read off the GUI thread, for the rows on screen only, and kept as small
  stills in `data/thumbs/local/`, keyed by the preview's path, time and size.
- The kit preview (`tools\kit_preview.py`) gains Fields, Progress, Cards,
  Tables (33 000 made-up rows to scroll) and Empty states; its previews are
  painted, never read from your library.
- `tests/test_kit_data.py`: 169 checks, among them that nothing touches the
  file system on the GUI thread while a table of thumbnails is on screen.

### Changed

- The Review gallery's `ThumbLoader` lives in `app/ui/kit/thumbs.py` now; the
  gallery imports it from there. The self-check also reports the kit.
- `theme.py` gains the tokens, type styles and component sizes these use.

## [2.2.2] - 2026-09-24

The second step of the redesign: the kit's controls exist, with every state,
and nothing in the app uses them yet. **Nothing you can see changes**; this is
for the pages that come next.

### Added

- **Kit controls** in `app/ui/kit/`, named as in the design: `AccentButton`,
  `SecondaryButton`, `DangerButton`, `GhostButton` (and its outlined header
  variant), `IconButton`; `TextInput`, `SpinBox`, `Dropdown`; `Checkbox`,
  `Toggle`, `SegmentedControl`, `Pagination`; `Chip` in its fourteen variants;
  `GlassPanel`, `Overline`, `CardTitle`, `Callout`, `MetricStrip`. Each has the
  design's five states. The focus ring shows only when the keyboard brought
  focus there, a button's fill eases over 140 ms (and changes at once with
  Windows' animations off), and shadows and rings are drawn outside the box
  without moving it. A `DangerButton` is never a dialog's default button, so
  Enter cannot delete. See [the kit](docs/development.md#the-kit).
- The kit preview (`tools\kit_preview.py`) shows them all, laid out like the
  design system's Buttons, Inputs, Selection and Chips pages, and Panels.
- `tests/test_kit_controls.py`: 95 checks.

### Changed

- `theme.py` gains the tokens the controls use (the tinted edges of chips,
  callouts and panels, a neutral callout ground, two type styles) and the
  component sizes, so no kit module holds a number of its own.

## [2.2.1] - 2026-09-23

### Fixed

- **An unset Rotator folder no longer means the folder the app was started
  from.** With the duplicates folder left empty, its default, the Duplicates
  tab listed the working directory's subfolders. For the built exe that is
  usually the install folder: `data\` (the authors database, the Steam key,
  the tracker's history) and `_internal\`. **Delete all** deleted them after a
  plain "delete 2 folder(s)?". An empty reserve was as bad: the rotation
  started, and with more to pick than the reserve held it carried `data\` and
  `_internal\` into `myprojects`. Both were reproduced on 2.1.1 in a stand-in
  install folder, and 2.2.0 left that code as it was. Now an empty or relative
  folder is *not set*. Its list says so and shows nothing, the Duplicates
  buttons stay off, and a rotation will not start until all three folders are
  set. The functions that delete and move refuse on their own as well. See [Duplicates](docs/rotator.md#duplicates).
- **Move & replace → reserve** refuses when the duplicates folder is the
  reserve itself. Replacing used to delete the very folder it was about to move.
- The Duplicates confirmation now names the folder it deletes from, and for a
  move, the reserve it replaces into.

## [2.2.0] - 2026-09-23

The first step of the redesign: the design system becomes code. No screen is
restructured yet; the tabs keep their layout and take on the new look.

### Changed

- **The whole app moves to the new dark "glass" palette.** A radial gradient
  behind the window, translucent panels over it, and every standard control —
  buttons, fields, spin and combo boxes, check boxes, lists, headers, scroll
  bars, menus and tool tips — drawn from one stylesheet generated from the
  design's tokens. Secondary text is lighter than before (the design holds
  captions to 4.5:1 on a panel), and the default text is the design's 12.5 px.
- **Buttons carry drawn icons instead of Unicode glyphs** (Start, Build,
  Cancel, Stop, Rescan), in the colour of their text, and greyed with it when
  disabled.
- Drop-down lists open below their box, as the design's do, rather than over
  it; and ticked rows in lists (the cleanup dialog's folders) use the same
  check box as everywhere else.
- **Motion is retimed to the design's three durations** — 90, 140 and 220 ms —
  on its one curve. Progress bars ease over 220 ms, pages cross-fade over 140.
- **Windows' own "Animation effects" switch is honoured.** With it off, the
  app's transitions become instant changes.

### Added

- The design's 26 icons, and the six glyphs its screens draw outside the set,
  kept in the code as SVG: nothing new to bundle.
- `tools/kit_preview.py`, a development window that draws the design system —
  colours, type, spacing, radii, shadows, icons and the live loops — from the
  app's own code, with `--grab` to save a section as a picture. See
  [Look and feel](docs/development.md#look-and-feel).
- `--selfcheck` reports whether the build can draw SVG, which the check boxes'
  ticks and the spin arrows now depend on.

### Removed

- **The unused light palette.** The design is dark only; its token names say
  what a colour is for, so a light one can be added back without touching the
  UI.

## [2.1.1] - 2026-09-22

### Removed

- **`WallpaperEngineToolkit.spec`.** Nothing read it — `build.cmd` passes its
  arguments to PyInstaller directly — and PyInstaller rewrote it in the project
  root on every build, which left the checkout showing a change after each
  one. It was also the one way to build around `build.cmd`'s protection of
  `dist\...\data`: `pyinstaller WallpaperEngineToolkit.spec` builds straight
  into `dist\` and empties it first. See
  [Why there is no spec file](docs/building.md#why-there-is-no-spec-file).

### Changed

- `build.cmd` has PyInstaller write its spec into `build\` (`--specpath`), and
  hands it absolute paths, so a build leaves the source tree untouched. Checked
  with a full build: the icon, the version resource and the bundled ffmpeg all
  land where they did.

## [2.1.0] - 2026-09-21

### Removed

- **Everything MongoDB.** The authors have lived in `data/authors.sqlite` since
  2.0.0 and the move is done, so what carried it is gone:
  `tools/import_authors_from_mongo.py`, `app/engines/authors_db.py`,
  `mongo_srv.py` (resolving `mongodb+srv` through Windows), `migration.py` (the
  identifier re-keying), their three test files, and `pymongo` and `dnspython`
  from `requirements.txt`. The app stopped using any of it in 2.0.0; this is the
  code catching up. Coming from a version before 2.0.0 means going through
  [2.0.1](https://github.com/Nykolyn/wallpaper-engine-toolkit/releases/tag/v2.0.1)
  first — its import tool is the way across.
- `SteamClient.resolve_vanity` and `resolve_vanities`, which only the re-keying
  called.
- The `WET_TEST_CLUSTER` variable, and with it the "Environment variables"
  section of [Configuration](docs/configuration.md), which held nothing else.

### Fixed

- The link from [Rotator](docs/rotator.md) to the Tracker's
  [What neither can see](docs/tracker.md#what-neither-can-see) pointed at the
  section's old name and went nowhere.

## [2.0.1] - 2026-09-21

### Added

- **How to update an installed copy**, in
  [Building](docs/building.md#updating-an-installed-copy): stop the tracker,
  keep the build being replaced, build, selfcheck, start the tracker — and how
  to go back. Written from the 1.2.1 → 2.0.0 update of a live install, where
  all 365 files in `data\` came through the build untouched.

### Fixed

- The selfcheck example in [Building](docs/building.md#checking-a-build) now
  matches what a 2.0.0 build prints, version line and all, and says why a 404
  from the preview host is a pass.
- `app/secrets.py` no longer describes the MongoDB connection string as
  something the app uses; only the import tool reads it now.

## [2.0.0] - 2026-09-21

### Changed

- **The authors database is a file now, not a MongoDB server.** The Review tab
  keeps its authors in `data/authors.sqlite`, made the first time it is needed.
  There is nothing to set up: no Atlas account, no cluster, no connection
  string, no VPN workaround — press **Scan** on a fresh install and it works.
  Opening it takes 5 ms where reaching the server took 1.3 s, and looking up a
  week's 616 authors takes 11 ms. See
  [Authors database](docs/authors-database.md).
- **Only what the review uses is kept**: the key (steamID64, or the vanity name
  for the few authors nothing could identify), the name, when they were found
  and when you last visited. `favorite`, `reviewedFavorites`, `newWallpapers`,
  `referenceLink`, `creator`, `_id` and `__v` belonged to the old web app and
  are gone. Times are stored with their zone written on them, which retires the
  three-hour trap of Mongo's zoneless UTC.
- **A write is all or nothing.** Every change the review plans goes in one
  transaction; if any part of it fails — an author filed under a key someone
  else already has, a record that is no longer there — none of it is written.
- **The Steam Web API key is optional.** Without one the tab works and says,
  plainly, what it cannot see: a banner under the toolbar (with **Add a key…**,
  and **Hide**), *list incomplete* on every author counted without a key, and a
  warning — with **Cancel** as the default — before a visit date is written from
  such a list, because that moves the date past the mature wallpapers Steam
  left out. Keyless scans take author names from the cache rather than fetching
  a page per author, which would be three minutes a week. See
  [What a Steam Web API key is for](docs/review.md#what-a-steam-web-api-key-is-for).
- **The toolbar's "Steam and database…" is two buttons**: **Steam key…** and
  **Authors database…**.
- **`build.cmd` never lets PyInstaller near `dist\...\data`.** It builds into
  `build\stage` and mirrors the result into `dist\` with the live `data`
  folder excluded from both the copy and the purge, so a failed build cannot
  delete anything in it. It also refuses to start while the toolkit is running.
  See [Building](docs/building.md#what-the-build-script-does-around-pyinstaller).
- `pymongo` and `dnspython` are no longer in the built app. They stay in
  `requirements.txt` for one release, for the import tool below.

### Added

- **Backups after every change.** A snapshot of the whole database — gzipped
  JSON, about 1 MB, readable without this app — is written, read back and
  counted after each write, and a line in `journal.jsonl` records every row
  the change touched, as it was and as it became. Snapshots are pruned to the
  last ten, one a day for a week, one a week for a month and one a month for a
  year. See [Backups](docs/authors-database.md#backups).
- **A second copy somewhere else.** **Authors database…** can name a second
  folder — another drive, or one a cloud client syncs — and every snapshot is
  copied there too. Off until chosen; an unreachable folder never stops a write,
  and the tab says the copy was not made.
- **Restoring a backup** from the same dialog, with both counts shown before
  anything is replaced and the current state snapshotted first. A damaged
  database file is detected when it is opened, set aside rather than deleted,
  and the tab offers the backups straight away.
- `tools/import_authors_from_mongo.py` — the one-time move from the MongoDB
  collection: a fresh dump, kept beside the backups; converted; written in one
  transaction; and checked row by row against the dump. The collection is only
  read. See [Coming from the MongoDB version](https://github.com/Nykolyn/wallpaper-engine-toolkit/blob/v2.0.0/docs/authors-database.md#coming-from-the-mongodb-version).

### Fixed

- **Pressing Update twice tried to create the same authors again.** A card
  stayed "new" after its author had been written, so the next plan created them
  a second time. Written changes are now applied to the cards themselves.

### Removed

- The MongoDB connection string field, its **Test** button and the **Take the
  connection string from a .env file…** button, with the `WET_DB_CLUSTER` and
  `WET_SERVER_ENV` variables they read.

## [1.2.1] - 2026-09-20

### Fixed

- **"Count what is new" failed with "Signal source has been deleted".** One
  press after a scan and the tab printed that in red instead of counting
  anything. The engine was given the scan's own worker thread to report
  progress through, and a worker is deleted the moment it finishes — so the
  next thing to report progress was reporting to something that no longer
  existed. Progress goes through the tab now, which is what owns the workers
  and outlives all of them. Introduced in 1.2.0.

## [1.2.0] - 2026-09-20

### Added

- **Choose what to review.** The `new` folder was written into the code; it is
  a box in the toolbar now, filled from Wallpaper Engine's own `config.json`
  every time the tab opens, so a folder made this morning is in the list this
  afternoon. Besides the folders by name there are three that cross them: **all
  folders**, **not in any folder**, and **everything you have**. The middle one
  exists because a folder is not the library — a wallpaper subscribed to last
  night and not yet filed was unreachable before. The choice is remembered. See
  [What gets reviewed](docs/review.md#what-gets-reviewed).
- **A card says what a wallpaper is and what it costs.** Scene, Video, Web,
  Application and Preset each have their own colour and glyph, and a download of
  **a gigabyte or more is amber**. All three facts used to be one grey line of
  prose under the title, read last if at all — and a 6 MB scene and a 1.4 GB
  video are not the same decision. See
  [What it is, and what it costs](docs/gallery.md#what-it-is-and-what-it-costs).

### Changed

- **A selected card is marked by its border, not by its fill.** It used to turn
  solid blue while its title and its facts kept the greys they were chosen for,
  which left the size and the date all but invisible on the one card you were
  looking at. The marks over a subscribed card's picture also stay bright
  through the dimming, and "new" and "subscribed" are no longer both green.
- **Counting what is new is faster, and asks less.** The requests go out
  through the Steam client's own pool instead of one after another — 17.9 s for
  the 85 authors of an ordinary week — the workshop folder is read once for the
  whole count rather than once per author, and what you used to own is not
  asked at all. That question is worked out on a thread when you **open** an
  author, where the answer is actually looked at: 0.02 s for the first gallery
  and nothing for every one after it.

### Fixed

- **"new" no longer sits on wallpapers you have had before.** The mark was
  painted from "published since your last visit", which is true of every card
  in a gallery — so a wallpaper downloaded, kept and deleted twice still called
  itself new. It now means what it says: this machine has never had it. The
  record that was missing is **Wallpaper Engine's own folders**, which remember
  an id for ever. A wallpaper dropped without ever being copied leaves nothing
  in the local libraries, and 14 915 ids on the machine this was built against
  are exactly that — against 425 the copies index knew about. Of one author's
  29 offered wallpapers, 11 turn out to be ones already seen and dropped. Until
  the question has been asked, a card claims neither answer. See
  [Whether you have had a wallpaper before](docs/review.md#whether-you-have-had-a-wallpaper-before-is-asked-separately).

## [1.1.0] - 2026-09-19

### Added

- **A rotation rebuilds Wallpaper Engine's playlist and starts it over.** No
  more opening the playlist after a rotation to clear out what went back to the
  reserve and add what came in. The playlist is found by what is in it, never
  by its name — any playlist, saved or running on a monitor, made mostly of the
  folders the rotation takes back — so renaming it or keeping a saved twin
  breaks nothing. It is refilled with everything now in `myprojects`, keeping
  its name, settings and anything it holds from elsewhere, and the monitor
  playing it starts a fresh pass. Wallpaper Engine is closed for the move the
  way its tray's Quit closes it and started again with the arguments it had —
  a few seconds without wallpapers — and it comes back whatever became of the
  rotation. Both files it rewrites are copied to `data/playlist-refresh/`
  first. On by default; a checkbox on the Rotator tab turns it off. See
  [Wallpaper Engine's playlist](docs/rotator.md#wallpaper-engines-playlist).

### Changed

- **The folder on screen moves too.** With Wallpaper Engine closed for the
  rotation, nothing in `myprojects` is held open while the folders move.

## [1.0.0] - 2026-09-18

### Added

- **Versions.** The toolkit has a version — 1.0.0 is the first — shown in
  the window title, by `--version`, and on the exe's Details tab. Every change
  that reaches `main` raises it and gets a section here, and merging it tags
  `vX.Y.Z` and publishes a GitHub release with that section as its notes. See
  [Versions](CONTRIBUTING.md#versions).
- **Hang logs.** If the window or the tray stops answering for five seconds,
  the stack of every thread goes to `data/window-hangs.log` or
  `data/tracker-hangs.log`, written while it is still stuck.
- `--tab NAME` opens the window on a given tab.
- `app/engines/steam_paths.py` — locates Steam, its libraries, and Wallpaper
  Engine within them.
- Documentation covering every tab and how the pieces fit together, under
  [`docs/`](docs/).
- **Tags for built wallpapers.** The Creator writes Wallpaper Engine's genre
  tags into each `project.json`, set for a whole batch and overridable per clip.
  A card follows the batch until it is given tags of its own, and "deliberately
  untagged" is a state distinct from "not decided". The dialog offers the 25
  tags Wallpaper Engine uses and takes free text for anything else.

### Changed

- **The Tracker looks when Wallpaper Engine writes, not every 30 seconds.**
  `playliststate.bin` is rewritten at every wallpaper change, so a change now
  reaches the count within a second or so, together with the countdown ring,
  and wallpapers skipped in a hurry are no longer lost between two looks. A
  look costs about 4 ms instead of 50, and `data/tracker.json` is written only
  when something in it changed — it used to be rewritten ~2900 times a day. A
  safety check every five minutes remains ("Also check every" on the tab); the
  old "Poll every" setting is gone. Without a readable state file the tracker
  falls back to looking every 30 seconds. See
  [When it looks](docs/tracker.md#when-it-looks).
- **A random playlist is counted from Wallpaper Engine's own record of the
  pass**, not from file handles and access times. It sees web wallpapers,
  keeps counting across time the tray was not running, and withdraws credits
  that access times got wrong — which made "Playlist finished" arrive a
  wallpaper early. Sorted playlists are counted as before. See
  [Wallpaper Engine's own record](docs/tracker.md#wallpaper-engines-own-record).
- **The toolkit window is its own program when opened from the tray**, at
  normal priority. Ending a frozen window used to end the tracker with it, since
  they were one process. A second click, or a second launch of the exe, brings
  the open window forward instead of starting another. Its Tracker tab looks
  for itself, on the tray's schedule — about 4 ms a look, taken only when
  Wallpaper Engine writes.
- **Renamed to Wallpaper Engine Toolkit** (from "Wallpaper Suite"). The window
  title, the built executable and the logon task all carry the new name.
  An existing autostart entry registered under the old name is migrated on the
  first run — see [Autostart](docs/tracker.md#starting-with-windows).
- **Folder defaults are detected instead of assumed.** Steam's own registry
  entry and `libraryfolders.vdf` are read to locate Wallpaper Engine, its
  `myprojects` folder and the workshop content folder, so a first run on any
  machine arrives with the right paths already filled in. Folders that cannot
  be derived — where you keep clips, where you keep previews — now start empty
  and ask, rather than pointing somewhere that does not exist.
- **The MongoDB cluster is configuration, not source.** `uri_from_env_file()`
  takes the cluster host from `DB_CLUSTER` in the `.env` it reads, or from the
  `WET_DB_CLUSTER` environment variable.

### Removed

- **The preview-matching Creator.** There were two creator tabs: one that
  required a preview image per clip and skipped the clips without, and one that
  rendered the preview from the video. The second was doing all the work, so the
  first is gone and the second has taken the name **Creator**.

  Output is unchanged — folder naming and the `project.json` shape were already
  shared between them, so wallpapers built before and after are
  indistinguishable. Settings move from the `autocreator` section of
  `data/suite.json` to `creator` on first start.

### Fixed

- **The window froze during a Review** — while counting what was new and
  clicking through authors. Every call from Python into Qt waits for Python's
  global lock whenever another thread is busy in Python, and the gallery's
  animation made hundreds of those calls a second. Frames are now decoded and
  scaled by Qt alone, the animation pauses itself when the window falls behind,
  and the interpreter hands the lock over ten times sooner. On a real page with
  a busy thread beside it the window went from never answering to at most 4 ms
  late. See [Gallery](docs/gallery.md#and-never-at-the-windows-expense).
- **The gallery kept every preview it had ever shown in memory** — 945 MB after
  ninety authors. It keeps the page on screen, and stays at 150–200 MB.
- Turning a page no longer leaves the previous page's downloads queued ahead of
  the one on screen.
- "Count what is new" and a click on an author it had not reached yet no longer
  fetch the same author twice at once.
- Noticing a wallpaper subscribed elsewhere no longer lists Steam's workshop
  folder on the GUI thread every four seconds.
- **No genre is hard-coded any more.** Every wallpaper this tool built came out
  tagged `Girls`, a literal inherited from the tool the engine grew out of. It
  was right for one library and wrong for every other. Nothing is tagged now
  unless you ask for it.

[Unreleased]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.13.0...HEAD
[4.13.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.12.0...v4.13.0
[4.12.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.9...v4.12.0
[4.11.9]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.8...v4.11.9
[4.11.8]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.7...v4.11.8
[4.11.7]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.6...v4.11.7
[4.11.6]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.5...v4.11.6
[4.11.5]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.4...v4.11.5
[4.11.4]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.3...v4.11.4
[4.11.3]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.2...v4.11.3
[4.11.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.1...v4.11.2
[4.11.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.11.0...v4.11.1
[4.11.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.10.4...v4.11.0
[4.10.4]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.10.3...v4.10.4
[4.10.3]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.10.2...v4.10.3
[4.10.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.10.1...v4.10.2
[4.10.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.10.0...v4.10.1
[4.10.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.9.1...v4.10.0
[4.9.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.9.0...v4.9.1
[4.9.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.8.3...v4.9.0
[4.8.3]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.8.2...v4.8.3
[4.8.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.8.1...v4.8.2
[4.8.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.8.0...v4.8.1
[4.8.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.7.1...v4.8.0
[4.7.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.7.0...v4.7.1
[4.7.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.6.0...v4.7.0
[4.6.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.5.1...v4.6.0
[4.5.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.5.0...v4.5.1
[4.5.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.4.1...v4.5.0
[4.3.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.3.0...v4.3.1
[4.3.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.2.0...v4.3.0
[4.2.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.1.4...v4.2.0
[4.1.4]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.1.3...v4.1.4
[4.1.3]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.1.2...v4.1.3
[4.1.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.1.1...v4.1.2
[4.1.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.1.0...v4.1.1
[4.1.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.0.2...v4.1.0
[4.0.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.0.1...v4.0.2
[4.0.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.0.0...v4.0.1
[3.23.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.23.1...v3.23.2
[3.23.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.23.0...v3.23.1
[3.23.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.22.0...v3.23.0
[3.22.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.21.0...v3.22.0
[3.21.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.20.0...v3.21.0
[3.20.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.19.1...v3.20.0
[3.19.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.19.0...v3.19.1
[3.19.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.18.4...v3.19.0
[3.18.4]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.18.3...v3.18.4
[3.18.3]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.18.2...v3.18.3
[3.18.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.18.1...v3.18.2
[3.18.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.18.0...v3.18.1
[3.18.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.17.1...v3.18.0
[3.17.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.17.0...v3.17.1
[3.17.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.16.0...v3.17.0
[3.16.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.15.0...v3.16.0
[3.15.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.14.0...v3.15.0
[3.14.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.13.0...v3.14.0
[3.13.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.12.2...v3.13.0
[3.12.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.12.1...v3.12.2
[3.12.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.12.0...v3.12.1
[3.12.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.11.0...v3.12.0
[3.11.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.10.0...v3.11.0
[3.10.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.9.0...v3.10.0
[3.9.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.8.0...v3.9.0
[3.8.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.7.0...v3.8.0
[3.7.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.6.0...v3.7.0
[3.6.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.5.0...v3.6.0
[3.5.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.4.1...v3.5.0
[3.4.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.4.0...v3.4.1
[3.4.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.3.0...v3.4.0
[3.3.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.0.3...v3.1.0
[3.0.3]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.0.2...v3.0.3
[3.0.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.0.1...v3.0.2
[3.0.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.0.0...v3.0.1
[3.0.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.2.3...v3.0.0
[2.2.3]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.2.2...v2.2.3
[2.2.2]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.2.1...v2.2.2
[2.2.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.2.0...v2.2.1
[2.2.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.1.1...v2.2.0
[2.1.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.1.0...v2.1.1
[2.1.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.0.1...v2.1.0
[2.0.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v2.0.0...v2.0.1
[2.0.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v1.2.1...v2.0.0
[1.2.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/releases/tag/v1.0.0

[4.0.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v3.23.2...v4.0.0

[4.4.0]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.3.1...v4.4.0

[4.4.1]: https://github.com/Nykolyn/wallpaper-engine-toolkit/compare/v4.4.0...v4.4.1
