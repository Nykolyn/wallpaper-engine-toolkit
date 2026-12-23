"""Background tracker — the counter as a tray icon.

The playlist advances whether or not the toolkit window is open, so the count is
only trustworthy if something keeps polling. This is that something: a tray
icon drawn as the app's mark filling up to the next wallpaper change
(`tray_icon`), a tooltip with the per-monitor count, a menu
that says in words what the icon says (`tray_menu`, `tray_words`), and a balloon
the moment a playlist has been shown end to end — which is the cue to run the
next rotation. Clicking the icon opens the toolkit window on its Tracker page —
as a program of its own, so the tray keeps counting whatever the window does,
and when it is closed.

Started with ``WallpaperEngineToolkit.exe --tracker`` (or ``run_tracker.cmd``), and by
Windows itself when autostart is on.

**Kept light.** This process starts from a logon task at below-normal CPU and
low disk priority, and lives all day. It draws no stylesheet, imports none of
the kit, and its GUI thread never touches the wallpaper disks: the menu reads
two small files in the data folder when it opens, and nothing it does waits on
``schtasks`` (the old menu asked it for the autostart switch every time it was
rebuilt, and the hang log caught that taking 29 seconds).
"""
from __future__ import annotations

import ctypes
import os
import sys
import time
import traceback
from ctypes import wintypes
from datetime import datetime

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from . import theme, tray_words as words, window_instance
from .branding import DISPLAY_NAME
from .favorites_service import FavoritesService
from .hang_watch import HangWatch
from .quit_request import QuitListener, tracker_server_name
from .engines.favorites import mark_key
from .engines.tracker import FALLBACK_SECONDS, TIME_FMT, Progress, app_data_dir, pick_primary
from .engines.wallpaper_meta import folder_of
from .engines.wallpaper_timer import Countdown, WallpaperTimer, display_rects, monitor_map
from .settings import Settings
from .tracker_feed import TRAY_MUTEX, TrackerFeed, heartbeat_setting
from .tray_icon import FINISHED, UNKNOWN, SIZES, fill_edges, step, tray_icon
from . import tray_options
from .engines import player
from .tray_menu import (NEXT, OPEN, PAUSE, QUIT, REVIEW, ROTATE, SETTINGS, WIDGET, WIDGET_VISIBLE,
                        TrayMenu, build_model)
from .widget_options import chosen_profiles, set_option


# A windowed build has no console, so a start that goes wrong leaves no trace.
# Every launch writes here instead — the file is the answer to "why was there no
# tray icon after I logged in?".
LOG_PATH = app_data_dir() / "tracker.log"
LOG_KEEP_LINES = 300

# The shell launches Run entries while it is still starting, so the notification
# area can briefly not exist. Wait for it rather than giving up on the icon.
TRAY_WAIT_SECONDS = 120
TRAY_POLL_SECONDS = 2

# The countdown moves once a second. The playlist count is looked at when
# Wallpaper Engine rewrites its files — see TrackerFeed.
CLOCK_TICK_MS = 1000
# A restart found later than this (the tray was not running) is not news any more.
RESTART_NOTICE_SECONDS = 15 * 60
# How often the service is asked to read Steam's list of favorites. It leaves one that is
# less than a day old alone; Steam is often not up yet a minute after logon. After a read
# that failed the service waits an hour, which an ask on the hour would just miss.
FAVORITES_FIRST_SECONDS, FAVORITES_EVERY_SECONDS = 60, 3660
# The icon's fill is the time to the next wallpaper change, which moves by the
# second, so the icon is redrawn only when the fill crosses one of
# ``tray_icon.FILL_STEPS``: whole pixels of the largest size, a new icon every
# fourteen seconds or so on a 10-minute delay, never one a second.

# What a balloon was about, for what a click on it should open.
BALLOON_FINISHED, BALLOON_RESTARTED, BALLOON_RESTORE = "finished", "restarted", "restore"
BALLOON_PLAYER = "player"           # Pause or Next with Wallpaper Engine not running


def log(message: str) -> None:
    """Append one line to data/tracker.log, trimming it when it grows."""
    from .data_location import _exclusive

    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}\n"
    try:
        # The window and tray can restart together; neither may overwrite the other's line.
        with _exclusive("Local\\WallpaperEngineToolkitTrackerLog"):
            previous = ""
            if LOG_PATH.exists():
                previous = LOG_PATH.read_text(encoding="utf-8", errors="replace")
            lines = (previous + line).splitlines(keepends=True)[-LOG_KEEP_LINES:]
            LOG_PATH.write_text("".join(lines), encoding="utf-8")
    except OSError:
        pass


def _seconds_since(stamp: str) -> float:
    """Seconds since a tracker timestamp; very large when it cannot be read."""
    try:
        return (datetime.now() - datetime.strptime(stamp, TIME_FMT)).total_seconds()
    except (TypeError, ValueError):
        return float("inf")


def screen_for_monitor(rect, screens):
    """Match WE's native rectangle to a Qt screen without scaling its Windows origin."""
    if rect is None:
        return None
    left, top, right, bottom = rect
    for screen in screens:
        box, dpr = screen.geometry(), screen.devicePixelRatio()
        if (box.x() == left and box.y() == top
                and abs(round(box.width() * dpr) - (right - left)) <= 2
                and abs(round(box.height() * dpr) - (bottom - top)) <= 2):
            return screen
    return None


class TrackerTray:
    """Follows Wallpaper Engine in the background and renders the result into the tray."""

    def __init__(self, app: QApplication, quit_listener: QuitListener | None = None,
                 *, show_widget: bool = False):
        self.app = app
        self.settings = Settings.load()
        self.widget = None
        self.widgets = {}
        self._widgets_active = False
        self._metadata = None
        self._widget_enabled = self.settings.get("widget", "enabled", False)
        self.results: list[Progress] = []
        self.completed: set[str] = set()
        self.restarts_told: set[str] = set()
        self._restore_guard = None          # pass_restore.AutoGuard, made on first use
        self._restore_worker = None
        app.aboutToQuit.connect(self._finish_restore)
        self.favorites = FavoritesService()
        app.aboutToQuit.connect(self.favorites.stop)
        self._poll_favorites = False        # every other tick
        self._read_favorites_at = time.monotonic() + FAVORITES_FIRST_SECONDS
        self._read_failure = ""             # why the last read failed, as logged
        self._refusals: dict[str, str] = {}         # why, by folder
        self._clicked: dict[str, str] = {}          # the widget a folder's heart was last clicked in
        self.countdowns: dict[str, Countdown] = {}
        self._icon_key = None
        self._clock_failed = False
        self._following: bool | None = None
        self._balloon: str | None = None

        # The count and the countdown follow the same two files, which the
        # feed's worker reads (see TrackerFeed). The count does not wait on the
        # countdown's tick, though: that tick reads other processes' windows and
        # memory, and if it ever fails the count must carry on regardless.
        self.clock: WallpaperTimer | None = None
        self.feed = TrackerFeed(self.settings.get("tracker", "we_config", None),
                                heartbeat_setting(self.settings))
        self.feed.updated.connect(self._on_update)
        self.feed.config_changed.connect(self._build_clock)
        self.feed.failed.connect(log)
        self.feed.noted.connect(log)
        self._build_clock()
        self.favorites.refused.connect(self._refusals.__setitem__)
        self.favorites.mark_changed.connect(self._play_favorite)
        self.favorites.changed.connect(self._render_widget)
        self.favorites.read_failed.connect(self._on_favorites_read)
        self.favorites.read_done.connect(self._on_favorites_read)

        self.icon = QSystemTrayIcon(tray_icon(UNKNOWN))
        self.icon.setToolTip(DISPLAY_NAME)
        self.icon.activated.connect(self._on_activated)
        self.icon.messageClicked.connect(self._on_message_clicked)

        self.menu = TrayMenu()
        # Built as it opens, so what it says is never half a minute old, and the
        # two files it reads are read only when somebody looks.
        self.menu.aboutToShow.connect(self._rebuild_menu)
        self.menu.chosen.connect(self._on_chosen)
        self.icon.setContextMenu(self.menu)
        self.icon.show()

        # The installer asks before it replaces or removes the program
        # (`--quit`, see quit_request): the same as Quit in the menu.
        self.quit_listener = quit_listener or QuitListener()
        self.quit_listener.requested.connect(self._on_quit_requested)
        self.quit_listener.widget_requested.connect(self._set_widget_visible)
        if show_widget:
            self._set_widget_visible(True)

        self.clock_timer = QTimer()
        self.clock_timer.timeout.connect(self._tick_clock)
        self.clock_timer.start(CLOCK_TICK_MS)

    def _build_clock(self):
        if not self.feed.config_path:
            self.clock = None           # until the feed's worker finds config.json
            return
        # It follows the feed's copy of the files rather than stat'ing them
        # itself: they are on the wallpaper disk, and this is the GUI thread.
        self.clock = WallpaperTimer(self.feed.config_path, files=self.feed.files,
                                    follow_files=False)
        self.clock.log = log            # whether Wallpaper Engine's own timer was found

    # ------------------------------------------------------------- polling
    def _on_update(self):
        self.results = self.feed.results
        if self.feed.following != self._following:
            self._following = self.feed.following
            log("tracker: following Wallpaper Engine's playliststate.bin"
                if self._following else
                f"tracker: no readable playliststate.bin — looking every "
                f"{FALLBACK_SECONDS} s instead")
        self._announce_completions()
        self._render_icon()
        self._render_widget()

    def _tick_clock(self):
        """Advance every monitor's countdown by a second and redraw if it shows."""
        try:
            self.countdowns = self.clock.tick() if self.clock is not None else {}
        except Exception:                          # noqa: BLE001
            # The countdown reads other processes' windows through ctypes; if
            # that ever fails the playlist count must carry on regardless.
            if not self._clock_failed:
                self._clock_failed = True
                log("countdown failed, fill disabled:\n" + traceback.format_exc())
            self.countdowns = {}
        # With no widget on the desktop there is no mark to see, and the service sleeps.
        shown = any(widget.isVisible() for widget in self.widgets.values())
        self._poll_favorites = shown and not self._poll_favorites
        if self._poll_favorites:
            self.favorites.poll()
        if shown and time.monotonic() >= self._read_favorites_at:
            self._read_favorites_at = time.monotonic() + FAVORITES_EVERY_SECONDS
            self.favorites.refresh()
        self._render_icon()
        self._sync_widget()

    def _favorite(self, progress: Progress) -> tuple[str, str, str] | None:
        """The folder of a monitor's wallpaper, its state, and why that is not known
        or was not changed. None: no folder to speak of. From memory alone."""
        current = getattr(progress, "current", None)
        path = folder_of(current or "")
        if not path.name:
            return None
        folder, note = str(path), ""
        state = self.favorites.state(folder)
        if state == "unknown":
            note = (f"The favorites cannot be read: {self.favorites.problem}" if self.favorites.problem else
                    "Steam's list has not been read" if self.favorites.loaded else "The favorites are being read")
        elif state.startswith("refused"):
            what = "Steam refused the change" if mark_key(folder)[0] == "steam" else "The change was not saved"
            note = f"{what}: {self._refusals.get(folder, '')}".rstrip(".")
        return folder, state, note

    def _on_favorites_read(self, failure: str = "") -> None:
        """A failure is one line in the log, not one every hour."""
        if failure and failure != self._read_failure:
            log(f"favorites: Steam's list was not read: {failure}")
        self._read_failure = failure

    def _set_favorite(self, key: str, folder: str, on: bool) -> None:
        """What a widget's heart or menu said. Its mark may have changed since the menu opened."""
        if self.favorites.value(folder) is (not on):
            self._clicked[folder] = key
            self.favorites.toggle(folder)

    def _play_favorite(self, folder: str, _how: str) -> None:
        widget = self.widgets.get(self._clicked.get(folder))
        if widget is not None:
            widget.play_favorite(folder)

    def _set_widget_visible(self, on: bool) -> None:
        self.settings.reload_if_changed()
        self.settings.set("widget", "enabled", on)
        self.settings.save()
        self._widget_enabled = on
        self._widgets_active = on
        self._render_widget()
        log("widget shown" if on else "widget hidden")

    def _profile_visibility(self, key: str, on: bool) -> None:
        if key == "default":
            self._set_widget_visible(on)
        else:
            set_option(self.settings, key, "enabled", on)
            self._render_widget()

    def _sync_widget(self) -> None:
        self.settings.reload_if_changed()
        on = self.settings.get("widget", "enabled", False)
        # A plain tracker logon honours the widget's separate startup switch.
        if on != self._widget_enabled:
            self._set_widget_visible(on)
        self._render_widget()

    def _render_widget(self) -> None:
        if not self._widgets_active:
            for widget in self.widgets.values():
                widget.hide()
            return
        mapped = monitor_map(self.feed.files.config)
        rects = getattr(self.clock, "rects", {})
        if not rects and mapped and self.settings.get("widget", "layout", "single") == "per_monitor":
            # Initial placement precedes the clock's first display refresh; this is Win32 only.
            rects = display_rects(mapped)
        monitors = list(dict.fromkeys([
            *rects, *(p.monitor for p in self.results), *self.countdowns,
            *(f"Monitor{entry['location']}" for entry in mapped.values()
              if isinstance(entry, dict) and isinstance(entry.get("location"), int))]))
        keys = chosen_profiles(self.settings, monitors)
        for key, widget in self.widgets.items():
            if key not in keys:
                widget.hide()
        primary = self._primary()
        paused = player.is_paused(self._engine_pid())
        running = self._engine_pid() is not None
        favorites = {p.monitor: mark for p in self.results if (mark := self._favorite(p)) is not None}
        for key in keys:
            if key not in self.widgets:
                from .desktop_widget import DesktopWidget
                screen = screen_for_monitor(rects.get(key), self.app.screens())
                widget = DesktopWidget(self.settings, profile_key=key, screen=screen)
                widget.settings_requested.connect(lambda: self.open_toolkit("Widget"))
                widget.visibility_changed.connect(lambda on, key=key: self._profile_visibility(key, on))
                widget.player_requested.connect(self._player)
                widget.favorite_requested.connect(lambda folder, on, key=key: self._set_favorite(key, folder, on))
                self.widgets[key] = widget
            widget = self.widgets[key]
            widget.paused, widget.running = paused, running
            widget.sync_settings()
            widget.render(self.results, self.countdowns, primary, self.feed.error or "", monitors,
                          self._metadata.data if self._metadata else None, favorites)
            widget.show()
        self.widget = self.widgets.get("default")
        if any(getattr(self.widgets[key], "mode", "compact") == "expanded" for key in keys):
            if self._metadata is None:
                from .widget_metadata import WidgetMetadata
                self._metadata = WidgetMetadata()
                self._metadata.updated.connect(self._render_widget)
                self.app.aboutToQuit.connect(self._metadata.stop)
            self._metadata.request(self.results)

    def _announce_completions(self):
        """Balloon once per playlist, when the last unseen item has been shown,
        and once when Wallpaper Engine starts a playlist over under the count."""
        for p in self.results:
            if (p.restarted_at and p.cycle_id not in self.restarts_told
                    and _seconds_since(p.restarted_at) < RESTART_NOTICE_SECONDS):
                self.restarts_told.add(p.cycle_id)
                if p.previous_finished:
                    # A pass that ran to its end. Wallpaper Engine may shuffle the
                    # next one as it draws the last wallpaper, so the finished
                    # cycle is never seen whole — this is then the only place
                    # the news can come from, and it must come once.
                    if p.previous_id not in self.completed:
                        self.completed.add(p.previous_id)
                        self._say_finished(p.monitor, int(p.restarted_from.split("/")[-1]))
                    continue
                if not self._restore_unasked(p):
                    self._say_restarted(p)
        for p in self.results:
            if p.total and p.seen >= p.total and p.cycle_id not in self.completed:
                self.completed.add(p.cycle_id)
                self._say_finished(p.monitor, p.total)

    def _say_finished(self, monitor: str, total: int):
        title, body = words.finished_balloon(monitor, total, words.rotation_batch(),
                                             words.never_used())
        self._say(BALLOON_FINISHED, title, body, tray_icon(FINISHED))

    def _say_restarted(self, p: Progress):
        title, body = words.restarted_balloon(p.monitor, p.seen, p.total)
        # Back at the start: the time to the next change is not known yet.
        self._say(BALLOON_RESTARTED, title, body, tray_icon(UNKNOWN))

    def _restore_unasked(self, p: Progress) -> bool:
        """Put back the pass Wallpaper Engine just threw away on `p.monitor`, a
        minute from now, where the Restore page's switch says to. True when it
        is going to: the balloon then tells how that went instead."""
        from .engines import pass_restore
        from .engines.tracker import TrackerState
        if self._restore_guard is None:
            self._restore_guard = pass_restore.AutoGuard()
        cycle = TrackerState.load().cycles.get(p.monitor)
        if not pass_restore.auto_enabled(self.settings, p.monitor, cycle):
            return False
        now = time.monotonic()
        if not self._restore_guard.allowed(p.monitor, now):
            log(f"restore: {p.monitor} was reset again within "
                f"{pass_restore.AUTO_WINDOW_S // 60} min of a restore — left as it is")
            return False
        self._restore_guard.mark(p.monitor, now)
        log(f"restore: {p.monitor} reset at {p.restarted_from}; restoring in "
            f"{pass_restore.AUTO_DELAY_S} s")
        QTimer.singleShot(pass_restore.AUTO_DELAY_S * 1000,
                          lambda m=p.monitor: self._start_restore(m))
        return True

    def _start_restore(self, monitor: str) -> None:
        from .engines import pass_restore
        if self._restore_worker is not None and self._restore_worker.isRunning():
            # Another monitor's restore is under way: this one waits its turn.
            QTimer.singleShot(30_000, lambda m=monitor: self._start_restore(m))
            return
        worker = self._restore_worker = pass_restore.RestoreWorker(monitor)
        worker.finished_restore.connect(self._on_restored)
        worker.start()

    def _finish_restore(self) -> None:
        """Before quitting: a restore under way gets to start Wallpaper Engine again."""
        worker = self._restore_worker
        if worker is not None and worker.isRunning():
            worker.wait()

    def _on_restored(self, result) -> None:
        from .services.activity import FILE_NAME, ActivityJournal
        log(f"restore: {result.message}")
        ActivityJournal(app_data_dir() / FILE_NAME).add(
            "tracker", "restore.clean" if result.ok else "restore.failed",
            result.message)
        self._say(BALLOON_RESTORE, "Pass restored" if result.ok else "Pass not restored",
                  result.message, tray_icon(UNKNOWN))

    def _say(self, kind: str, title: str, body: str, icon):
        """One of the two balloons; a click on it opens the page it is about."""
        self._balloon = kind
        self.icon.showMessage(title, body, icon, 20000)

    # ------------------------------------------------------------ rendering
    def _primary(self) -> Progress | None:
        # The window's Settings page chooses it too.
        self.settings.reload_if_changed()
        return pick_primary(self.results, self.settings.get("tracker", "primary", None))

    def _reading(self) -> tuple[Progress | None, str, float | None, int | None]:
        """The lead monitor, and what the icon shows of it: state, fill, and the
        playlist's percentage (for the menu)."""
        primary = self._primary()
        countdown = self.countdowns.get(primary.monitor) if primary else None
        state, fraction = words.icon_state(primary, countdown)
        return primary, state, fraction, (primary.percent if primary else None)

    def _render_icon(self):
        """The icon and its tooltip: cheap enough to run every tick."""
        primary, state, fill, _number = self._reading()
        options = tray_options.read(self.settings)
        playlist_fill = primary.seen / primary.total if primary and primary.total else None
        key = (state, step(fill))
        if options["progress"] != "combined":
            wallpaper = 1.0 if state == FINISHED else fill
            playlist = 1.0 if state == FINISHED else None if state == UNKNOWN else playlist_fill
            key = (state, tuple(options.values()),
                   tuple(fill_edges(size, wallpaper, playlist, options["progress"]) for size in SIZES))
        elif options != tray_options.DEFAULTS:
            key += (tuple(options.values()),)
        if key != self._icon_key:
            self._icon_key = key
            self.icon.setIcon(tray_icon(state, fill, options=options, playlist_fill=playlist_fill))
        # Windows truncates a tray tooltip at 128 characters, so it gets one
        # short line per monitor (the playlist's percentage first) and nothing else; the detail is in the menu
        # and in the window a click opens.
        tooltip = words.tooltip(self.results, primary, self.countdowns,
                                self.feed.error or "")
        if tooltip != self.icon.toolTip():
            self.icon.setToolTip(tooltip)

    def _rebuild_menu(self):
        primary, state, fraction, number = self._reading()
        self.menu.icon_options = tray_options.read(self.settings)
        self.menu.playlist_fill = primary.seen / primary.total if primary and primary.total else None
        line = words.header_line(state, primary, self.feed.error or "")
        self.menu.set_model(build_model(
            state, fraction, number, line,
            run_hint=words.run_hint(words.next_run_number()),
            review_hint=words.review_hint(words.review_waiting()),
            widget_visible=self._widgets_active,
            paused=player.is_paused(self._engine_pid()),
            monitor=primary.monitor if primary is not None else "",
            running=self._engine_pid() is not None))

    # -------------------------------------------------------------- actions
    def _engine_pid(self) -> int | None:
        engine = getattr(self.clock, "engine", None)
        return engine[0] if engine else None

    def _player(self, action: str, monitor: str = "") -> None:
        """Pause, play or next, off the GUI thread; a failure goes to the log."""
        if self._engine_pid() is None:
            self._say(BALLOON_PLAYER, "Wallpaper Engine is not running",
                      "Start Wallpaper Engine, then try again.", tray_icon(UNKNOWN))
            return
        if action == NEXT:
            if not monitor:
                log("player: no monitor to skip on")
                return
            work = lambda: player.next_wallpaper(monitor)          # noqa: E731
        elif action == PAUSE:
            work = player.play if player.is_paused(self._engine_pid()) else player.pause
        else:
            work = player.play
        player.in_background(work, lambda error: error and log(f"player: {error}"))

    def _on_chosen(self, key: str):
        if key in (PAUSE, NEXT):
            primary = self._primary()
            self._player(key, primary.monitor if primary is not None else "")
        elif key == OPEN:
            self.open_toolkit()
        elif key == ROTATE:
            # Only the question: the Rotator page checks the folders and asks
            # "Start run N?", and nothing moves until it is answered yes.
            self.open_toolkit("Rotator", window_instance.command("rotate", "confirm"))
        elif key == REVIEW:
            self.open_toolkit("Review")
        elif key == SETTINGS:
            self.open_toolkit("Settings")
        elif key == WIDGET:
            self.open_toolkit("Widget")
        elif key == WIDGET_VISIBLE:
            self._set_widget_visible(not self._widgets_active)
        elif key == QUIT:
            self.app.quit()

    def _on_quit_requested(self):
        log("asked to quit (an update or an uninstall is starting)")
        self._finish_restore()
        self.app.quit()

    def _on_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_toolkit()

    def _on_message_clicked(self):
        """A click on a balloon: the Rotator after "Playlist finished" (the cue to
        rotate), the Tracker after "Playlist started over"."""
        if self._balloon == BALLOON_FINISHED:
            self.open_toolkit("Rotator")
        elif self._balloon == BALLOON_RESTARTED:
            self.open_toolkit("Tracker")
        elif self._balloon == BALLOON_RESTORE:
            self.open_toolkit("Restore")

    def open_toolkit(self, page: str = "Tracker", command: str | None = None):
        """Bring up the Toolkit window, on a page (the Tracker, by default), and
        with a command for it to carry out (see `window_instance`).

        The window is a program of its own, not something built inside the
        tray: when it was, a window that froze took the count down with it, as
        it did on 18 September. An open window is asked to come forward;
        otherwise one is started.
        """
        if window_instance.ask_to_show(page, wait=0, command=command):
            return
        if window_instance.already_running():
            # A window exists and its socket did not answer: it is still
            # starting — give it a moment — or it has stopped answering. A second
            # one would only stack up behind it, so say so instead.
            if window_instance.ask_to_show(page, wait=3, command=command):
                return
            log("the toolkit window did not answer a request to show itself")
            self.icon.showMessage(
                DISPLAY_NAME,
                f"The {DISPLAY_NAME} window is not answering yet. If it stays that way, "
                "close it from Task Manager — the tracker keeps counting either way.",
                QSystemTrayIcon.Warning, 10000)
            return
        try:
            child = window_instance.launch(page, command)
            log(f"opened the toolkit window: pid {child.pid}")
        except OSError as err:
            log(f"could not open the toolkit window: {err}")
            self.icon.showMessage(DISPLAY_NAME,
                                  f"Could not open the window: {err}",
                                  QSystemTrayIcon.Warning, 10000)


def _claim_single_instance() -> bool:
    """False if a tray tracker is already running for this user.

    Autostart plus a manual run_tracker.cmd would otherwise put two icons in the
    tray, both polling and both writing the state file.
    """
    ERROR_ALREADY_EXISTS = 183
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    # A HANDLE is 64-bit here; without this the return value is truncated to int.
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    handle = kernel32.CreateMutexW(None, False, TRAY_MUTEX)
    if not handle:
        return True   # cannot tell — better to run than to refuse
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        return False
    _claim_single_instance.handle = handle   # held for the process's lifetime
    return True


def _wait_for_tray(app: QApplication, quit_asked=lambda: False) -> bool:
    """Give the notification area time to appear. True if it ever did.

    The events are handled while it waits, so a request to quit — the
    installer's, before an update — is heard; `quit_asked` says one came, and
    the wait ends there.
    """
    deadline = time.monotonic() + TRAY_WAIT_SECONDS
    if QSystemTrayIcon.isSystemTrayAvailable():
        return True
    log("notification area not ready yet — waiting for it")
    next_look = time.monotonic() + TRAY_POLL_SECONDS
    while time.monotonic() < deadline and not quit_asked():
        app.processEvents()
        if quit_asked():
            return False
        time.sleep(0.1)
        if time.monotonic() < next_look:
            continue
        next_look = time.monotonic() + TRAY_POLL_SECONDS
        if QSystemTrayIcon.isSystemTrayAvailable():
            log(f"notification area appeared after "
                f"{int(TRAY_WAIT_SECONDS - (deadline - time.monotonic()))}s")
            return True
    return False


def run_tray(*, show_widget: bool = False) -> int:
    """Entry point for `--tracker`: a tray-only application with no window."""
    log(f"starting: pid {os.getpid()}, {sys.executable}")
    # The tracker starts first at logon, so it is usually what moves the data
    # out of the program folder; this is the line that says it did.
    from .data_location import resolve
    log(f"data: {resolve().report}")
    try:
        if not _claim_single_instance():
            if show_widget:
                # The mutex can precede the pipe while the first launch starts.
                application = QApplication(sys.argv)
                if not window_instance.send("widget:show", wait=5, name=tracker_server_name()):
                    log("the tracker did not answer a request to show the widget")
                    return 1
            log("another tracker already has the tray — exiting")
            return 0

        # The widget's Run entry can time out before this tracker starts listening.
        if not show_widget and Settings.load().get("widget", "enabled", False):
            from . import widget_startup
            try:
                show_widget = widget_startup.enabled()
            except OSError as err:
                log(f"could not check widget startup: {err}")

        app = QApplication(sys.argv)
        app.setApplicationName("Wallpaper Tracker")
        theme.apply(app, styled=False)
        app.setQuitOnLastWindowClosed(False)

        # Listening from the start, since the mutex above says a tracker runs
        # from the start: the installer asks before it replaces or removes the
        # program (`--quit`, see quit_request) — the same as Quit in the menu.
        asked: list[bool] = []
        listener = QuitListener()
        listener.requested.connect(lambda: asked.append(True))
        widget_requests: list[bool] = []
        listener.widget_requested.connect(widget_requests.append)
        if not show_widget and not _wait_for_tray(app, lambda: bool(asked) or bool(widget_requests)):
            if asked:
                log("asked to quit (an update or an uninstall is starting) "
                    "while waiting for the notification area")
                return 0
            # Not fatal: counting is the point, and the icon re-registers by
            # itself if the shell comes back later. Quitting here would lose the
            # count instead, and a dialog at logon would be worse than useless.
            if not widget_requests:
                log(f"no notification area after {TRAY_WAIT_SECONDS}s — "
                    f"counting on without an icon")

        # Wallpaper Engine's files are read on the feed's worker, so nothing
        # here should wait on a disk; if anything ever holds the GUI thread
        # for seconds, this says what.
        watch = HangWatch(app_data_dir() / "tracker-hangs.log", "the tray tracker").start()
        tray = TrackerTray(app, listener, show_widget=show_widget or bool(widget_requests and widget_requests[-1]))
        if widget_requests:
            tray._set_widget_visible(widget_requests[-1])
        log(f"running; tray icon visible: {tray.icon.isVisible()}")
        # A quit processed while the widget was built precedes exec(), which otherwise loses it.
        exit_code = 0 if asked else app.exec()
        watch.stop()
        log(f"stopped with code {exit_code}")
        del tray
        return exit_code
    except Exception:
        log("crashed:\n" + traceback.format_exc())
        raise
