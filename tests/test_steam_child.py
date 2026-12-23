"""The process that asks Steam about favorites: the real one up to Steam, then one with a made-up Steam."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
TMP = Path(tempfile.mkdtemp(prefix="steam_child_test_"))
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import fake_steam_child as fake                                          # noqa: E402
from PySide6.QtCore import QCoreApplication                              # noqa: E402

from app import selfcheck                                                # noqa: E402
from app.engines import engine_control, steam_child, steam_ugc           # noqa: E402
from app.engines.favorites import FavoritesStore                         # noqa: E402
from app.engines.steam_child import SteamChild                           # noqa: E402
from app.engines.steam_ugc import FavoriteRefused, UgcError              # noqa: E402
from app.favorites_service import FavoritesService                       # noqa: E402

qt = QCoreApplication([])
WORKSHOP = "X:/steam/steamapps/workshop/content/431960/"
DLL = TMP / "steam_api64.dll"
DLL.write_bytes(b"not a library")
# Whatever a test gets wrong, no code in this process finds the real library.
steam_ugc.find_steam_api = steam_child.find_steam_api = lambda _hint=None: DLL
PYTHONS = [Path(sys.executable).with_name(name) for name in ("python.exe", "pythonw.exe")]


def wait_for(condition, seconds=60.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        qt.processEvents()
        time.sleep(0.01)


def alive(pid):
    return pid in {p for p, _name in engine_control.processes()}


def raises(kind, call, *words):
    try:
        call()
    except kind as err:
        assert all(word in str(err) for word in words), str(err)
        return err
    raise AssertionError(f"no {kind.__name__}")


class Steam:
    """A made-up account for the stand-in, and what was asked of it."""

    def __init__(self, tag, favorites=(), **state):
        self.path = TMP / f"{tag}.json"
        self.write(favorites, **state)
        self.command = [sys.executable, str(ROOT / "tests" / "fake_steam_child.py"), str(self.path)]

    def write(self, favorites, **state):
        self.path.write_text(json.dumps({"favorites": list(favorites), **state}), encoding="utf-8")

    def __enter__(self):
        self.patch = patch.object(steam_child, "command", lambda: self.command)
        self.patch.start()
        return self

    def __exit__(self, *_exc):
        self.patch.stop()

    def log(self):
        log = self.path.with_suffix(".log")
        lines = log.read_text(encoding="utf-8").splitlines(keepends=True) if log.exists() else []
        return [json.loads(line) for line in lines if line.endswith("\n")]

    def asked(self):
        return [entry[2:] for entry in self.log()]

    def pids(self):
        return {entry[0] for entry in self.log()}


# ---- the real program, up to Steam

def test_the_real_child_says_hello_and_ends_with_its_input():
    for python in PYTHONS:
        with patch.object(sys, "executable", str(python)):
            child = SteamChild()
            child.start()
        assert child.pid != os.getpid()
        child._pipe.close()
        wait_for(lambda: not alive(child.pid))
        assert child._process.wait() == 0, python.name
        child._pipe = None
        child.close()


def test_the_real_child_starts_from_a_windowed_program():
    script = ("import sys; sys.path.insert(0, sys.argv[1])\n"
              "from app.engines.steam_child import SteamChild\n"
              "child = SteamChild(); child.start(); child.close()\n"
              "open(sys.argv[2], 'w').write(str(child.pid))\n")
    said = TMP / "windowed.txt"
    done = subprocess.run([str(PYTHONS[1]), "-c", script, str(ROOT), str(said)])
    assert done.returncode == 0 and not alive(int(said.read_text()))


def test_the_real_child_does_not_linger():
    child = SteamChild()
    child.start()
    wait_for(lambda: not alive(child.pid))              # nothing was asked, nothing was closed
    child.close()


def test_the_child_brings_nothing_of_the_app():
    nowhere = TMP / "no-data"
    env = {**os.environ, "WALLPAPER_TOOLKIT_DATA": str(nowhere)}
    done = subprocess.run([sys.executable, "-X", "importtime", str(ROOT / "run_app.py"), steam_child.FLAG, "0"],
                          env=env, capture_output=True, text=True)
    loaded = {line.rsplit("|", 1)[-1].strip() for line in done.stderr.splitlines()}
    assert "app.engines.steam_ugc" in loaded and done.returncode == 0
    assert not [m for m in loaded if m.startswith(("PySide6", "app.settings", "app.data_location"))]
    assert not nowhere.exists()
    done = subprocess.run([sys.executable, str(ROOT / "run_app.py"), steam_child.FLAG], env=env)
    assert done.returncode == 0 and not nowhere.exists(), "without a handle it ends, and opens no window"


def test_selfcheck_asks_the_child():
    ok, line = selfcheck.steam_process()
    assert ok and line.startswith("ok "), line
    with patch.object(steam_child, "command", lambda: [sys.executable, "-c", "pass"]):
        ok, line = selfcheck.steam_process()
    assert not ok and line.startswith("BROKEN"), line


# ---- what is asked and answered

def test_answers_and_refusals_come_across():
    for python in PYTHONS:
        with Steam(f"answers-{python.stem}", ["1"]) as steam:
            steam.command[0] = str(python)
            with SteamChild() as child:
                assert child.favorites_page(1) == (["1"], 1)
                child.set_favorite("2", True)
                child.set_favorite("1", False)
                assert child.favorites_page(1) == (["2"], 1)
                refused = raises(FavoriteRefused, lambda: child.set_favorite(fake.NOT_NOW, True))
                assert refused.result == 10 and not refused.gone
                assert str(refused) == str(FavoriteRefused(fake.NOT_NOW, 10))
                assert raises(FavoriteRefused, lambda: child.set_favorite(fake.GONE, True)).gone
                pid = child.pid
            assert steam.pids() == {pid} and steam.asked()[-1] == ["close"] and not alive(pid)
            assert not any(window for _pid, window, *_ in steam.log()), "a console window"


def test_no_connection():
    with Steam("down", down="Steam is not running") as steam:
        raises(UgcError, SteamChild().connect, "Steam is not running")
        assert not any(map(alive, steam.pids()))
    with patch.object(steam_child, "find_steam_api", lambda: None):
        raises(UgcError, SteamChild().connect, "was not found")
    raises(UgcError, lambda: SteamChild().favorites_page(1), "not connected")
    with patch.object(steam_child, "command", lambda: [str(TMP / "missing.exe")]):
        raises(UgcError, SteamChild().connect, "did not start")


def test_a_child_that_dies_or_hangs():
    with Steam("dies") as steam:
        with SteamChild() as child:
            raises(UgcError, lambda: child.set_favorite(fake.DIES, True), "ended without an answer")
        with SteamChild() as child, patch.dict(steam_child.WAITS, {"set": 0.2}):
            raises(UgcError, lambda: child.set_favorite(fake.NO_ANSWER, True), "did not answer in time")
        assert not any(map(alive, steam.pids())), "one that hangs is ended"


def test_one_that_ended_by_itself_is_started_again():
    with Steam("again", ["1"], idle=0.2) as steam:
        with SteamChild() as child:
            first = child.pid
            wait_for(lambda: not alive(first))
            steam.write(["1"])
            assert child.favorites_page(1) == (["1"], 1) and child.pid != first
        assert steam.asked() == [["connect"], ["close"], ["connect"], ["page", 1], ["close"]]


def test_stopping_ends_it_at_once():
    stopped = []
    with Steam("stopped") as steam:
        child = SteamChild(cancelled=lambda: bool(stopped)).connect()
        with patch.object(child, "_cancelled", lambda: ["set", fake.NO_ANSWER, True] in steam.asked()):
            raises(InterruptedError, lambda: child.set_favorite(fake.NO_ANSWER, True))
        child.close()
        stopped.append(True)
        raises(InterruptedError, SteamChild(cancelled=lambda: bool(stopped)).connect)
        assert len(steam.pids()) == 1 and not any(map(alive, steam.pids()))


def test_it_does_not_outlive_the_one_who_asked():
    """Not even in the middle of a call that hangs in Steam's library."""
    script = ("import sys, os; sys.path.insert(0, sys.argv[1])\n"
              "from app.engines import steam_child\n"
              "steam_child.command = lambda: sys.argv[2:5]\n"
              "steam_child.find_steam_api = lambda: sys.argv[3]\n"
              "steam_child.SteamChild().connect().set_favorite(sys.argv[5], True)\n")
    with Steam("orphan") as steam:
        parent = subprocess.Popen([sys.executable, "-c", script, str(ROOT), *steam.command, fake.NO_ANSWER])
        wait_for(lambda: ["set", fake.NO_ANSWER, True] in steam.asked())
        parent.kill()
        parent.wait()
        wait_for(lambda: not any(map(alive, steam.pids())))


# ---- the service

def test_the_service_never_loads_steam_itself():
    many = [str(n) for n in range(100, 1300)]           # 24 pages: three groups
    with Steam("service", many) as steam, \
            patch.object(steam_ugc.ctypes, "CDLL", side_effect=AssertionError("loaded here")):
        store = FavoritesStore(TMP / "service" / "favorites.sqlite")
        service, said = FavoritesService(store=store), []
        service.read_done.connect(lambda: said.append("read"))
        service.read_failed.connect(said.append)
        service.refused.connect(lambda folder, why: said.append(why))
        service.refresh(force=True)
        wait_for(lambda: said)
        assert said == ["read"] and store.snapshot().steam == set(many)
        assert len(steam.pids()) == 1, "one process for a whole read"
        wait_for(lambda: not any(map(alive, steam.pids())))

        service.toggle(WORKSHOP + "1")
        service.toggle(WORKSHOP + fake.GONE)
        wait_for(lambda: service.state(WORKSHOP + fake.GONE) == "on" and service.state(WORKSHOP + "1") == "on")
        assert not service.in_steam(WORKSHOP + fake.GONE) and store.snapshot().value(WORKSHOP + "1") is True
        service.toggle(WORKSHOP + fake.NOT_NOW)
        wait_for(lambda: len(said) == 2)
        assert said[1] == str(FavoriteRefused(fake.NOT_NOW, 10))
        service.toggle(WORKSHOP + fake.DIES)
        wait_for(lambda: len(said) == 3)
        assert "ended without an answer" in said[2] and service.state(WORKSHOP + fake.DIES) == "refused-off"
        service.stop()
        assert not any(map(alive, steam.pids()))


def test_the_service_stops_in_the_middle_of_a_read():
    with Steam("stopread", [str(n) for n in range(100, 1300)], stuck=3) as steam:
        store = FavoritesStore(TMP / "stopread" / "favorites.sqlite")
        service = FavoritesService(store=store)
        service.refresh(force=True)
        wait_for(lambda: ["page", 3] in steam.asked())
        service.stop()
        service._thread.join(30)                # stop() itself waits two seconds
        assert not service._thread.is_alive() and not any(map(alive, steam.pids()))
        assert store.snapshot().steam is None


if __name__ == "__main__":
    try:
        for name, test in list(globals().items()):
            if name.startswith("test_"):
                began = time.monotonic()
                test()
                print(f"PASS {name} ({time.monotonic() - began:.1f} s)", flush=True)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
