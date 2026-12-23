"""steam_child.py — favorites through Steam, asked by a process that ends in seconds.

Steam counts a process as the running game from its first ``SteamAPI_Init`` until
that process ends; ``SteamAPI_Shutdown`` does not change that (see `steam_ugc`). The
tray lives all day, so it must never load the library itself. Wallpaper Engine does
the same: its ``wallpaperui.exe -op getsteamlanguage`` lives for seconds.

`SteamChild` is the asking side, in the window and the tray; `serve` is the child,
``run_app.py --steam-favorites <handle>``. Between them goes one JSON message for each
request and one for each answer, over a pipe whose handle the child inherits. It is
not the child's stdin and stdout: a windowed program is not sure to have any, and
Steam's library writes to them.
"""
from __future__ import annotations

import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from multiprocessing.connection import Pipe
from pathlib import Path
from typing import Callable

from .steam_ugc import FavoriteRefused, SteamUgc, UgcError, find_steam_api

FLAG = "--steam-favorites"
IDLE = 3.0              # seconds without a request after which the child ends by itself
CLOSE_GRACE = 0.3       # seconds it gets to end when it is let go
# Seconds for an answer. Those of Steam end first, in the child; a start may wait for a disk.
WAITS = {"hello": 30.0, "connect": 30.0, "set": 15.0, "page": 35.0}


def command() -> list[str]:
    """This program again, as the child: the built exe, or the source."""
    if getattr(sys, "frozen", False):
        return [sys.executable, FLAG]
    return [sys.executable, str(Path(__file__).resolve().parents[2] / "run_app.py"), FLAG]


class SteamChild:
    """The part of `SteamUgc` that favorites need, done by a child process."""

    def __init__(self, *, cancelled: Callable[[], bool] = lambda: False):
        self._cancelled = cancelled
        self._process: subprocess.Popen | None = None
        self._pipe = None
        self.pid = 0            # the child's own: a venv's python.exe starts another one

    def start(self) -> None:
        """Start the child and hear from it. This loads nothing of Steam."""
        self._pipe, theirs = Pipe()
        try:
            handle = theirs.fileno()
            os.set_handle_inheritable(handle, True)
            self._process = subprocess.Popen(
                [*command(), str(handle)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                startupinfo=subprocess.STARTUPINFO(lpAttributeList={"handle_list": [handle]}),
                creationflags=subprocess.CREATE_NO_WINDOW)
        finally:
            theirs.close()      # the child's copy is the only one left: the pipe ends with it
        self.pid = self._ask("hello")

    def connect(self) -> "SteamChild":
        dll = find_steam_api()
        if dll is None:
            raise UgcError("Wallpaper Engine's steam_api64.dll was not found")
        try:
            if self._cancelled():
                raise InterruptedError("Steam operation stopped.")
            self.start()
            self._ask("connect", dll=str(dll))
        except BaseException as err:
            self.close()
            if isinstance(err, OSError) and not isinstance(err, InterruptedError):
                raise UgcError(f"the process that asks Steam did not start: {err}") from err
            raise
        return self

    def set_favorite(self, item_id: str, on: bool) -> None:
        self._ask_steam("set", item=item_id, on=on)

    def favorites_page(self, page: int) -> tuple[list[str], int]:
        ids, total = self._ask_steam("page", page=page)
        return ids, total

    def close(self) -> None:
        pipe, process = self._pipe, self._process
        self._pipe = self._process = None
        if pipe is not None:
            try:
                pipe.send_bytes(b'{"do": "quit"}')
            except OSError:
                pass            # it has ended
            pipe.close()
        if process is not None:
            try:
                process.wait(CLOSE_GRACE)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    def __enter__(self) -> "SteamChild":
        return self.connect()

    def __exit__(self, *_exc) -> None:
        self.close()

    def _ask_steam(self, do: str, **request):
        if self._pipe is None:
            raise UgcError("not connected to Steam")
        if self._ended():       # nothing was asked of it for a while
            self.close()
            self.connect()
        return self._ask(do, **request)

    def _ended(self) -> bool:
        try:
            return self._pipe.poll()        # nothing is due, so this is the end of the pipe
        except OSError:
            return True

    def _ask(self, do: str, **request):
        """The answer to one request. After an error of the pipe or of time, `close`."""
        deadline = time.monotonic() + WAITS[do]
        answer = None
        try:
            self._pipe.send_bytes(json.dumps({"do": do, **request}).encode())
            while answer is None:
                if self._pipe.poll(0.05):
                    answer = json.loads(self._pipe.recv_bytes())
                elif self._cancelled() or time.monotonic() >= deadline:
                    break
        except (EOFError, OSError) as err:
            raise UgcError("the process that asks Steam ended without an answer") from err
        if answer is None:
            if self._cancelled():
                raise InterruptedError("Steam operation stopped.")
            raise UgcError("Steam did not answer in time")
        if "refused" in answer:
            raise FavoriteRefused(request["item"], answer["refused"])
        if "error" in answer:
            raise UgcError(answer["error"])
        return answer["value"]


# ---- the child --------------------------------------------------------------------

def serve(handle: int) -> None:
    """Answer until the pipe ends, on "quit", or when nothing is asked for a while."""
    from multiprocessing.connection import PipeConnection

    pipe = PipeConnection(handle)
    requests: queue.SimpleQueue = queue.SimpleQueue()
    threading.Thread(target=_listen, args=(pipe, requests), daemon=True).start()
    steam = None
    try:
        while (request := requests.get(timeout=IDLE))["do"] != "quit":
            try:
                value = None
                if request["do"] == "hello":
                    value = os.getpid()
                elif request["do"] == "connect":
                    steam = SteamUgc(request["dll"]).connect()
                elif request["do"] == "set":
                    steam.set_favorite(request["item"], request["on"])
                elif request["do"] == "page":
                    value = steam.favorites_page(request["page"])
                answer = {"value": value}
            except FavoriteRefused as err:
                answer = {"refused": err.result}
            except Exception as err:  # noqa: BLE001 — said by the one who asked
                answer = {"error": str(err) or type(err).__name__}
            pipe.send_bytes(json.dumps(answer).encode())
    except (queue.Empty, OSError):
        pass
    finally:
        if steam is not None:
            steam.close()


def _listen(pipe, requests: queue.SimpleQueue) -> None:
    try:
        while True:
            requests.put(json.loads(pipe.recv_bytes()))
    except (EOFError, OSError):
        requests.put({"do": "quit"})
    # Whoever asked is gone. A call that hangs in Steam's library must not keep the
    # process, and an ordinary exit could wait for that library too.
    time.sleep(1)
    os.kill(os.getpid(), signal.SIGTERM)
