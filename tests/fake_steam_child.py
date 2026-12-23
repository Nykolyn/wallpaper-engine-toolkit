"""The process that asks Steam, with a made-up Steam: what `steam_child.command` starts in the tests.

    python tests/fake_steam_child.py <state.json> <handle>

The state file gives the account's favorites, why there is no connection (`down`), a page
that never comes (`stuck`) and when to end by itself (`idle`: not soon, so that a slow
machine changes nothing). Each request adds a line to <state>.log. Some ids are answered
in their own way, below.
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.engines import steam_child                                 # noqa: E402
from app.engines.steam_ugc import PAGE_SIZE, FavoriteRefused, UgcError   # noqa: E402

NO_ANSWER, DIES, NOT_NOW, GONE = "9000", "9001", "10", "9"        # the last two: EResult
STATE = Path(sys.argv[1]) if len(sys.argv) > 1 else None      # None: imported by the tests


def note(*words) -> None:
    console = ctypes.windll.kernel32.GetConsoleWindow()
    window = bool(console and ctypes.windll.user32.IsWindowVisible(console))
    with STATE.with_suffix(".log").open("a", encoding="utf-8") as log:
        log.write(json.dumps([os.getpid(), window, *words]) + "\n")


class Steam:
    def __init__(self, dll):
        self.state = json.loads(STATE.read_text(encoding="utf-8"))

    def connect(self):
        print("Setting breakpad minidump AppID = 431960", flush=True)       # as Steam's library does
        ctypes.cdll.msvcrt.puts(b"Setting breakpad minidump AppID = 431960")
        note("connect")
        if self.state.get("down"):
            raise UgcError(self.state["down"])
        return self

    def set_favorite(self, item, on):
        note("set", item, on)
        if item == NO_ANSWER:
            time.sleep(3600)
        if item == DIES:
            os._exit(3)
        if item in (NOT_NOW, GONE):
            raise FavoriteRefused(item, int(item))
        ids = set(self.state["favorites"])
        (ids.add if on else ids.discard)(item)
        self.state["favorites"] = sorted(ids, key=int)
        STATE.write_text(json.dumps(self.state), encoding="utf-8")

    def favorites_page(self, page):
        note("page", page)
        if page == self.state.get("stuck"):
            time.sleep(3600)
        ids = self.state["favorites"]
        return ids[(page - 1) * PAGE_SIZE:page * PAGE_SIZE], len(ids)

    def close(self):
        note("close")


if __name__ == "__main__":
    steam_child.SteamUgc = Steam
    steam_child.IDLE = json.loads(STATE.read_text(encoding="utf-8")).get("idle", 600)
    steam_child.serve(int(sys.argv[2]))
