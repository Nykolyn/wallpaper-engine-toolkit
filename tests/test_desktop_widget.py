"""Desktop widget readings and logical screen geometry, with no live WE state."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
TMP = Path(tempfile.mkdtemp(prefix="desktop_widget_test_"))
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(errors="replace")

from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt  # noqa: E402
from PySide6.QtGui import QFontMetricsF, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolButton  # noqa: E402

app = QApplication.instance() or QApplication([])
from app import theme  # noqa: E402
from app import desktop_widget as widget_module  # noqa: E402
from app.desktop_widget import DesktopWidget, countdown_text, file_size, normalized_position, screen_position  # noqa: E402
from app.engines.wallpaper_timer import Countdown  # noqa: E402
from app.settings import Settings  # noqa: E402
from app.widget_options import profile, reset_profile, set_option  # noqa: E402

theme.apply(app, styled=False)
checks = []


def check(label, condition):
    checks.append(bool(condition))
    print(("PASS " if condition else "FAIL ") + label)


def progress(monitor, playlist, seen=4, total=20):
    return SimpleNamespace(monitor=monitor, playlist=playlist, seen=seen, total=total,
                           current=f"X:/{monitor}/video.mp4", current_title=f"Current wallpaper {monitor}",
                           percent=round(100 * seen / total) if total else 0)


settings = Settings({"tracker": {"primary": "Monitor1"},
                     "widget": {"profiles": {"default": {"design": "rings"}}}})
settings.save()
widget = DesktopWidget(settings)
p0, p1 = progress("Monitor0", "Landscape"), progress("Monitor1", "Space")
clock0 = Countdown("Monitor0", 600, running=60, known=True)
clock1 = Countdown("Monitor1", 600, running=120, known=True)
widget.render([p0, p1], {"Monitor0": clock0, "Monitor1": clock1}, p1)
check("compact is default and follows selected tray monitor", widget.mode == "compact"
      and len(widget.rows) == 1 and widget.rows[0].monitor == "Monitor1")
check("default is circular and belongs to desktop layer", widget.size() == QSize(144, 144)
      and widget.options["layer"] == "desktop" and not widget.windowFlags() & Qt.WindowStaysOnTopHint
      and widget.header.isHidden())
row = widget.rows[0]
check("monitor, playlist and the favorite are accessible",
      row.accessibleName() == "Monitor1 · Space · favorite not known yet")
check("numeric countdown and draining fraction use remaining time", row.timer_text == "8:00"
      and row.fraction == 0.8 and row.state == "running")
check("playlist ring drains independently of wallpaper timer", row.remaining == 16 and row.playlist_fraction == .8)
clock1.running = 300
p1.seen = 15
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("both rings use remaining rather than elapsed or shown", row.fraction == .5 and row.playlist_fraction == .25)
p1.seen = 4
clock1.running = 240
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("ring drains as time passes", row.timer_text == "6:00" and row.fraction == 0.6)
clock1.paused = True
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("paused state shares tray semantics and keeps countdown", row.state == "paused"
      and "paused" in row.accessibleDescription() and row.timer_text == "6:00")
clock1.approximate = True
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("approximate timer is visibly marked", row.timer_text == "≈6:00")
clock1.known = False
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("unknown timer has no guessed number or ring", row.state == "unknown"
      and row.fraction is None and row.timer_text == "—:—")
check("known playlist remains visible when timer is unknown", row.playlist_fraction == .8)
clock1.known, clock1.active = True, False
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("inactive timer is unknown", row.state == "unknown" and row.fraction is None)
p1.seen, p1.percent = 20, 100
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("finished takes precedence over unknown as in tray", row.state == "finished")
check("finished playlist leaves inner ring empty", row.playlist_fraction == 0 and row.remaining == 0)
clock1.active, clock1.paused = True, False
clock1.running = 600
widget.render([p0, p1], {"Monitor1": clock1}, p1)
check("finished retains separate numeric countdown", row.timer_text == "≈0:00" and row.fraction == 0)
check("fractional remaining seconds are rounded up", countdown_text(
    Countdown("Monitor0", 600, running=599.7, known=True)) == "0:01")

widget.mode_button.click()
widget.render([p0, p1], {"Monitor0": clock0}, p1, monitors=("Monitor0", "Monitor1", "Monitor2"))
check("expanded includes all monitors including missing playlists", widget.mode == "expanded"
      and [row.monitor for row in widget.rows] == ["Monitor0", "Monitor1", "Monitor2"])
check("missing playlist is clear and has no countdown", widget.rows[-1].progress is None
      and widget.rows[-1].timer_text == "—:—" and "No playlist" in widget.rows[-1].accessibleName())
check("expanded glass panel leaves room for readable metadata", widget.width() == 380 and widget.height() == 44 + 104 * 3
      and all(row.height() == 104 for row in widget.rows))
check("mode button persists choice", profile(Settings.load())["mode"] == "expanded")
widget.render([], {}, None, "Wallpaper Engine not found", monitors=("Monitor0", "Monitor1"))
check("feed error remains accessible", "Wallpaper Engine not found" in widget.rows[0].accessibleDescription())
external = Settings.load()
set_option(external, "default", "mode", "compact")
external.set("creator", "source", "keep this setting")
external.save()
widget.sync_settings()
check("external settings update mode and keep selected monitor", widget.mode == "compact"
      and widget.rows[0].monitor == "Monitor1")
widget.mode_button.click()
check("mode write preserves other process settings", Settings.load().get(
    "creator", "source", None) == "keep this setting")
requested = []
widget.settings_requested.connect(lambda: requested.append(True))
menu = widget.build_menu()
next(action for action in menu.actions() if action.text() == "Widget settings").trigger()
check("context menu settings emits the settings request", requested == [True])
check("context menu exposes customization", {"View", "Design", "Monitor", "Layer", "Size",
      "Lock position", "Reset position", "Widget settings", "Hide widget"}.issubset({a.text() for a in menu.actions()}))
layer_menu = next(action.menu() for action in menu.actions() if action.text() == "Layer")
check("layer choices name the requested behavior", [action.text() for action in layer_menu.actions()]
      == ["On desktop", "Normal", "Always on top"])
metadata = {p1.current: {"title": "Aurora over a silent planet", "size": 125_829_120}}
widget.render([p0, p1], {"Monitor1": clock1}, p1, metadata=metadata)
check("expanded uses supplied current wallpaper title and file size", widget.rows[1].wallpaper_title
      == "Aurora over a silent planet" and widget.rows[1].size_text == "120 MB")
check("missing file metadata stays explicit", widget.rows[0].size_text == "size unknown")
check("file size formats zero and binary units without guessing", file_size(0) == "0 B"
      and file_size(1024) == "1 KB" and file_size(1536) == "1.5 KB" and file_size(None) == "size unknown")

# the player: Pause/Play and Next on each expanded row, and in the menu
asked = []
widget.player_requested.connect(lambda action, monitor: asked.append((action, monitor)))
row1 = widget.rows[1]
check("an expanded row shows Pause (every monitor) and Next (its own monitor)",
      row1.pause_button.isVisibleTo(row1) and row1.next_button.isVisibleTo(row1)
      and row1.pause_button.accessibleName() == "Pause all monitors"
      and row1.next_button.accessibleName() == "Next wallpaper on Monitor1")
row1.next_button.click()
row1.pause_button.click()
check("their clicks ask for next on that monitor, and a pause",
      asked == [("next", "Monitor1"), ("pause", "Monitor1")])
widget.paused = True
widget.render([p0, p1], {"Monitor1": clock1}, p1, metadata=metadata)
check("paused from the Toolkit, the button offers Play",
      widget.rows[1].pause_button.accessibleName() == "Play all monitors")
widget.rows[1].pause_button.click()
check("and asks for play", asked[-1] == ("play", "Monitor1"))
player_menu = widget.build_menu()
texts = [a.text() if not a.isSeparator() else "-" for a in player_menu.actions()][:4]
check("the menu starts with the player, and the favorite is third",
      texts == ["Play all monitors", "Next wallpaper · Monitor0", "Add to favorites · Monitor0", "-"])
player_menu.actions()[1].trigger()
check("its Next is for the first row's monitor", asked[-1] == ("next", widget.rows[0].monitor))
widget.running = False
widget.render([p0, p1], {"Monitor1": clock1}, p1, metadata=metadata)
off_menu = widget.build_menu()
check("Wallpaper Engine not running: the row buttons and the menu items are off",
      not widget.rows[1].pause_button.isEnabled() and not widget.rows[1].next_button.isEnabled()
      and not off_menu.actions()[0].isEnabled() and not off_menu.actions()[1].isEnabled())

# the favorite: what is said of it, and why
walls = ("X:/steam/steamapps/workshop/content/431960/77", "X:/reserve/dunes")


def marked(state, note="", folder=walls[0]):
    widget.render([p0, p1], {"Monitor1": clock1}, p1, metadata=metadata, favorites={"Monitor1": (folder, state, note)})
    return widget.rows[1]


for state, said, tip in (("on", "favorite", "Remove from favorites"), ("off", "not a favorite", "Add to favorites"),
                         ("saving-on", "favorite", "Remove from favorites")):
    row1 = marked(state)
    check(f"{state}: the name, the description and the tool tip say it",
          row1.accessibleName().split(" · ")[-1] == said and row1.accessibleDescription().split(" · ")[-1] == said
          and f" · {said}\n" in row1.toolTip() and row1.heart.toolTip() == tip)
reason = "Steam refused the change: Steam is not running"
row1 = marked("refused-off", reason)
check("a refusal's reason is in the tool tips and the description", reason in row1.toolTip()
      and reason in row1.accessibleDescription() and row1.heart.toolTip() == f"{reason}. Click to try again")
row1 = marked("unknown", "Steam's list has not been read")
check("not known: the tool tips and the description say why",
      all("Steam's list has not been read" in text for text in
          (row1.toolTip(), row1.accessibleDescription(), row1.heart.toolTip())))
check("a monitor without a wallpaper: not known, and it says so", widget.rows[0].favorite == "unknown"
      and widget.rows[0].heart.toolTip() == "No wallpaper on this monitor")
for folder, words in zip(walls, ("Steam refused", "Not saved")):
    row1, painted, draw_text = marked("refused-off", reason, folder), [], widget_module._text
    row1.forget()
    with patch.object(widget_module, "_text", lambda p, rect, value, *a, **k: painted.append(value)):
        row1.grab()
    check(f"what the glass says of a change that did not hold: {words}", words in painted)
row1.forget()

widget.running = True
widget.paused = False
widget._toggle_mode()
check("compact rows have no player buttons (the menu has them)",
      not widget.rows[0].pause_button.isVisibleTo(widget.rows[0]))
widget._toggle_mode()
fixed = DesktopWidget(settings, profile_key="Monitor0")
fixed.render([p0, p1], {"Monitor0": clock0}, p1)
fixed._toggle_mode()
check("fixed monitor instance remains single in either view", len(fixed.rows) == 1 and fixed.rows[0].monitor == "Monitor0")
fixed._toggle_mode()
check("profile appearance is independent", profile(settings, "Monitor0")["mode"] == "compact"
      and profile(settings)["mode"] == "expanded")
set_option(settings, "Monitor0", "size", 176)
set_option(settings, "Monitor0", "opacity", 60)
set_option(settings, "Monitor0", "locked", True)
fixed.sync_settings()
press = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(30, 30), QPointF(30, 30),
                    Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
check("position lock prevents native or fallback dragging", fixed._start_move(press) is False and fixed._offset is None)
before = fixed.pos()
fixed._nudge(10, 10)
check("position lock also prevents keyboard movement", fixed.pos() == before)
check("fixed opacity ignores legacy settings while size stays per instance", fixed.windowOpacity() == 1 and fixed.options["size"] == 176
      and widget.options["size"] == 144)

size = QSize(360, 180)
areas = (QRect(-1920, -120, 1920, 1040), QRect(0, 0, 2560, 1400), QRect(2560, -400, 1280, 680))
for index, area in enumerate(areas):
    point = screen_position(area, size, 0.75, 0.25)
    relative = normalized_position(area, size, point)
    check(f"logical geometry roundtrip on screen {index}", abs(relative[0] - .75) < .001
          and abs(relative[1] - .25) < .001 and area.contains(QRect(point, size)))
check("negative monitor origin remains negative", screen_position(areas[0], size, 0.5, 0.5).x() < 0)
check("out of range stored position clamps onto screen", screen_position(areas[0], size, -4, 9)
      == QPoint(areas[0].left(), areas[0].y() + areas[0].height() - size.height()))
check("oversized window anchor is reachable", screen_position(QRect(-20, 10, 200, 90), size, 1, 1)
      == QPoint(-20, 10))
before = screen_position(areas[1], size, .95, .8)
after_size = QSize(360, 440)
after = screen_position(areas[1], after_size, *normalized_position(areas[1], size, before))
check("expanded size retains relative placement and stays inside", areas[1].contains(QRect(after, after_size))
      and abs(normalized_position(areas[1], after_size, after)[1] - .8) < .001)


class Screen:
    def __init__(self, name, area, scale):
        self._name, self.area, self.scale = name, area, scale

    def name(self):
        return self._name

    def availableGeometry(self):
        return self.area


left, right = Screen("left", areas[0], 1.0), Screen("right", areas[2], 2.0)
set_option(settings, "default", "position", {"screen": "left", "x": .8, "y": .7})
widget.sync_settings()
with patch.object(QApplication, "screens", return_value=[left, right]), \
        patch.object(QApplication, "primaryScreen", return_value=right):
    widget._restore_position()
    check("restores saved screen by name at negative coordinates", left.area.contains(widget.geometry()))
    left.area = QRect(-1280, -100, 1280, 700)
    left.scale = 1.5
    widget._restore_position()
    check("resolution and DPI change restores inside logical available area", left.area.contains(widget.geometry())
          and widget.width() == 380)
with patch.object(QApplication, "screens", return_value=[right]), \
        patch.object(QApplication, "primaryScreen", return_value=right):
    widget._restore_position()
    check("removed screen recovers to primary", right.area.contains(widget.geometry()))
    widget.options["position"] = {"screen": "right", "x": float("nan"), "y": "bad"}
    widget._restore_position()
    check("invalid stored coordinates recover inside screen", right.area.contains(widget.geometry()))
    widget.options["position"] = []
    widget._restore_position()
    check("invalid position record recovers", right.area.contains(widget.geometry()))
    right.area = QRect(10, -40, 320, 260)
    widget.render([progress(f"Monitor{i}", "List") for i in range(6)], {}, None)
    widget._fit_window(right)
    check("many monitors fit screen with scrollable contents", right.area.contains(widget.geometry())
          and widget.content.minimumSizeHint().height() > widget.height())

widget._restored = False
widget.show()
app.processEvents()
widget.render([p0, p1], {"Monitor0": clock0, "Monitor1": clock1}, p1)
app.processEvents()
check("widget uses a tool window and shows without activation", bool(widget.windowFlags() & Qt.Tool)
      and widget.testAttribute(Qt.WA_ShowWithoutActivating))
check("visible expanded rows draw", widget.grab().toImage().pixelColor(20, 80).alpha() > 0)
widget.save_position()
stored = profile(Settings.load()).get("position", {})
check("saved placement is screen name and normalized fractions", isinstance(stored.get("screen"), str)
      and 0 <= stored["x"] <= 1 and 0 <= stored["y"] <= 1)
widget._position_timer.stop()
with patch("app.desktop_widget.apply_layer"), patch.object(widget, "_restore_position", wraps=widget._restore_position) as restored:
    widget.sync_settings()
    check("saving own position does not replay restoration", restored.call_count == 0)
    widget.move(40, 40)
    widget.save_position()
    reset_profile(settings)
    widget.sync_settings()
    check("external appearance reset also resets position", restored.call_count == 1
          and "position" not in widget.options)
widget._set_option("layer", "normal")
widget._set_option("design", "rings")
widget.move(50, 50)
widget._nudge(10, 0)
check("keyboard movement provides an alternative to dragging", widget.x() == 60)
for edge in (112, 144, 176):
    widget._set_option("mode", "compact")
    widget._set_option("size", edge)
    widget.render([p0, p1], {"Monitor1": clock1}, p1)
    app.processEvents()
    image = widget.grab().toImage()
    check(f"compact {edge} stays circular with transparent corners", widget.size() == QSize(edge, edge)
          and image.pixelColor(0, 0).alpha() == 0 and image.pixelColor(edge // 2, edge // 2).alpha() > 0)
    placeholder = "—:—"
    metrics = QFontMetricsF(theme.font("type.metricLg"))
    check(f"unknown timer fits without elision at {edge}", metrics.elidedText(placeholder, Qt.ElideRight,
          edge * .61 + 6) == placeholder)

for key in ("default", "Monitor1"):
    set_option(settings, key, "design", "rings")
    cycle = DesktopWidget(settings, profile_key=key)
    cycle.render([p0, p1], {"Monitor1": clock1}, p1)
    cycle.show()
    app.processEvents()
    for edge in (112, 144, 176):
        cycle._set_option("size", edge)
        for _ in range(2):
            cycle._set_option("mode", "expanded")
            app.processEvents()
            expanded_rows = 2 if key == "default" else 1
            check(f"{key} expanded {edge} lays out monitor rows", cycle.size() == QSize(380, 44 + 104 * expanded_rows))
            cycle._set_option("mode", "compact")
            check(f"{key} compact {edge} immediately drops expanded minimum width", cycle.size() == QSize(edge, edge))
            app.processEvents()
            image = cycle.grab().toImage()
            check(f"{key} compact {edge} stays circular after switching", cycle.size() == QSize(edge, edge)
                  and cycle.rows[0].size() == QSize(edge, edge) and image.pixelColor(0, 0).alpha() == 0)
    painted = []
    draw_text = widget_module._text

    def record_text(painter, rect, value, *args, **kwargs):
        painted.append(value)
        draw_text(painter, rect, value, *args, **kwargs)

    cycle.rows[0].forget()
    with patch.object(widget_module, "_text", record_text):
        cycle.grab()
        check(f"{key} compact omits state text but keeps timer", not any(
            value in widget_module.STATE_TEXT.values() for value in painted)
              and cycle.rows[0].timer_text in painted)
    cycle.close()

widget._set_option("outer_color", "#FFAA22")
widget._set_option("inner_color", "#BB77FF")
check("legacy ring colours remain stored for compatibility", profile(Settings.load())["outer_color"] == "#FFAA22"
      and profile(Settings.load())["inner_color"] == "#BB77FF")
fixed.close()
hidden = []
widget.visibility_changed.connect(hidden.append)
widget.request_hide()
check("user hide emits visibility off", not widget.isVisible() and hidden == [False])
widget.show()
widget.close()
check("shutdown close leaves visibility preference unchanged", not widget.isVisible() and hidden == [False])
shutdown_data = TMP / "shutdown-data"
shutdown_data.mkdir()
environment = dict(os.environ, WALLPAPER_TOOLKIT_DATA=str(shutdown_data))
script = """
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from app.desktop_widget import DesktopWidget
from app.settings import Settings
app = QApplication([])
settings = Settings({'widget': {'enabled': True}})
settings.save()
widget = DesktopWidget(settings)
def visibility_changed(enabled):
    settings.set('widget', 'enabled', enabled)
    settings.save()
widget.visibility_changed.connect(visibility_changed)
widget.show()
QTimer.singleShot(50, app.quit)
app.exec()
assert Settings.load().get('widget', 'enabled', None) is True
print('visibility preserved')
"""
shutdown = subprocess.run([sys.executable, "-c", script], env=environment,
                          capture_output=True, text=True, timeout=15)
check("QApplication.quit preserves visibility for next launch", shutdown.returncode == 0
      and "visibility preserved" in shutdown.stdout)
check("widget does not import toolkit pages or kit", not any(name in sys.modules for name in
      ("app.ui", "app.pages", "app.main_window")))

print(f"\n{sum(checks)}/{len(checks)} passed")
raise SystemExit(0 if all(checks) else 1)
