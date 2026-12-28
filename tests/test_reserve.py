"""Subscriptions missing from reserve and current wallpapers, using fabricated libraries."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

scratch = tempfile.TemporaryDirectory(prefix="reserve-test-")
TMP = Path(scratch.name)
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from app import animations, services, theme
from app.engines import file_copy
from app.engines import we_memory
from app.engines import reserve as engine
from app.engines import steam_ugc
from app.engines.favorites import NOT_CARRIED, FavoritesStore
from app.engines.rotator.config import Config
from app.engines.steam_api import ItemDetails, Profile, SteamError
from app.engines.steam_ugc import ItemState, SteamUgc, UgcError
from app.pages.reserve import ReservePage
from app.pages.cleaner import CleanerPage
from app.pages.rotator import RotatorPage
from app.pages.settings import SettingsPage
from app.services import snapshot as snapshot_module
from app.settings import Settings
from app.ui.kit import FavoritesButton, StepList
from fake_favorites import FakeFavorites

qt = QApplication(sys.argv)
theme.apply(qt)
animations.ENABLED = False
snapshot_module.compute = lambda keys, data_dir: {}     # count nothing on this machine
# A worker that outlives its test's stand-in must not find the real library.
steam_ugc.find_steam_api = lambda _hint=None: None


def wallpaper(root, name, item=None):
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "project.json").write_text(json.dumps({
        "title": "Garden " + name, "type": "video", "file": "video.mp4",
        "workshopid": item or name,
    }), encoding="utf-8")
    (folder / "video.mp4").write_bytes(b"video" * 50)
    return folder


class Ugc:
    def __init__(self, states):
        self.flags = states
        self.asked = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def state(self, item):
        self.asked.append(item)
        return ItemState(item, self.flags.get(item, 0))


class Client:
    def details(self, ids, **_):
        return {i: ItemDetails(i, True, creator="76561198000000001") for i in ids}

    def profiles(self, ids, **_):
        return {i: Profile(i, name="Mira") for i in ids}


def wait_for(condition, seconds=60):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        qt.processEvents()
        if condition():
            return True
        time.sleep(.005)
    return condition()


class ReserveTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(dir=TMP))
        self.workshop = self.root / "431960"
        self.workshop.mkdir()
        self.reserve = self.root / "reserve"
        self.reserve.mkdir()
        self.source = wallpaper(self.workshop, "1001")
        self.ugc = Ugc({"1001": 5})
        self.options = dict(workshop=self.workshop, ugc=self.ugc, client=Client(),
                            index_path=self.root / "index.json", cache_path=self.root / "cache.sqlite")

    def test_only_active_ready_valid_subscriptions_missing_from_this_reserve(self):
        for name in ("1002", "1003", "1004", "1005", "1006", "1007"):
            wallpaper(self.workshop, name)
        self.ugc.flags.update({"1002": 4, "1003": 21, "1004": 5, "1005": 5,
                               "1006": 5, "1007": 5})
        (self.workshop / "1004" / "project.json").write_text("[]")
        (self.workshop / "1005" / "video.mp4").unlink()
        (self.workshop / "1006" / "video.mp4").write_bytes(b"")
        wallpaper(self.reserve, "renamed-copy", "1007")
        (self.workshop / "1008").mkdir()  # shader leftovers
        rows = engine.scan(str(self.reserve), **self.options).rows
        self.assertEqual([Path(r.folder).name for r in rows], ["1001"])
        self.assertEqual((rows[0].author, rows[0].kind), ("Mira", "video"))
        self.assertEqual(rows[0].size, sum(p.stat().st_size for p in self.source.iterdir()))
        other = self.root / "another-reserve"
        other.mkdir()
        self.assertIn("1007", [Path(r.folder).name for r in engine.scan(str(other), **self.options).rows])

    def test_missing_reserve_and_steam_errors_never_become_an_empty_success(self):
        with self.assertRaises(ValueError):
            engine.scan("", **self.options)
        with self.assertRaises(OSError):
            engine.scan(str(self.root / "missing"), **self.options)
        with patch.object(self.ugc, "state", side_effect=UgcError("Steam offline")):
            with self.assertRaisesRegex(UgcError, "offline"):
                engine.scan(str(self.reserve), **self.options)
        with patch.object(Client, "details", side_effect=SteamError("offline")):
            result = engine.scan(str(self.reserve), **self.options)
        self.assertEqual(len(result.rows), 1)
        self.assertIn("author", result.warning.lower())

    def test_scan_excludes_both_folders_and_does_not_reuse_ids_from_old_paths(self):
        current = self.root / "current"
        current.mkdir()
        for item in ("1002", "1003", "1004", "1005"):
            wallpaper(self.workshop, item)
            self.ugc.flags[item] = 5
        wallpaper(self.reserve, "renamed-reserve", "1002")
        wallpaper(current, "renamed-current", "1003")
        (current / "1004").mkdir()  # A matching folder name also prevents duplicates.
        wallpaper(current, "unrelated", "9999")
        result = engine.scan(str(self.reserve), current=str(current), **self.options)
        self.assertEqual([Path(r.folder).name for r in result.rows], ["1001", "1005"])
        self.assertEqual(result.checked, 5)
        other = self.root / "other-current"
        other.mkdir()
        result = engine.scan(str(self.reserve), current=str(other), **self.options)
        self.assertEqual([Path(r.folder).name for r in result.rows], ["1001", "1003", "1004", "1005"])

    def test_copy_rechecks_current_folder_after_scan_and_preserves_originals(self):
        current = self.root / "current"
        current.mkdir()
        rows = engine.scan(str(self.reserve), current=str(current), **self.options).rows
        self.assertEqual(len(rows), 1)
        existing = wallpaper(current, "renamed-current", "1001")
        before = {p: p.read_bytes() for root in (self.source, existing) for p in root.iterdir()}
        with self.assertRaisesRegex(FileExistsError, "current wallpapers"):
            engine.copy_to_reserve(rows[0].folder, str(self.reserve), current=str(current), ugc=self.ugc)
        self.assertEqual(list(self.reserve.iterdir()), [])
        self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_unreadable_current_folder_prevents_scan_and_copy(self):
        missing = str(self.root / "missing-current")
        with self.assertRaises(OSError):
            engine.scan(str(self.reserve), current=missing, **self.options)
        with self.assertRaises(OSError):
            engine.copy_to_reserve(str(self.source), str(self.reserve), current=missing, ugc=self.ugc)
        self.assertEqual(list(self.reserve.iterdir()), [])
        self.assertTrue(self.source.exists())

    def test_packed_scenes_are_listed_and_copied_with_their_original_files(self):
        sources = []
        for number, payload in enumerate(("scene.json", "gifscene.json", "media/SCENE.JSON"), 1002):
            folder = wallpaper(self.workshop, str(number))
            (folder / "video.mp4").unlink()
            (folder / "project.json").write_text(json.dumps({
                "title": payload, "type": "Scene", "file": payload,
            }))
            packed = folder / Path(payload).with_suffix(".pkg")
            packed.parent.mkdir(parents=True, exist_ok=True)
            packed.write_bytes(b"packed scene")
            self.ugc.flags[str(number)] = 5
            sources.append(folder)
        result = engine.scan(str(self.reserve), **self.options)
        self.assertEqual({Path(row.folder).name for row in result.rows}, {"1001", "1002", "1003", "1004"})
        self.assertEqual(result.skipped, 0)
        for folder in sources:
            with self.subTest(folder=folder.name):
                before = {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}
                target = Path(engine.copy_to_reserve(str(folder), str(self.reserve), ugc=self.ugc))
                self.assertEqual({p.relative_to(target): p.read_bytes() for p in target.rglob("*") if p.is_file()}, before)
                self.assertEqual({p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}, before)

    def test_package_fallback_rejects_missing_empty_unrelated_and_escaped_payloads(self):
        cases = (
            ("scene", "scene.json", {}),
            ("scene", "scene.json", {"scene.pkg": b""}),
            ("scene", "scene.json", {"other.pkg": b"packed"}),
            ("scene", "scene.json", {"scene.json": b"", "scene.pkg": b"packed"}),
            ("scene", "../outside.json", {"outside.pkg": b"packed"}),
            ("video", "clip.mp4", {"clip.pkg": b"packed"}),
            ("web", "index.html", {"index.pkg": b"packed"}),
        )
        for number, (kind, payload, contents) in enumerate(cases, 1002):
            folder = wallpaper(self.workshop, str(number))
            (folder / "video.mp4").unlink()
            (folder / "project.json").write_text(json.dumps({"type": kind, "file": payload}))
            for name, data in contents.items():
                (folder / name).write_bytes(data)
            self.ugc.flags[str(number)] = 5
            with self.subTest(kind=kind, payload=payload, contents=contents):
                with self.assertRaises(ValueError):
                    engine.copy_to_reserve(str(folder), str(self.reserve), ugc=self.ugc)
        result = engine.scan(str(self.reserve), **self.options)
        self.assertEqual([Path(row.folder).name for row in result.rows], ["1001"])
        self.assertEqual(result.skipped, len(cases))
        self.assertEqual(list(self.reserve.iterdir()), [])

    def test_copy_retains_subscription_and_source_with_byte_progress_and_no_overwrite(self):
        before = {p.name: p.read_bytes() for p in self.source.iterdir()}
        progress = []
        target = engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc,
                                        on_progress=lambda done, total: progress.append((done, total)))
        self.assertEqual({p.name: p.read_bytes() for p in Path(target).iterdir()}, before)
        self.assertEqual({p.name: p.read_bytes() for p in self.source.iterdir()}, before)
        self.assertEqual(progress[-1], (sum(map(len, before.values())),) * 2)
        self.assertTrue(all(a[0] <= b[0] for a, b in zip(progress, progress[1:])))
        with self.assertRaises(FileExistsError):
            engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc)
        self.assertEqual(list(self.root.glob(".toolkit-reserve-*")), [])

    def test_revalidation_and_failure_cleanup(self):
        self.ugc.flags["1001"] = 4
        with self.assertRaises(ValueError):
            engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc)
        self.ugc.flags["1001"] = 5
        for options in (dict(cancelled=lambda: True), {}):
            with patch.object(file_copy, "verify_copy", side_effect=OSError("verify failed")):
                with self.assertRaises((OSError, InterruptedError)):
                    engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc, **options)
            self.assertTrue(self.source.exists())
            self.assertEqual(list(self.reserve.iterdir()), [])
            self.assertEqual(list(self.root.glob(".toolkit-reserve-*")), [])
        wallpaper(self.reserve, "renamed", "1001")
        with self.assertRaises(FileExistsError):
            engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc)

    def test_changed_project_type_is_rejected_before_copy(self):
        project = json.loads((self.source / "project.json").read_text())
        project["type"] = "screensaver"
        (self.source / "project.json").write_text(json.dumps(project))
        with self.assertRaisesRegex(ValueError, "wallpaper"):
            engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc)
        self.assertEqual(list(self.reserve.iterdir()), [])

    def test_stop_after_item_details_does_not_start_profile_requests(self):
        stopped = threading.Event()
        client = Client()
        def details(ids, **options):
            stopped.set()
            return Client.details(client, ids)
        with patch.object(client, "details", side_effect=details), \
             patch.object(client, "profiles") as profiles:
            with self.assertRaises(InterruptedError):
                engine.scan(str(self.reserve), **{**self.options, "client": client}, cancelled=stopped.is_set)
            profiles.assert_not_called()

    def test_stop_during_indexing_is_cancellation_instead_of_failure(self):
        stopped = threading.Event()
        def refresh(*args, **kwargs):
            stopped.set()
            return SimpleNamespace(missing=[], complete=False)
        with patch.object(engine.LibraryIndex, "refresh", side_effect=refresh):
            with self.assertRaises(InterruptedError):
                engine.reserve_ids(str(self.reserve), cancelled=stopped.is_set)

    def test_payload_escape_is_invalid(self):
        (self.root / "outside.mp4").write_bytes(b"not wallpaper content")
        for payload in ("../outside.mp4", str(self.root / "outside.mp4"), "", "video.mp4/../absent"):
            (self.source / "project.json").write_text(json.dumps({"file": payload, "type": "video"}))
            self.assertEqual(engine.scan(str(self.reserve), **self.options).rows, [])

    def test_stop_during_copy_and_publish_collision_leave_no_partial_output(self):
        stopped = threading.Event()
        def progress(done, total):
            if done:
                stopped.set()
        with self.assertRaises(InterruptedError):
            engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc,
                                   cancelled=stopped.is_set, on_progress=progress)
        self.assertTrue(self.source.exists())
        self.assertEqual(list(self.reserve.iterdir()), [])
        self.assertEqual(list(self.root.glob(".toolkit-reserve-*")), [])
        def collide(done, total):
            target = self.reserve / "1001"
            if not target.exists():
                target.mkdir()
                (target / "keep.txt").write_text("keep")
        with self.assertRaises(FileExistsError):
            engine.copy_to_reserve(str(self.source), str(self.reserve), ugc=self.ugc, on_progress=collide)
        self.assertEqual((self.reserve / "1001" / "keep.txt").read_text(), "keep")
        self.assertEqual(list(self.root.glob(".toolkit-reserve-*")), [])

    def test_steam_connections_cannot_shut_down_another_tools_connection(self):
        lib = SimpleNamespace(SteamAPI_InitFlat=Mock(return_value=0), SteamAPI_Shutdown=Mock(),
                              SteamAPI_SteamUGC_v020=Mock(return_value=123))
        with patch("app.engines.steam_ugc.find_steam_api", return_value=self.root / "steam_api64.dll"), \
             patch("app.engines.steam_ugc.ctypes.CDLL", return_value=lib), \
             patch.object(SteamUgc, "_bind"):
            first, second = SteamUgc(), SteamUgc()
            first.connect()
            entered, opened = threading.Event(), threading.Event()
            def connect():
                entered.set()
                with second:
                    opened.set()
            thread = threading.Thread(target=connect, daemon=True)
            thread.start()
            self.assertTrue(entered.wait(1))
            try:
                self.assertFalse(opened.wait(.1), "A second tool opened the process-wide Steam API")
                self.assertEqual(lib.SteamAPI_Shutdown.call_count, 0)
            finally:
                first.close()
                thread.join(2)
            self.assertTrue(opened.is_set())
            self.assertEqual(lib.SteamAPI_Shutdown.call_count, 2)
            lib.SteamAPI_InitFlat.side_effect = UgcError("offline")
            with self.assertRaises(UgcError):
                SteamUgc().connect()
            lib.SteamAPI_InitFlat.side_effect = None
            opened.clear()
            thread = threading.Thread(target=connect, daemon=True)
            thread.start()
            thread.join(2)
            self.assertTrue(opened.is_set(), "A failed connection kept the Steam lock")

    def test_stop_interrupts_wait_for_another_tools_steam_connection(self):
        lib = SimpleNamespace(SteamAPI_InitFlat=Mock(return_value=0), SteamAPI_Shutdown=Mock(),
                              SteamAPI_SteamUGC_v020=Mock(return_value=123))
        with patch("app.engines.steam_ugc.find_steam_api", return_value=self.root / "steam_api64.dll"), \
             patch("app.engines.steam_ugc.ctypes.CDLL", return_value=lib), \
             patch.object(SteamUgc, "_bind"):
            stopped = threading.Event()
            try:
                second = SteamUgc(cancelled=stopped.is_set)
            except TypeError:
                self.fail("Steam connections cannot yet cancel while waiting")
            errors = []
            def connect():
                try:
                    with second:
                        self.fail("Stopped connection must not initialize Steam")
                except InterruptedError as error:
                    errors.append(error)
            first = SteamUgc().connect()
            try:
                thread = threading.Thread(target=connect, daemon=True)
                thread.start()
                stopped.set()
                thread.join(1)
                self.assertFalse(thread.is_alive(), "Stop is waiting for the other tool to release Steam")
                self.assertEqual(len(errors), 1)
                self.assertEqual(lib.SteamAPI_InitFlat.call_count, 1)
            finally:
                first.close()

    def favorites_page(self, *items, on=(), **state):
        """A page with a service in memory and no favorites file yet, listing `items` of
        the Workshop folder."""
        FavoritesStore().path.unlink(missing_ok=True)
        svc = services.Services(data_dir=self.root / "data")
        services.install(svc)
        self.addCleanup(services.install, None)
        service = FakeFavorites(on=[str(self.workshop / item) for item in on])
        for name, value in state.items():
            setattr(service, name, value)
        page = ReservePage(Settings({}), svc, Config(source=str(self.reserve), destination=""),
                           favorites=service)
        self.addCleanup(page.deleteLater)
        rows = [engine.Wallpaper(str(self.workshop / item), "Garden " + item, size=300) for item in items]
        page._scanned(engine.Scan(rows, len(rows)))
        return page, service, rows

    def test_hearts_on_the_page(self):
        page, service, rows = self.favorites_page("1001", "1002", "1003", on=["1002"])
        page.resize(1000, 700)
        page.show()
        qt.processEvents()
        table = page.table
        self.assertEqual([page.model.cell(r, 1).mark for r in rows], ["off", "on", "off"])
        self.assertEqual(page.findChildren(FavoritesButton), [], "nothing here is filtered by favorites")
        def click(row):
            middle = table.rowViewportPosition(row) + table.rowHeight(row) / 2
            QTest.mouseClick(table.viewport(), Qt.LeftButton, pos=table.mark_box(1, middle).center().toPoint())
        with patch("app.pages.reserve.open_in_explorer") as explorer:
            click(0)
            explorer.assert_not_called()
        self.assertEqual(service.calls[-1], ("toggle", rows[0].folder))
        self.assertEqual(page.selected, set(), "a heart checked its row")
        table.setCurrentIndex(page.model.index(2, 1))
        QTest.keyClick(table, Qt.Key_D, Qt.ControlModifier)
        self.assertIs(service.value(rows[2].folder), True)
        QTest.keyClick(table, Qt.Key_Space)
        self.assertEqual(page.selected, {rows[2].folder})
        service.toggle(rows[0].folder)
        table.sort_by_mark(Qt.AscendingOrder)
        self.assertEqual([page.model.item_at(i) for i in range(3)], [rows[1], rows[2], rows[0]])
        # while a copy runs: the hearts of the rows, and nothing else of them
        page.acting = True
        page._render()
        click(0)
        self.assertEqual(service.calls[-1], ("toggle", rows[1].folder))
        QTest.keyClick(table, Qt.Key_Space)
        self.assertEqual(page.selected, {rows[2].folder})
        self.assertFalse(table._animates())

    def test_refresh_reads_steams_list_and_opening_the_page_does_not(self):
        page, service, _ = self.favorites_page("1001")
        page._scanned_folders = None
        with patch.object(engine, "scan", return_value=engine.Scan([], 1)):
            page.on_shown()
            self.assertTrue(wait_for(lambda: not page.scanning))
            self.assertNotIn(("refresh", True), service.calls)
            self.assertIn(("poll",), service.calls)
            page.refresh.click()
            self.assertTrue(wait_for(lambda: not page.scanning))
        self.assertEqual(service.calls.count(("refresh", True)), 1)

    def test_page_copies_with_the_marks_shown_as_the_copy_starts(self):
        page, service, rows = self.favorites_page("1001", "1002", on=["1001"])
        wallpaper(self.workshop, "1002")
        self.ugc.flags["1002"] = 5
        copy, held = file_copy.copy_to_reserve, threading.Event()
        def slow(*args, **options):
            held.wait(5)
            return copy(*args, **options)
        with patch.object(engine, "SteamUgc", return_value=self.ugc), \
             patch.object(file_copy, "copy_to_reserve", side_effect=slow):
            self.assertTrue(page.copy_all())
            for row in rows:
                service.toggle(row.folder)      # the Workshop's from now on, not the copies'
            service.calls.clear()
            held.set()
            self.assertTrue(wait_for(lambda: not page.acting))
        seen = FavoritesStore().snapshot()
        self.assertEqual([seen.value(self.reserve / item) for item in ("1001", "1002")], [True, False])
        self.assertIn(("poll",), service.calls)
        self.assertEqual(page.messages[-1][0], "ok")
        self.assertNotIn("favorite", page.messages[-1][1])

    def test_page_waits_for_steams_list_that_was_never_read(self):
        page, service, rows = self.favorites_page("1001", unread=True)
        with patch.object(engine, "copy_to_reserve", return_value="kept") as copy, \
             patch.object(engine, "reserve_ids", return_value=set()):
            self.assertTrue(page.copy_all())
            self.assertTrue(page.acting)
            self.assertEqual(service.calls[-1], ("refresh", True))
            self.assertEqual(page.current.text(), "Reading Steam's favorites…")
            self.assertEqual(page.services.jobs.running()[0].phase_text, "Reading Steam's favorites…")
            self.assertFalse(page.copy_all())
            self.assertFalse(wait_for(lambda: copy.called, .05))
            service.end_read("an earlier read", number=0)
            self.assertFalse(wait_for(lambda: copy.called, .05), "started by a read it did not ask for")
            service.unread, service.on = False, {("steam", "1001")}
            service.end_read()
            self.assertNotEqual(page.services.jobs.running()[0].phase_text, "Reading Steam's favorites…")
            self.assertTrue(wait_for(lambda: not page.acting))
            self.assertTrue(FavoritesStore().snapshot().is_local("kept"))
            service.end_read()                  # a later read starts nothing
            self.assertFalse(page.acting)
            self.assertEqual(copy.call_count, 1)

    def test_stop_while_steams_list_is_read(self):
        page, service, rows = self.favorites_page("1001", unread=True)
        with patch.object(engine, "copy_to_reserve") as copy:
            page.copy_all()
            page.stop.click()
            self.assertFalse(page.acting)
            service.end_read()
            self.assertFalse(wait_for(lambda: copy.called, .05))
        self.assertEqual(page.model.items(), rows)
        self.assertIn("Stopped", page.messages[-1][1])
        self.assertEqual(page.services.jobs.last_finished("reserve").result, "stopped")

    def three(self, on):
        """A page with three wallpapers to copy."""
        for item in ("1002", "1003"):
            wallpaper(self.workshop, item)
            self.ugc.flags[item] = 5
        page, service, rows = self.favorites_page("1001", "1002", "1003", on=on)
        page.config.destination = str(self.root / "myprojects")
        (self.root / "myprojects").mkdir()
        page._scanned_folders = (page.config.source, page.config.destination)
        return page, rows

    def test_only_a_finished_copy_changes_a_mark(self):
        page, rows = self.three(on=["1003"])
        FavoritesStore().carry_many({"1001": True, "1002": True})     # old copies', long gone
        copy = file_copy.copy_to_reserve
        def failing(folder, *args, **options):
            if folder == rows[1].folder:
                raise OSError("disk full")
            return copy(folder, *args, **options)
        with patch.object(engine, "SteamUgc", return_value=self.ugc), \
             patch.object(file_copy, "copy_to_reserve", side_effect=failing):
            page.copy_all()
            self.assertTrue(wait_for(lambda: not page.acting))
        self.assertEqual(FavoritesStore().snapshot().local, {"1002", "1003"})

    def test_a_locked_favorites_file_costs_the_job_one_wait_and_loses_no_mark(self):
        for cleared in (True, False):
            with self.subTest(cleared=cleared):
                self.setUp()
                page, rows = self.three(on=["1001", "1003"])
                FavoritesStore().carry_many({"1002": True})
                held = sqlite3.connect(FavoritesStore().path, isolation_level=None, check_same_thread=False)
                held.execute("BEGIN IMMEDIATE")
                copy, waits, write = file_copy.copy_to_reserve, [], FavoritesStore.carry_many
                def copying(folder, *args, **options):
                    if cleared and folder == rows[2].folder:
                        held.close()
                    return copy(folder, *args, **options)
                def carry_many(store, marks, wait=True):
                    waits.append(wait)
                    return write(store, marks, wait)
                with patch.object(engine, "SteamUgc", return_value=self.ugc), \
                     patch.object(FavoritesStore, "wait", .2), \
                     patch.object(FavoritesStore, "carry_many", carry_many), \
                     patch.object(file_copy, "copy_to_reserve", side_effect=copying):
                    page.copy_all()
                    self.assertTrue(wait_for(lambda: not page.acting))
                held.close()
                self.assertEqual(page.model.rowCount(), 0)
                local, words = FavoritesStore().snapshot().local, page.messages[-1][1]
                if cleared:
                    self.assertEqual((waits, local), ([False] * 3, {"1001", "1003"}))
                    self.assertNotIn("favorite", words)
                else:
                    self.assertEqual((waits, local), ([False] * 3 + [True], {"1002"}))
                    self.assertIn("2 without their favorite, 1 may show an old favorite mark; "
                                  "see the To reserve log.", words)

    def test_page_copies_and_says_so_when_the_favorite_is_not_known(self):
        for item in ("1002", "1003"):
            wallpaper(self.workshop, item)
            self.ugc.flags[item] = 5
        with patch.object(engine, "SteamUgc", return_value=self.ugc):
            page, service, rows = self.favorites_page("1001", unread=True)
            page.copy_all()
            service.end_read("Steam is not running")
            self.assertTrue(wait_for(lambda: not page.acting))
            tone, words = page.messages[-1]
            self.assertEqual(tone, "warn")
            self.assertRegex(words, f"^1 wallpaper copied to reserve · .*; {NOT_CARRIED}\\.$")
            self.assertEqual(page.model.rowCount(), 0)
            # an unreadable file is not worth waiting for
            page, service, rows = self.favorites_page("1002", "1003", problem="no database")
            page.copy_all()
            self.assertNotIn(("refresh", True), service.calls)
            self.assertTrue(wait_for(lambda: not page.acting))
        self.assertIn("2 wallpapers copied to reserve", page.messages[-1][1])
        self.assertIn("2 without their favorite", page.messages[-1][1])

    def test_page_selection_totals_and_partial_batch_failure_on_a_worker(self):
        svc = services.Services(data_dir=self.root / "data")
        services.install(svc)
        page = ReservePage(Settings({}), svc, Config(source=str(self.reserve), destination=""))
        row = engine.Wallpaper(str(self.source), "Garden", author="Mira", kind="video", size=300)
        other = engine.Wallpaper(str(self.workshop / "1002"), "Other", size=200)
        page._scanned(engine.Scan([row, other], 2))
        self.assertIn("500 B", page.footer.text())
        page.select_all()
        self.assertEqual(len(page.selected), 2)
        self.assertTrue(page.copy_selected.isEnabled())
        self.assertEqual(page.model.cell(row, 2), "Mira")
        page.table.setCurrentIndex(page.model.index(0, 0))
        QTest.keyClick(page.table, Qt.Key_Space)
        self.assertEqual(len(page.selected), 1)
        QTest.keyClick(page.table, Qt.Key_A, Qt.ControlModifier)
        self.assertEqual(len(page.selected), 2)
        threads = []
        def copy(folder, reserve, **options):
            threads.append(threading.get_ident())
            options["on_progress"](100, 300)
            if folder == other.folder:
                raise OSError("disk full")
            return str(self.reserve / "1001")
        with patch.object(engine, "copy_to_reserve", side_effect=copy):
            self.assertTrue(page.copy_all())
            self.assertFalse(page.copy_all())
            self.assertTrue(wait_for(lambda: not page.acting))
        self.assertEqual(page.model.items(), [other])
        self.assertIn("disk full", other.note)
        self.assertTrue(all(t != threading.get_ident() for t in threads))
        self.assertEqual(svc.jobs.last_finished(page.key).result, "problems")
        page.deleteLater()
        services.install(None)

    def test_scan_is_lazy_and_failed_refresh_keeps_previous_rows(self):
        page = ReservePage(Settings({}), config=Config(source=str(self.reserve), destination=""))
        with patch.object(engine, "scan", return_value=engine.Scan([], 1)) as scan:
            qt.processEvents()
            scan.assert_not_called()
            page.on_shown()
            self.assertTrue(wait_for(lambda: not page.scanning))
            page.on_shown()
            self.assertEqual(scan.call_count, 1)
        row = engine.Wallpaper(str(self.source), "Garden", size=300)
        page._scanned(engine.Scan([row], 1))
        page._scanned(UgcError("Steam offline"))
        self.assertEqual(page.model.items(), [row])
        self.assertIn("offline", page.problem.body())
        page.deleteLater()

    def test_page_rescans_when_either_folder_changes_and_rejects_stale_results(self):
        config = Config(source=str(self.reserve), destination=str(self.root / "current"))
        page = ReservePage(Settings({}), config=config)
        row = engine.Wallpaper(str(self.source), "Garden", size=300)
        with patch.object(engine, "scan", return_value=engine.Scan([row], 1)) as scan:
            page.on_shown()
            self.assertTrue(wait_for(lambda: not page.scanning))
            self.assertEqual(scan.call_args.args, (config.source,))
            self.assertEqual(scan.call_args.kwargs["current"], config.destination)
            for name in ("destination", "source"):
                previous = config.source, config.destination
                setattr(config, name, str(self.root / (name + "-changed")))
                self.assertFalse(page._can_copy())
                self.assertFalse(page.copy_all())
                page._scanned(engine.Scan([], 1), previous)
                self.assertEqual(page.model.items(), [row])
                self.assertIn("changed during the scan", page.problem.body())
                page.on_shown()
                self.assertTrue(wait_for(lambda: not page.scanning))
                self.assertTrue(page._can_copy())
            self.assertEqual(scan.call_count, 3)
        page.deleteLater()

    def test_page_rechecks_both_folders_before_batch_copy(self):
        current = self.root / "current"
        current.mkdir()
        svc = services.Services(data_dir=self.root / "data")
        services.install(svc)
        page = ReservePage(Settings({}), svc, Config(source=str(self.reserve), destination=str(current)))
        row = engine.Wallpaper(str(self.source), "Garden", size=300)
        page._scanned(engine.Scan([row], 1))
        wallpaper(current, "renamed-current", "1001")
        try:
            with patch.object(engine, "SteamUgc", return_value=self.ugc), \
                 patch.object(file_copy, "copy_to_reserve") as copy:
                self.assertTrue(page.copy_all())
                self.assertTrue(wait_for(lambda: not page.acting))
                copy.assert_not_called()
            self.assertIn("current wallpapers", row.note)
            self.assertEqual(svc.jobs.last_finished(page.key).result, "failed")
            self.assertEqual(list(self.reserve.iterdir()), [])
        finally:
            page.deleteLater()
            services.install(None)

    def test_reserve_copies_exclude_other_reserve_mutations_and_lock_settings(self):
        svc = services.Services(data_dir=self.root / "data")
        page = ReservePage(Settings({}), svc, Config(source=str(self.reserve), destination=""))
        row = engine.Wallpaper(str(self.source), "Garden", size=300)
        page._scanned(engine.Scan([row], 1))
        for tool in ("rotator", "cleaner"):
            job = svc.jobs.start(tool, "Working")
            with patch.object(engine, "copy_to_reserve") as copy:
                self.assertFalse(page.copy_all())
                copy.assert_not_called()
            job.finish("clean", "Done")
        job = svc.jobs.start("reserve", "Copying")
        rotator = SimpleNamespace(state="idle", _starting=False, _services=svc,
                                  multiplier_edits=SimpleNamespace(resetting=False))
        cleaner = SimpleNamespace(services=svc, window=lambda: SimpleNamespace(pages={}))
        settings = SimpleNamespace(_services=svc)
        self.assertTrue(RotatorPage._busy(rotator))
        self.assertTrue(CleanerPage._rotating(cleaner))
        self.assertTrue(SettingsPage._rotator_busy(settings))
        job.finish("clean", "Done")
        self.assertFalse(RotatorPage._busy(rotator))
        page.deleteLater()

    def test_progress_burst_keeps_only_the_latest_update_instead_of_queuing_every_chunk(self):
        calls = []
        original = ReservePage._copying_progress
        def display(page, *values):
            calls.append(values)
            return original(page, *values)
        with patch.object(ReservePage, "_copying_progress", display):
            page = ReservePage(Settings({}), config=Config(source=str(self.reserve), destination=""))
            row = engine.Wallpaper(str(self.source), "Garden", size=2000)
            page._scanned(engine.Scan([row], 1))
            def copy(folder, reserve, **options):
                for done in range(2000):
                    options["on_progress"](done, 2000)
                return str(self.reserve / "1001")
            with patch.object(engine, "copy_to_reserve", side_effect=copy):
                self.assertTrue(page.copy_all())
                self.assertTrue(wait_for(lambda: not page.acting))
        self.assertLessEqual(len(calls), 3, "Worker progress flooded the GUI event queue")
        self.assertEqual(calls[-1][-2:], (2000, 2000))
        page.deleteLater()

    def test_repeated_identical_plan_updates_do_not_recreate_widgets(self):
        steps = [("Keep", "Originals remain", "pending"), ("Copy", "Waiting", "pending")]
        panel = StepList(steps)
        originals = [row[0] for row in panel._rows]
        for _ in range(100):
            panel.set_steps(steps)
        self.assertEqual([row[0] for row in panel._rows], originals,
                         "Progress updates rebuilt a hidden page's unchanged plan")
        panel.set_step(0, caption="Changed")
        panel.set_steps(steps)
        self.assertEqual(panel.caption(0), "Originals remain")
        panel.deleteLater()

    def test_copy_yields_cpu_and_io_priority_and_restores_it_on_errors(self):
        with patch.object(we_memory, "background_mode", return_value=True) as priority, \
             patch.object(file_copy, "manifest", side_effect=OSError("unreadable")):
            with self.assertRaisesRegex(OSError, "unreadable"):
                file_copy.copy_to_reserve(str(self.source), str(self.reserve))
        self.assertEqual([c.args for c in priority.call_args_list], [(True,), (False,)])

    def test_copy_does_not_add_artificial_delays(self):
        (self.source / "video.mp4").write_bytes(b"x" * (2 * 1024 * 1024))
        now = [0.0]
        def sleep(seconds):
            now[0] += seconds
        with patch.object(file_copy.time, "monotonic", side_effect=lambda: now[0]), \
             patch.object(file_copy.time, "sleep", side_effect=sleep):
            target = file_copy.copy_to_reserve(str(self.source), str(self.reserve))
        self.assertEqual((Path(target) / "video.mp4").read_bytes(), b"x" * (2 * 1024 * 1024))
        self.assertEqual(now[0], 0, "Copying added a deliberate delay instead of using available throughput")

    def test_nested_background_work_does_not_restore_priority_too_early(self):
        self.assertTrue(hasattr(file_copy, "background_io"))
        background = [False]
        def mode(on):
            changed = on != background[0]
            background[0] = on
            return changed
        with patch.object(we_memory, "background_mode", side_effect=mode):
            with file_copy.background_io():
                self.assertTrue(background[0])
                with file_copy.background_io():
                    self.assertTrue(background[0])
                self.assertTrue(background[0], "An inner operation restored priority while copying continues")
            self.assertFalse(background[0])

    def test_plan_validation_is_not_skipped_after_invalid_input(self):
        panel = StepList()
        for _ in range(2):
            with self.assertRaises(ValueError):
                panel.set_steps([("Copy", "", "invalid")])
        panel.deleteLater()


if __name__ == "__main__":
    unittest.main()
