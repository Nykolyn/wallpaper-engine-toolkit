"""Widget controls without launching processes or changing Windows startup."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
scratch = tempfile.TemporaryDirectory(prefix="toolkit_widget_controls_")
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(Path(scratch.name) / "data")

from PySide6.QtCore import QObject, QPoint, Qt, Signal  # noqa: E402
from PySide6.QtGui import QContextMenuEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolTip, QWidget  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from app import autostart, quit_request, widget_control, widget_options, widget_startup, window_instance  # noqa: E402
from app.desktop_widget import DesktopWidget  # noqa: E402
from app.pages.widget import WidgetPage  # noqa: E402
from app.settings import Settings  # noqa: E402
from app.ui.kit import Overline  # noqa: E402

app = QApplication.instance() or QApplication([])
results: list[bool] = []


def check(title: str, okay: bool) -> None:
    results.append(bool(okay))
    print(("PASS " if okay else "FAIL ") + title)


with patch.object(autostart, "target", return_value=(Path(r"C:\Python\pythonw.exe"),
                                                      r'"D:\Toolkit source\run_app.py" --tracker')):
    check("source startup keeps pythonw and the quoted script",
          widget_startup.command() == '"C:\\Python\\pythonw.exe" "D:\\Toolkit source\\run_app.py" --widget-startup')
with patch.object(autostart, "target", return_value=(Path(r"C:\Toolkit\WallpaperEngineToolkit.exe"),
                                                      "--tracker")):
    check("frozen startup launches the widget startup mode",
          widget_startup.command() == '"C:\\Toolkit\\WallpaperEngineToolkit.exe" --widget-startup')

values = {autostart.VALUE_NAME: "existing tracker command"}


class Key:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def query(key, name):
    if name not in values:
        raise FileNotFoundError(name)
    return values[name], 1


def delete(key, name):
    if name not in values:
        raise FileNotFoundError(name)
    del values[name]


registry = SimpleNamespace(HKEY_CURRENT_USER=1, KEY_SET_VALUE=2, REG_SZ=1,
                           OpenKey=lambda *a: Key(), CreateKeyEx=lambda *a: Key(),
                           QueryValueEx=query, DeleteValue=delete,
                           SetValueEx=lambda key, name, _, kind, value: values.update({name: value}))
with patch.dict(sys.modules, {"winreg": registry}):
    check("widget startup defaults to off", not widget_startup.enabled())
    widget_startup.set_enabled(True)
    check("enabling widget startup registers its own entry",
          widget_startup.enabled() and values[widget_startup.VALUE_NAME].endswith("--widget-startup"))
    check("tracker startup is independent", values[autostart.VALUE_NAME] == "existing tracker command")
    widget_startup.set_enabled(False)
    widget_startup.set_enabled(False)
    check("turning widget startup off removes only its entry",
          not widget_startup.enabled() and values == {autostart.VALUE_NAME: "existing tracker command"})
    with patch.object(registry, "CreateKeyEx", side_effect=PermissionError("denied")):
        try:
            widget_startup.set_enabled(True)
            raised = False
        except PermissionError:
            raised = True
        check("Windows startup errors reach the caller", raised)

gone = []
installed = r"C:\Toolkit\WallpaperEngineToolkit.exe"
other = r"D:\Other\WallpaperEngineToolkit.exe"
said = widget_startup.release(installed, run_value=lambda n: f'"{installed.upper()}" --widget-startup',
                              clear=gone.append)
check("uninstall removes a startup entry owned by this copy",
      gone == [widget_startup.VALUE_NAME] and "removed" in said)
gone.clear()
said = widget_startup.release(installed, run_value=lambda n: f'"{other}" --widget-startup', clear=gone.append)
check("uninstall preserves startup pointing at another copy", not gone and "left alone" in said)
with patch.object(autostart, "target", return_value=(Path(r"C:\Python\pythonw.exe"),
                                                      r'"D:\Current\run_app.py" --tracker')):
    source_line = widget_startup.command()
    widget_startup.release(run_value=lambda n: source_line, clear=gone.append)
    check("source uninstall removes this checkout's startup", gone == [widget_startup.VALUE_NAME])
    gone.clear()
    said = widget_startup.release(run_value=lambda n: source_line.replace("Current", "Another"), clear=gone.append)
    check("source uninstall preserves another checkout using the same Python",
          not gone and "left alone" in said)


def settings():
    store = Settings({"tracker": {"primary": "Monitor2"}})
    store.reload_if_changed = Mock(return_value=False)
    store.save = Mock()
    return store


store = settings()
with patch.object(window_instance, "send", return_value=True) as send, \
        patch.object(window_instance, "launch") as launch:
    widget_control.set_visible(store, True)
    check("show reaches the running tracker without starting another process",
          not launch.called and send.call_args.args == ("widget:show",)
          and ".tracker." in send.call_args.kwargs["name"])
    check("show reloads and saves settings preserving the tray monitor",
          store.reload_if_changed.called and store.save.called
          and store.get("widget", "enabled", False) and store.get("tracker", "primary", "") == "Monitor2")

with patch.object(window_instance, "send", return_value=False) as send, \
        patch.object(window_instance, "launch") as launch:
    widget_control.set_visible(store, False)
    check("hide never launches or kills the tracker",
          not launch.called and send.call_args.args == ("widget:hide",)
          and not store.get("widget", "enabled", True))

with patch.object(window_instance, "send", side_effect=[False, True]), \
        patch.object(window_instance, "already_running", return_value=False), \
        patch.object(window_instance, "launch", return_value=SimpleNamespace(pid=123, poll=lambda: None)) as launch:
    widget_control.set_visible(store, True)
    check("show starts the background widget when no tracker exists",
          launch.call_args.kwargs == {"widget": True})

store.set("widget", "enabled", False)
with patch.object(window_instance, "send", side_effect=[False, True]) as send, \
        patch.object(window_instance, "already_running", return_value=True), \
        patch.object(window_instance, "launch") as launch:
    widget_control.set_visible(store, True)
    check("a starting tracker gets time to open its socket without a duplicate process",
          send.call_count == 2 and not launch.called)

store.set("widget", "enabled", False)
with patch.object(window_instance, "send", return_value=False), \
        patch.object(window_instance, "already_running", return_value=False), \
        patch.object(window_instance, "launch", side_effect=OSError("cannot launch")):
    try:
        widget_control.set_visible(store, True)
        raised = False
    except OSError:
        raised = True
    check("a launch failure restores visibility and reaches the caller",
          raised and not store.get("widget", "enabled", True))

with patch.object(window_instance, "send", side_effect=[False, True]) as send, \
        patch.object(window_instance, "already_running", return_value=False), \
        patch.object(window_instance, "launch", return_value=SimpleNamespace(pid=123, poll=lambda: 0)):
    try:
        widget_control.set_visible(store, True)
        forwarded = True
    except OSError:
        forwarded = False
    check("a successful duplicate child hands off to the winning tracker after exiting",
          forwarded and send.call_count == 2 and store.get("widget", "enabled", False))
store.set("widget", "enabled", False)

with patch.object(window_instance, "send", return_value=False), \
        patch.object(window_instance, "already_running", return_value=False), \
        patch.object(window_instance, "launch", return_value=SimpleNamespace(pid=123, poll=lambda: 1)):
    try:
        widget_control.set_visible(store, True)
        raised = False
    except OSError:
        raised = True
    check("a child that exits before opening reports failure and restores visibility",
          raised and not store.get("widget", "enabled", True))

with patch.object(window_instance, "send", return_value=False), \
        patch.object(window_instance, "already_running", return_value=True), \
        patch.object(window_instance, "launch") as launch:
    try:
        widget_control.set_visible(store, True)
        raised = False
    except OSError:
        raised = True
    check("an unresponsive tracker reports failure without starting another",
          raised and not launch.called and not store.get("widget", "enabled", True))

page = WidgetPage(store)
page._ask = lambda what, work: page._answered(what, work())
with patch.object(widget_startup, "enabled", return_value=False), \
        patch.object(widget_control, "set_visible") as show:
    page.startup()
    page.on_shown()
    check("the page defaults to compact and hidden", page.mode.currentData() == "compact" and not page.visible.isChecked())
    check("opening the page does not open a disabled widget", not show.called)
    page.mode.setCurrentIndex(1)
    check("the page saves the expanded view", widget_options.profile(store)["mode"] == "expanded")
    store.set("widget", "enabled", True)
    page._sync()
    check("the page follows a visibility change from another process", page.visible.isChecked())
    page.startup()
    check("window startup restores a shown widget", show.call_args.args == (store, True)
          and show.call_args.kwargs["stopped"] == page._stopping.is_set)
    store.set("widget", "enabled", False)
    page._sync()
    check("an external widget close updates the page", not page.visible.isChecked())

page._answered("visible", OSError("failure reason"))
page._sync()
check("visibility errors stay visible while settings are polled",
      "failure reason" in page.visible_note.text() and page.visible_note.property("tone") == "danger")
page._answered("startup", True)
page.startup_toggle.blockSignals(True)
page.startup_toggle.setChecked(False)
page.startup_toggle.blockSignals(False)
page._answered("startup", PermissionError("registry denied"))
check("a startup failure restores the last known toggle and displays its reason",
      page.startup_toggle.isChecked() and "registry denied" in page.startup_note.text())
page.on_hidden()
check("the settings poll stops when the page is hidden", not page._poll.isActive())

cancelled = threading.Event()
cancelled.set()
with patch.object(window_instance, "send") as send, patch.object(window_instance, "launch") as launch:
    saved = store.save.call_count
    widget_control.set_visible(store, True, stopped=cancelled.is_set)
    check("shutdown cancellation skips a pending visibility request",
          not send.called and not launch.called and saved == store.save.call_count)

pending_store = settings()
pending_store.set("widget", "enabled", True)
pending = WidgetPage(pending_store)
entered, resume = threading.Event(), threading.Event()


def blocked_probe(*args, **kwargs):
    entered.set()
    resume.wait(3)
    return False


with patch.object(window_instance, "send", blocked_probe), \
        patch.object(window_instance, "launch") as launch:
    pending.startup()
    assert entered.wait(3), "visibility worker never entered the socket probe"
    draining = not pending.stop()
    resume.set()
    until = time.monotonic() + 3
    while not pending.stop() and time.monotonic() < until:
        QTest.qWait(10)
    check("installer shutdown drains the worker and cancels its late process launch",
          draining and pending.stop() and not launch.called
          and pending_store.get("widget", "enabled", False))
    worker = pending._visible_worker
    pending.startup()
    check("a queued startup callback after shutdown cannot launch a widget",
          not launch.called and pending._visible_worker is worker)

# A real child claims its IPC after a delay: the parent must not disappear in that gap.
child_store = settings()
child_store.set("widget", "enabled", True)
child_page = WidgetPage(child_store)
child_name = "WallpaperEngineToolkit.widget-start-test." + uuid.uuid4().hex
marker = Path(scratch.name) / "child-quit"
children = []


def launch_child(*args, **kwargs):
    child = subprocess.Popen([
        sys.executable, "-c",
        "import sys,time; from pathlib import Path; sys.path.insert(0,sys.argv[1]); time.sleep(1); "
        "from PySide6.QtCore import QCoreApplication; from app.quit_request import QuitListener; "
        "a=QCoreApplication([]); listener=QuitListener(sys.argv[2]); "
        "listener.requested.connect(lambda: (Path(sys.argv[3]).write_text('quit'), a.quit())); "
        "sys.exit(a.exec())", str(Path(__file__).resolve().parent.parent), child_name, str(marker)])
    children.append(child)
    return child


try:
    with patch.object(quit_request, "tracker_server_name", return_value=child_name), \
            patch.object(window_instance, "already_running", return_value=False), \
            patch.object(window_instance, "launch", launch_child):
        child_page.startup()
        until = time.monotonic() + 5
        while not children and time.monotonic() < until:
            QTest.qWait(10)
        assert children, "the fabricated widget child was never started"
        check("the visibility worker stays pending before the child socket is ready",
              child_page._visible_worker.is_alive() and not child_page.stop())
        until = time.monotonic() + 8
        while not child_page.stop() and time.monotonic() < until:
            QTest.qWait(10)
        check("shutdown reaches a late child socket and waits for that child to exit",
              child_page.stop() and children[0].poll() == 0 and marker.read_text() == "quit")
        check("shutdown preserves the user's shown-widget preference", child_store.get("widget", "enabled", False))
finally:
    for child in children:
        if child.poll() is None:
            window_instance.send(quit_request.QUIT, wait=2, name=child_name)
            try:
                child.wait(3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
    pending.close()
    child_page.close()

# An existing tracker can hold its mutex while its cold Qt startup still has no socket.
late_name = "WallpaperEngineToolkit.widget-cold-test." + uuid.uuid4().hex
late_marker = Path(scratch.name) / "cold-widget-shown"
late = subprocess.Popen([
    sys.executable, "-c",
    "import sys,time; from pathlib import Path; sys.path.insert(0,sys.argv[1]); time.sleep(3); "
    "from PySide6.QtCore import QCoreApplication; from app.quit_request import QuitListener; "
    "a=QCoreApplication([]); listener=QuitListener(sys.argv[2]); "
    "listener.widget_requested.connect(lambda on: Path(sys.argv[3]).write_text(str(on))); "
    "listener.requested.connect(a.quit); sys.exit(a.exec())",
    str(Path(__file__).resolve().parent.parent), late_name, str(late_marker)])
try:
    with patch.object(quit_request, "tracker_server_name", return_value=late_name), \
            patch.object(window_instance, "already_running", return_value=True), \
            patch.object(window_instance, "launch") as launch:
        cold_store = settings()
        try:
            widget_control.set_visible(cold_store, True)
            reached = True
        except OSError:
            reached = False
        until = time.monotonic() + 1
        while not late_marker.exists() and time.monotonic() < until:
            QTest.qWait(10)
        check("a cold existing tracker gets time to open its real socket before widget restore fails",
              reached and not launch.called and late_marker.exists()
              and late_marker.read_text() == "True" and cold_store.get("widget", "enabled", False))
finally:
    if late.poll() is None:
        window_instance.send(quit_request.QUIT, wait=5, name=late_name)
        try:
            late.wait(3)
        except subprocess.TimeoutExpired:
            late.kill()
            late.wait()

class Feed(QObject):
    updated = Signal()
    results = [SimpleNamespace(monitor="Monitor1"), SimpleNamespace(monitor="Monitor2")]


profile_store = settings()
profile_store.set("widget", "enabled", True)
feed = Feed()
editor = WidgetPage(profile_store, feed=feed)
check("loading all widget controls never writes settings", not profile_store.save.called)
captions = [heading.text().casefold() for heading in editor.findChildren(Overline)]
check("fixed glass appearance has no color or global opacity controls",
      not {"opacity", "rear rectangle · playlist progress", "front rectangle · wallpaper time"} & set(captions)
      and not any(child.accessibleName() in {"Widget opacity", "Rear rectangle color", "Front rectangle color"}
                  for child in editor.findChildren(QWidget)))

design = editor.design
check("design defaults to rectangles independently from compact or expanded view",
      design.currentData() == "rectangles"
      and editor.mode.currentData() == "compact" and editor.mode.itemText(0) == "Compact"
      and editor.size_choice.accessibleName() == "Compact size")
editor.layout_mode.setCurrentIndex(1)
check("per-monitor layout selects a discovered monitor for customization",
      profile_store.get("widget", "layout", "") == "per_monitor"
      and editor.profile_selector.currentData() == "Monitor1" and not editor.target.isEnabled())
editor.mode.setCurrentIndex(1)
editor.size_choice.setCurrentIndex(2)
editor.layer.setCurrentIndex(2)
editor.locked.setChecked(True)
design.setCurrentIndex(design.findData("rings"))
captions = [heading.text().casefold() for heading in editor.findChildren(Overline)]
check("changing design preserves view and the fixed material",
      widget_options.profile(profile_store, "Monitor1").get("design") == "rings"
      and editor.mode.currentData() == "expanded"
      and not any("color" in caption or "opacity" in caption for caption in captions))

configured = widget_options.profile(profile_store, "Monitor1")
check("the page saves all requested appearance and placement controls to the selected monitor",
      all(configured[key] == value for key, value in
          {"mode": "expanded", "size": 176, "layer": "top", "locked": True}.items()))
before = profile_store.save.call_count
editor.profile_selector.setCurrentIndex(1)
check("switching the editor profile loads the other monitor without writing it",
      editor.mode.currentData() == "compact" and editor.size_choice.currentData() == 144
      and design.currentData() == "rectangles"
      and editor.layer.currentData() == "desktop" and profile_store.save.call_count == before)
editor.profile_enabled.setChecked(False)
check("the page can hide one monitor widget while keeping global visibility and the other widget",
      widget_options.chosen_profiles(profile_store, ["Monitor1", "Monitor2"]) == ["Monitor1"]
      and profile_store.get("widget", "enabled", False))
before = profile_store.save.call_count
feed.results = feed.results + [SimpleNamespace(monitor="Monitor3")]
feed.updated.emit()
check("new feed monitors appear without a filesystem scan or settings write",
      editor.profile_selector.findData("Monitor3") >= 0 and profile_store.save.call_count == before)
editor.layout_mode.setCurrentIndex(0)
editor.target.setCurrentIndex(editor.target.findData("Monitor2"))
editor.mode.setCurrentIndex(1)
design.setCurrentIndex(design.findData("rings"))
check("the expanded shared profile labels its all-monitors default accurately",
      editor.target.itemText(0) == "All monitors")
widget_options.set_option(profile_store, "default", "position", {"screen": "right", "x": 0.5, "y": 1})
with patch.object(widget_startup, "set_enabled") as startup_change:
    editor.reset.click()
    reset = widget_options.profile(profile_store)
    check("reset restores this widget's appearance and position without changing its binding or startup",
          reset["mode"] == "compact" and reset.get("design") == "rectangles"
          and reset["opacity"] == 100 and "position" not in reset
          and reset["monitor"] == "Monitor2" and reset["enabled"] and not startup_change.called
          and widget_options.profile(profile_store, "Monitor1")["mode"] == "expanded")
captions = [heading.text().casefold() for heading in editor.findChildren(Overline)]
check("reset restores rectangle design only for the selected widget",
      design.currentData() == "rectangles"
      and widget_options.profile(profile_store, "Monitor1").get("design") == "rings")

empty_store = settings()
empty_store.set("widget", "layout", "per_monitor")
empty_editor = WidgetPage(empty_store)
check("per-monitor controls explain an empty monitor list and stay inactive",
      empty_editor.profile_selector.currentData() is None and not empty_editor.appearance_panel.isEnabled()
      and not empty_store.save.called)
configured_feed = Feed()
configured_feed.results = []
configured_feed.files = SimpleNamespace(config={"user": {"general": {"user": {
    "monitormap": {"device-no-playlist": {"location": 3}}}}}})
configured_editor = WidgetPage(empty_store, feed=configured_feed)
check("configured monitors without a counted playlist still have editable widget profiles",
      configured_editor.profile_selector.currentData() == "Monitor3"
      and configured_editor.appearance_panel.isEnabled() and not empty_store.save.called)
editor.close()
empty_editor.close()
configured_editor.close()

fixture = WidgetPage(store, live=False)
with patch.object(widget_control, "set_visible", side_effect=AssertionError("live widget")), \
        patch.object(widget_startup, "enabled", side_effect=AssertionError("live registry")), \
        patch.object(widget_startup, "set_enabled", side_effect=AssertionError("live registry")):
    saved = store.save.call_count
    fixture.load_fixture("expanded")
    fixture.on_shown()
    fixture.startup()
    check("snapshot fixtures use expanded controls without machine changes",
          fixture.visible.isChecked() and fixture.mode.currentData() == "expanded"
          and store.save.call_count == saved and not fixture._poll.isActive())
    check("refreshed toggles paint the checked state",
          fixture.visible.knob_position == 1 and fixture.startup_toggle.knob_position == 1)
    fixture.load_fixture("idle")
    check("the idle fixture shows the compact default",
          not fixture.visible.isChecked() and fixture.mode.currentData() == "compact")
    fixture.show()
    fixture.load_fixture("expanded")
    until = time.monotonic() + 1
    while (fixture.visible.knob_position != 1 or fixture.startup_toggle.knob_position != 1) and time.monotonic() < until:
        QTest.qWait(10)
    check("visible refreshed toggles finish their checked animation",
          fixture.visible.knob_position == 1 and fixture.startup_toggle.knob_position == 1
          and store.save.call_count == saved)

# ---- the heart: the pointer, the keyboard and the menu, on a real window --------------------


class Hearts:
    """A widget on screen whose hearts answer as the tray's service does."""

    def __init__(self, mode="compact", design="rectangles", size=112, on=False, monitors=2, locked=False):
        store = settings()
        for key, value in dict(mode=mode, design=design, size=size, locked=locked).items():
            widget_options.set_option(store, "default", key, value)
        self.state = {f"X:/walls/{n}": on for n in range(1, monitors + 1)}
        self.readings = [SimpleNamespace(monitor=f"Monitor{n}", playlist="evening", seen=4, total=20, percent=20,
                                         current=f"X:/walls/{n}/a.mp4", current_title=f"Wall {n}")
                         for n in range(1, monitors + 1)]
        self.asked, self.changed = [], []
        self.widget = DesktopWidget(store)
        self.widget.favorite_requested.connect(self.answer)
        self.tell()
        self.widget.show()
        app.processEvents()
        self.widget.move(200, 200)
        self.widget._position_timer.stop()
        self.window = self.widget.windowHandle()

    def tell(self):
        marks = {f"Monitor{folder[-1]}": (folder, "unknown" if on is None else "on" if on else "off", "")
                 for folder, on in self.state.items()}
        self.widget.render(self.readings, {}, self.readings[0], favorites=marks)

    def answer(self, folder, on):
        self.asked.append(folder)
        if self.state[folder] is not on:
            self.state[folder] = on
            self.changed.append(folder)
        self.tell()

    def heart(self, row=0):
        heart = self.widget.rows[row].heart
        return heart.mapTo(self.widget, heart.rect().center())

    def drag(self, start, by, back=False):
        QTest.mousePress(self.window, Qt.LeftButton, Qt.NoModifier, start)
        # In steps, as a hand does it. The window follows, so a place in it does not move.
        for part in (.5, 1):
            QTest.mouseMove(self.window, start + by * part)
        moved = self.widget.pos()
        QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, start if back else start + by)
        app.processEvents()
        return moved

    def close(self):
        self.widget._position_timer.stop()
        self.widget.close()


far = QApplication.startDragDistance()
for mode, design, size, least in (("compact", "rectangles", 112, 24), ("compact", "rings", 112, 24),
                                  ("compact", "rectangles", 176, 35), ("expanded", "rings", 144, 26)):
    hearts = Hearts(mode, design, size)
    widget, heart = hearts.widget, hearts.widget.rows[0].heart
    where = f"{design} {mode} {size}"
    check(f"{where}: the heart takes the pointer in at least {least} px, with a hand",
          min(heart.width(), heart.height()) >= least and heart.cursor().shape() == Qt.PointingHandCursor
          and widget.rows[0].rect().contains(heart.geometry()))
    QTest.mousePress(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
    pressed = list(hearts.asked)
    QTest.mouseRelease(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
    check(f"{where}: a click acts on release", pressed == [] and hearts.asked == ["X:/walls/1"])
    check(f"{where}: and is no move, so no place is saved", not widget._position_timer.isActive())
    QTest.mouseClick(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
    check(f"{where}: another click takes it back", hearts.asked == ["X:/walls/1"] * 2 and not hearts.state["X:/walls/1"])
    hearts.asked.clear()
    QTest.mouseDClick(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
    check(f"{where}: a double-click changes it once and keeps the view",
          hearts.asked == ["X:/walls/1"] and widget.mode == mode)
    hearts.asked.clear()
    before = widget.pos()
    moved = hearts.drag(hearts.heart(), QPoint(4 * far, 2 * far))
    check(f"{where}: a drag from the heart moves the widget and changes nothing", moved != before and not hearts.asked)
    hearts.close()

hearts = Hearts()
before = hearts.widget.pos()
moved = hearts.drag(hearts.heart(), QPoint(far - 2, 0))
check("a hand that shakes a little still clicks", moved == before and hearts.asked == ["X:/walls/1"])
hearts.asked.clear()
QTest.mousePress(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
hearts.readings[0].current, hearts.state = "X:/walls/9/a.mp4", {"X:/walls/9": False, "X:/walls/2": False}
hearts.widget.render(hearts.readings, {}, hearts.readings[0], favorites={"Monitor1": ("X:/walls/9", "off", "")})
QTest.mouseRelease(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
check("a wallpaper that changes under the pressed heart is not the one clicked", not hearts.asked)
QTest.mouseDClick(hearts.window, Qt.LeftButton, Qt.NoModifier, QPoint(80, 80))
check("a double-click elsewhere still switches the view", hearts.widget.mode == "expanded" and not hearts.asked)
hearts.close()

hearts = Hearts()
other = QWidget()
other.move(600, 600)
other.show()
other.activateWindow()
app.processEvents()
QTest.mouseMove(hearts.window, QPoint(90, 90))
QTest.mouseMove(hearts.window, hearts.heart())
until = time.monotonic() + 20
while not QToolTip.isVisible() and time.monotonic() < until:
    QTest.qWait(20)
check("the heart's tool tip shows although the widget is not the active window, as on a desktop",
      not hearts.widget.isActiveWindow() and QToolTip.text() == "Add to favorites")
QToolTip.hideText()
other.close()
hearts.close()

hearts = Hearts("expanded")
QTest.mouseMove(hearts.window, QPoint(200, 60))
QTest.mouseMove(hearts.window, hearts.heart(1))
app.processEvents()
shown = hearts.widget.testAttribute(Qt.WA_AlwaysShowToolTips)
hearts.widget._toggle_mode()
check("rows made anew under the pointer do not leave the widget's own tool tip on",
      shown and not hearts.widget.testAttribute(Qt.WA_AlwaysShowToolTips))
hearts.close()

hearts = Hearts()
widget, heart = hearts.widget, hearts.widget.rows[0].heart


def let_go():
    """The button comes up over the heart, for a press that is no longer one."""
    QTest.mouseRelease(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
    return not hearts.asked and not widget._position_timer.isActive()


QTest.mousePress(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
widget.hide()
widget.show()
app.processEvents()
widget._position_timer.stop()
check("a heart pressed as the widget was hidden is not clicked later", let_go())
QTest.mousePress(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
widget.show_options()
widget._menu.close()
check("nor one pressed as the menu opened", let_go())
QTest.mouseDClick(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
check("the end of a double-click on the heart is no move", hearts.asked == ["X:/walls/1"]
      and not widget._position_timer.isActive())
hearts.asked.clear()
QTest.mousePress(heart, Qt.LeftButton)
QTest.mouseDClick(heart, Qt.LeftButton)
check("and leaves no press behind", widget._pressed is None)
hearts.close()

hearts = Hearts(locked=True)
before = hearts.widget.pos()
QTest.mouseClick(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
check("a locked widget takes a click on its heart", hearts.asked == ["X:/walls/1"])
moved = hearts.drag(hearts.heart(), QPoint(8 * far, 0))
check("a locked widget is not dragged by it, and letting go elsewhere is no click",
      moved == before and hearts.asked == ["X:/walls/1"])
hearts.close()

hearts = Hearts("expanded")
QTest.mouseClick(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart(1))
check("each row's heart is its own monitor's", hearts.asked == ["X:/walls/2"])
hearts.asked.clear()
hearts.widget.rows[1].setFocus()
QTest.keyClick(hearts.widget.rows[1], Qt.Key_Space)
check("Space changes the focused row's", hearts.asked == ["X:/walls/2"])
hearts.asked.clear()
hearts.widget.rows[1].pause_button.setFocus()
QTest.keyClick(hearts.widget.rows[1].pause_button, Qt.Key_Space)
check("and still presses a focused button", not hearts.asked)
hearts.widget.setFocus()
QTest.keyClick(hearts.widget, Qt.Key_Space)
check("with no row in focus it changes nothing", not hearts.asked)
menu = hearts.widget.build_menu(hearts.widget.rows[1])
check("the menu's third item names the monitor when there are several",
      [a.text() for a in menu.actions()][:3] == ["Pause all monitors", "Next wallpaper · Monitor2", "Add to favorites · Monitor2"]
      and menu.actions()[2].isEnabled())
menu.actions()[2].trigger()
check("it changes that monitor's", hearts.asked == ["X:/walls/2"])
skipped = []
hearts.widget.player_requested.connect(lambda *what: skipped.append(what))
menu.actions()[1].trigger()
check("and Next is that monitor's too", skipped == [("next", "Monitor2")])
with patch.object(hearts.widget, "show_options") as options:
    row = hearts.widget.rows[1]
    at = row.mapTo(hearts.widget, QPoint(200, 60))
    QApplication.sendEvent(hearts.widget, QContextMenuEvent(QContextMenuEvent.Mouse, at, hearts.widget.mapToGlobal(at)))
    check("a right-click opens the menu of the row under the pointer", options.call_args.args[1] is row)
hearts.close()

hearts = Hearts()
QTest.keyClick(hearts.widget, Qt.Key_Space)
check("a compact widget's Space needs no row in focus", hearts.asked == ["X:/walls/1"])
check("the menu's words follow the state", hearts.widget.build_menu().actions()[2].text() == "Remove from favorites")
hearts.widget.rows[0].setFocus()
with patch.object(hearts.widget, "_menu", create=True):
    QTest.keyClick(hearts.widget.rows[0], Qt.Key_Return)
    check("Enter still opens the menu", hearts.widget._menu.isVisible())
    hearts.widget._menu.close()
menu = hearts.widget.build_menu()
hearts.asked.clear()
hearts.changed.clear()
hearts.state["X:/walls/1"] = not hearts.state["X:/walls/1"]
hearts.tell()
menu.actions()[2].trigger()
check("a mark changed from elsewhere under the open menu is not turned into the opposite of its words",
      not hearts.changed)
hearts.state["X:/walls/1"] = not hearts.state["X:/walls/1"]
hearts.tell()
menu.actions()[2].trigger()
check("while one that is again what the menu says is changed", hearts.changed == ["X:/walls/1"])
hearts.state["X:/walls/1"] = None
hearts.asked.clear()
hearts.tell()
QTest.mouseClick(hearts.window, Qt.LeftButton, Qt.NoModifier, hearts.heart())
QTest.keyClick(hearts.widget.rows[0], Qt.Key_Space)
unknown = hearts.widget.build_menu().actions()[2]
check("while it is not known neither a click nor Space nor the menu changes it",
      not hearts.asked and unknown.text() == "Add to favorites" and not unknown.isEnabled())
check("and there is no hand over it", hearts.widget.rows[0].heart.cursor().shape() != Qt.PointingHandCursor)
hearts.close()

page.close()
fixture.close()
print("\nPASSED %d/%d" % (sum(results), len(results)))
scratch.cleanup()
sys.exit(0 if all(results) else 1)
