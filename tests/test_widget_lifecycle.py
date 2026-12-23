"""Widget lifecycle shares the tray's feed and clock; no live tracker is started."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["WALLPAPER_TOOLKIT_DATA"] = tempfile.mkdtemp(prefix="toolkit_widget_lifecycle_")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
from app import tracker_tray, widget_startup
from app.engines.wallpaper_timer import Countdown
from app.settings import Settings

app = QApplication([])


class Feed(QObject):
    updated = Signal()
    config_changed = Signal()
    failed = Signal(str)
    noted = Signal(str)

    def __init__(self, *args):
        super().__init__()
        self.results = []
        self.error = ""
        self.following = True
        self.config_path = "X:/WE/config.json"
        self.files = SimpleNamespace(config={"user": {"general": {"user": {
            "monitormap": {"device-path-0": {"location": 0},
                           "device-path-1": {"location": 1}}}}}})


class Shell(QObject):
    activated = Signal(object)
    messageClicked = Signal()
    Trigger, DoubleClick = QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick

    def __init__(self, *args):
        super().__init__()
        self.tip = ""

    def setToolTip(self, text):
        self.tip = text

    def toolTip(self):
        return self.tip

    def setIcon(self, *args):
        pass

    def setContextMenu(self, *args):
        pass

    def show(self):
        pass

    def isVisible(self):
        return True


class Listener(QObject):
    requested = Signal()
    widget_requested = Signal(bool)


class Widget(QObject):
    settings_requested = Signal()
    visibility_changed = Signal(bool)
    player_requested = Signal(str, str)
    favorite_requested = Signal(str, bool)

    def __init__(self, settings, *, profile_key="default", screen=None):
        super().__init__()
        self.settings = settings
        self.visible = False
        self.reading = None
        self.synced = 0
        self.profile_key = profile_key
        self.initial_screen = screen

    def render(self, *reading):
        self.reading = reading

    def sync_settings(self):
        self.synced += 1

    def show(self):
        self.visible = True

    def isVisible(self):
        return self.visible

    def hide(self):
        self.visible = False


settings = Settings({"widget": {"enabled": True}, "tracker": {"primary": "Monitor1"}})
settings.save()
countdowns = {"Monitor1": Countdown("Monitor1", 600, 120, known=True)}
clock = SimpleNamespace(tick=lambda: countdowns)
primary_screen = app.primaryScreen()
geometry, dpr = primary_screen.geometry(), primary_screen.devicePixelRatio()
native_rects = {"Monitor0": (geometry.x(), geometry.y(), geometry.x() + round(geometry.width() * dpr),
                              geometry.y() + round(geometry.height() * dpr))}
with patch.object(tracker_tray, "TrackerFeed", Feed), \
        patch.object(tracker_tray, "WallpaperTimer", lambda *a, **k: clock), \
        patch.object(tracker_tray, "display_rects", return_value=native_rects), \
        patch.object(tracker_tray, "QSystemTrayIcon", Shell), \
        patch.dict(sys.modules, {"app.desktop_widget": SimpleNamespace(DesktopWidget=Widget)}):
    tray = tracker_tray.TrackerTray(app, Listener())
    tray.clock_timer.stop()
    assert tray.widget is None, "tracker startup does not enable widget startup implicitly"
    tray._tick_clock()
    assert tray.widget is None, "persisted visibility alone cannot bypass the separate startup switch"
    first = SimpleNamespace(monitor="Monitor0", seen=1, total=10, percent=10)
    chosen = SimpleNamespace(monitor="Monitor1", seen=2, total=10, percent=20)
    tray.results = [first, chosen]
    tray._set_widget_visible(True)
    assert tray.widget.visible and tray.widget.settings is tray.settings
    assert tray.widget.reading[0] is tray.results and tray.widget.reading[1] is countdowns
    assert tray.widget.reading[2] is chosen, "compact uses the tray's explicit lead monitor"
    assert set(tray.widget.reading[4]) == {"Monitor0", "Monitor1"}
    tray.widget.visibility_changed.emit(False)
    assert not tray.widget.visible and not Settings.load().get("widget", "enabled", True)
    assert tray.clock is clock, "hiding the widget leaves the tracker and clock running"
    external = Settings.load()
    external.set("widget", "enabled", True)
    external.save()
    tray._sync_widget()
    assert tray.widget.visible, "changes made by the Utilities page reach the widget"
    with patch.object(tray, "open_toolkit") as open_toolkit:
        tray.widget.settings_requested.emit()
        open_toolkit.assert_called_once_with("Widget")
    old_syncs = tray.widget.synced
    tray._tick_clock()
    assert tray.widget.synced > old_syncs
    assert tray.widget.reading[1] is countdowns

    from app.widget_options import set_layout, set_option
    set_layout(tray.settings, "per_monitor")
    tray._sync_widget()
    assert tray.widget is not None and not tray.widget.visible
    assert tray.widgets["Monitor0"].visible and tray.widgets["Monitor1"].visible
    assert tray.widgets["Monitor0"].profile_key == "Monitor0"
    assert tray.widgets["Monitor0"].initial_screen is primary_screen, "initial placement cannot wait for the first clock tick"
    tray.widgets["Monitor0"].visibility_changed.emit(False)
    assert not tray.widgets["Monitor0"].visible and tray.widgets["Monitor1"].visible
    assert Settings.load().get("widget", "enabled", False), "hide affects only the chosen monitor"
    set_option(tray.settings, "Monitor0", "enabled", True)
    tray._sync_widget()
    assert tray.widgets["Monitor0"].visible
    tray._set_widget_visible(False)
    assert not any(widget.visible for widget in tray.widgets.values())
    tray._set_widget_visible(True)
    assert tray.widgets["Monitor0"].visible and tray.widgets["Monitor1"].visible
    with patch.object(tray, "open_toolkit") as open_toolkit:
        tray._on_chosen("widget")
        open_toolkit.assert_called_once_with("Widget")
    tray._on_chosen("widget_visible")
    assert not any(widget.visible for widget in tray.widgets.values())

print("PASS widget startup, visibility, selected monitor and shared countdown lifecycle")

from PySide6.QtCore import QRect
screens = [SimpleNamespace(geometry=lambda: QRect(0, 0, 2560, 1440), devicePixelRatio=lambda: 1.5),
           SimpleNamespace(geometry=lambda: QRect(-1920, 1065, 1920, 1080), devicePixelRatio=lambda: 1)]
assert tracker_tray.screen_for_monitor((0, 0, 3840, 2160), screens) is screens[0]
assert tracker_tray.screen_for_monitor((-1920, 1065, 0, 2145), screens) is screens[1]
assert tracker_tray.screen_for_monitor((0, 0, 1920, 1080), screens) is None
print("PASS physical WE rectangles map to mixed-DPI Qt screens, preserving negative origins")

# Use real desktop windows and the real metadata worker with fabricated tracker readings.
import time
item = Path(os.environ["WALLPAPER_TOOLKIT_DATA"]) / "sky.mp4"
item.write_bytes(b"sky" * 1024)
(item.parent / "project.json").write_text('{"title":"Night sky"}', encoding="utf-8")
settings = Settings({"tracker": {"primary": "Monitor0"}, "widget": {"enabled": True, "layout": "per_monitor", "profiles": {
    "Monitor0": {"mode": "expanded", "layer": "normal"}}}})
settings.save()
with patch.object(tracker_tray, "TrackerFeed", Feed), \
        patch.object(tracker_tray, "WallpaperTimer", lambda *a, **k: clock), \
        patch.object(tracker_tray, "display_rects", return_value=native_rects), \
        patch.object(tracker_tray, "QSystemTrayIcon", Shell):
    real_tray = tracker_tray.TrackerTray(app, Listener(), show_widget=True)
    real_tray.clock_timer.stop()
    real_tray.results = [SimpleNamespace(monitor="Monitor0", playlist="Sky", seen=2, total=10,
                                        percent=20, current=str(item), current_title="Fallback")]
    real_tray._render_widget()
    until = time.monotonic() + 3
    while str(item) not in real_tray._metadata.data and time.monotonic() < until:
        app.processEvents()
        time.sleep(.005)
    row = real_tray.widgets["Monitor0"].rows[0]
    assert row.wallpaper_title == "Night sky" and row.size_text == "3 KB"
    assert real_tray.widgets["Monitor1"].rows[0].monitor == "Monitor1"
    assert real_tray.widgets["Monitor1"].rows[0].state == "unknown"
    real_tray.widgets["Monitor0"].request_hide()
    assert not real_tray.widgets["Monitor0"].isVisible()
    assert real_tray.widgets["Monitor1"].isVisible()
    assert Settings.load().get("widget", "enabled", False)
    real_tray._metadata.stop()
    for window in real_tray.widgets.values():
        window.close()
print("PASS real per-monitor windows share metadata, expose missing playlists and hide independently")

# Favorites: real widgets and the tray, over a service in memory.
from fake_favorites import FakeFavorites

WORKSHOP = "X:\\steam\\steamapps\\workshop\\content\\431960\\77"
RESERVE = "X:\\reserve\\dunes"
said, now = [], [1000.0]
settings = Settings({"tracker": {"primary": "Monitor0"}, "widget": {"enabled": True, "layout": "per_monitor",
    "profiles": {name: {"layer": "normal"} for name in ("Monitor0", "Monitor1")}}})
settings.save()


def on_screen(monitor, current):
    return SimpleNamespace(monitor=monitor, playlist="Sky", seen=2, total=10, percent=20, current=current,
                           current_title="Wall")


def marked_tray(service):
    with patch.object(tracker_tray, "TrackerFeed", Feed), \
            patch.object(tracker_tray, "WallpaperTimer", lambda *a, **k: clock), \
            patch.object(tracker_tray, "display_rects", return_value=native_rects), \
            patch.object(tracker_tray, "QSystemTrayIcon", Shell), \
            patch.object(tracker_tray, "FavoritesService", service):
        tray = tracker_tray.TrackerTray(app, Listener())
    tray.clock_timer.stop()
    return tray


with patch.object(tracker_tray, "log", said.append), \
        patch.object(tracker_tray, "time", SimpleNamespace(monotonic=lambda: now[0])):
    tray = marked_tray(lambda: FakeFavorites(on=[WORKSHOP]))
    service = tray.favorites
    tray.results = [on_screen("Monitor0", WORKSHOP.replace("\\", "/") + "/a.mp4"),
                    on_screen("Monitor1", RESERVE + "\\scene.pkg")]
    now[0] += 3660
    for _ in range(4):
        tray._tick_clock()
    assert not service.calls, "no widget is shown: neither the file nor Steam is asked"
    now[0] -= 3660
    tray._set_widget_visible(True)
    rows = [tray.widgets[name].rows[0] for name in ("Monitor0", "Monitor1")]
    assert [row.favorite for row in rows] == ["on", "off"] and rows[0].folder == WORKSHOP and rows[1].folder == RESERVE
    tray._tick_clock()
    assert service.calls == [("poll",)], "a widget just shown looks at once"

    tray.widgets["Monitor1"].favorite_requested.emit(RESERVE, True)
    assert ("toggle", RESERVE) in service.calls and [row.favorite for row in rows] == ["on", "on"]
    service.elsewhere(RESERVE)
    assert rows[1].favorite == "off", "a change the window made shows without a reading"

    # The menu acts on the wallpaper it was opened for, which may be another one by now,
    # and only while that one's mark is still what its words were made from.
    toggles = lambda: [call for call in service.calls if call[0] == "toggle"]   # noqa: E731
    before, change = len(toggles()), tray.widgets["Monitor0"].build_menu().actions()[2]
    assert change.text() == "Remove from favorites"
    tray.results[0].current = "X:\\reserve\\another\\a.mp4"
    tray._render_widget()
    assert rows[0].folder == "X:\\reserve\\another"
    service.elsewhere(WORKSHOP)
    change.trigger()
    assert len(toggles()) == before and service.value(WORKSHOP) is False, "the words are out of date"
    service.elsewhere(WORKSHOP)
    change.trigger()
    assert toggles()[before:] == [("toggle", WORKSHOP)] and service.value(WORKSHOP) is False
    assert rows[0].favorite == "off" and service.value(rows[0].folder) is False
    service.elsewhere(WORKSHOP)
    tray.results[0].current = WORKSHOP + "\\a.mp4"
    tray._render_widget()

    service.toggle(WORKSHOP)
    service.refuse(WORKSHOP, "Steam is not running.")
    assert rows[0].favorite == "refused-on"
    assert "Steam refused the change: Steam is not running" in rows[0].toolTip()
    assert "Steam refused the change: Steam is not running" in rows[0].accessibleDescription()
    service.failed.clear()
    service.changed.emit()
    assert rows[0].favorite == "on" and "refused" not in rows[0].toolTip()
    service.toggle(RESERVE)
    service.refuse(RESERVE, "the disk is full")
    assert "The change was not saved: the disk is full" in rows[1].toolTip(), "a local one is not Steam's to refuse"
    service.failed.clear()

    # both monitors show one wallpaper: the widget that was clicked plays the change
    tray.results[1].current = tray.results[0].current
    tray._render_widget()
    for row in rows:
        row._change = None
    tray.widgets["Monitor1"]._ask_favorite(WORKSHOP, "Monitor1", False)
    kinds = lambda: [row._change and row._change.kind for row in rows]          # noqa: E731
    app.processEvents()
    for row in rows:
        row.grab()
    from app import animations
    with patch.object(animations, "ENABLED", True):
        tray.widgets["Monitor0"]._ask_favorite(WORKSHOP, "Monitor0", True)
        assert kinds() == ["add", "quiet"], kinds()
        service.refuse(WORKSHOP, "Steam is not running")
        assert kinds() == ["refused", "quiet"], kinds()
        for row in rows:
            row.settle()
        service.elsewhere(WORKSHOP)
        assert kinds() == ["quiet", "quiet"], kinds()

    tray.results[1].current = RESERVE + "\\scene.pkg"
    service.unread = True
    tray._render_widget()
    assert rows[0].favorite == "unknown" and "Steam's list has not been read" in rows[0].heart.toolTip()
    assert rows[1].favorite != "unknown"
    service.problem = "favorites.sqlite could not be used"
    tray._render_widget()
    assert "The favorites cannot be read: favorites.sqlite could not be used" in rows[1].heart.toolTip()
    service.problem = ""
    for current in (None, "", "scene.pkg"):
        tray.results[1].current = current
        tray._render_widget()
        assert rows[1].favorite == "unknown" and rows[1].heart.toolTip() == "No wallpaper on this monitor", current

    # Steam's list
    reads = lambda: [call for call in service.calls if call[0] == "refresh"]    # noqa: E731
    now[0] += 59
    tray._tick_clock()
    assert not reads()
    now[0] += 1
    for _ in range(3):
        tray._tick_clock()
    assert reads() == [("refresh", False)], "a minute after the start, unforced"
    now[0] += 3658
    tray._tick_clock()
    assert len(reads()) == 1
    now[0] += 2
    tray._tick_clock()
    assert reads() == [("refresh", False)] * 2, "and a minute after each hour the service waits after a failure"
    tray._set_widget_visible(False)
    now[0] += 24 * 3600
    count = len(service.calls)
    tray._tick_clock()
    assert len(service.calls) == count, "hidden again, it asks for nothing"
    asked = len(reads())
    tray._set_widget_visible(True)
    for _ in range(3):
        tray._tick_clock()
    assert len(reads()) == asked + 1, "shown again, once"
    said.clear()
    tray.icon.showMessage = lambda *a: said.append("a balloon")
    service.end_read("Steam is not running")
    service.end_read("Steam is not running")
    assert said == ["favorites: Steam's list was not read: Steam is not running"], "once, not every hour"
    service.end_read()
    service.end_read("Steam is not running")
    assert len(said) == 2, "and again after a read that worked"
    for window in tray.widgets.values():
        window.close()
print("PASS the tray's widgets show each folder's favorite, change it, say why not, and ask only while seen")

# Another process's change, through the file both share. Only a local mark: Steam is never asked.
from app.engines.favorites import FavoritesStore
from app.favorites_service import FavoritesService


def nobody(**_):
    raise AssertionError("Steam was asked")


tray = marked_tray(lambda: FavoritesService(connect=nobody))
tray.results = [on_screen("Monitor0", RESERVE + "\\scene.pkg")]
tray._set_widget_visible(True)
row = tray.widgets["Monitor0"].rows[0]


def becomes(state):
    until = time.monotonic() + 30
    while row.favorite != state and time.monotonic() < until:
        app.processEvents()
        time.sleep(.005)
    return row.favorite == state


assert becomes("off")
FavoritesStore().set_local("dunes", True)
tray.favorites.poll()
assert becomes("on"), "a change written by the window appears after a look at the file"
tray.widgets["Monitor0"]._ask_favorite(RESERVE, "Monitor0", False)
assert row.favorite == "off", "at the click"
tray.favorites.stop()
assert FavoritesStore().snapshot().is_local("dunes") is False
for window in tray.widgets.values():
    window.close()
print("PASS the window's change appears after a look at the shared file, and a click is saved there")

listener = Listener()
application = SimpleNamespace(setApplicationName=lambda *a: None,
                              setQuitOnLastWindowClosed=lambda *a: None)
from unittest.mock import Mock
application.exec = Mock(side_effect=AssertionError("quit before exec was lost"))
watch = Mock()

def build_after_quit(app, listener, **kwargs):
    listener.requested.emit()
    return SimpleNamespace(icon=SimpleNamespace(isVisible=lambda: True))

with patch.object(tracker_tray, "_claim_single_instance", return_value=True), \
        patch.object(tracker_tray, "QApplication", return_value=application), \
        patch.object(tracker_tray.theme, "apply"), \
        patch.object(tracker_tray, "QuitListener", return_value=listener), \
        patch.object(tracker_tray, "HangWatch", return_value=SimpleNamespace(start=lambda: watch)), \
        patch.object(tracker_tray, "TrackerTray", side_effect=build_after_quit), \
        patch.object(tracker_tray, "log"):
    assert tracker_tray.run_tray(show_widget=True) == 0
    application.exec.assert_not_called()
    watch.stop.assert_called_once()

print("PASS a quit received while the widget is being built survives until event-loop entry")

# The widget's Run entry can lose its request while the logon task is still starting.
with patch.object(tracker_tray, "_claim_single_instance", return_value=False), \
        patch.object(tracker_tray, "QApplication", return_value=app), \
        patch.object(tracker_tray.window_instance, "send", return_value=False), \
        patch.object(tracker_tray, "log"):
    assert tracker_tray.run_tray(show_widget=True) == 1

tray_class = tracker_tray.TrackerTray
for enabled, startup, explicit, expected in (
        (True, True, False, True),
        (True, False, False, False),
        (True, PermissionError("startup registry unavailable"), False, False),
        (False, True, False, False),
        (False, False, False, False),
        (False, False, True, True)):
    Settings({"widget": {"enabled": enabled}}).save()
    started = []

    def build_startup(*args, **kwargs):
        tray = tray_class(*args, **kwargs)
        tray.clock_timer.stop()
        started.append(tray)
        return tray

    with patch.object(tracker_tray, "_claim_single_instance", return_value=True), \
            patch.object(tracker_tray, "QApplication", return_value=app), \
            patch.object(app, "exec", return_value=0), \
            patch.object(tracker_tray, "QuitListener", return_value=Listener()), \
            patch.object(tracker_tray, "HangWatch"), \
            patch.object(tracker_tray, "_wait_for_tray", return_value=True), \
            patch.object(tracker_tray, "TrackerFeed", Feed), \
            patch.object(tracker_tray, "WallpaperTimer", return_value=clock), \
            patch.object(tracker_tray, "QSystemTrayIcon", Shell), \
            patch.object(tracker_tray, "TrackerTray", side_effect=build_startup), \
            patch.object(widget_startup, "enabled", side_effect=[startup]):
        assert tracker_tray.run_tray(show_widget=explicit) == 0
        tray = started[0]
        visible = bool(tray.widget and tray.widget.isVisible())
        assert visible == expected, (enabled, startup, explicit, expected, visible)
        assert Settings.load().get("widget", "enabled", False) == (enabled or explicit)
        if expected:
            tray._set_widget_visible(False)
            tray._tick_clock()
            assert not tray.widget.isVisible(), "hiding after startup must stay hidden"
            tray.widget.close()

print("PASS tracker restores startup widgets after a lost handoff, honours both switches and keeps manual hide")
