"""steam_ugc.py — subscribing to a wallpaper without leaving the window.

Wallpaper Engine's own Subscribe button is not a web request. Taking its
install apart: `bin/steam_api64.dll` is Valve's Steamworks redistributable and
exports `SteamAPI_ISteamUGC_SubscribeItem`; `wallpaperui.exe` — the wallpaper
browser, not the renderer — loads it and asks for
`STEAMUGC_INTERFACE_VERSION020`. So a subscription is a local call into the
running Steam client, which performs it for whoever is logged in. Nothing
identifies *Wallpaper Engine* to Steam except the app id its process declares.

That is the whole trick, and it is reproducible here — verified before this
module was written, with a read-only call:

    SteamAPI_InitFlat -> 0
    ISteamUGC pointer -> 0x15a81c20000
    GetNumSubscribedItems -> 1283          (1 288 folders on disk)

**What this costs.** The process has to declare app id 431960, and Steam counts
it as the running game from its first ``SteamAPI_Init`` until the *process* ends:
Steam's own gameprocess_log shows twelve shutdowns within one read that did not end
it. The library stays loaded as well, so an update of Wallpaper Engine cannot
replace it. So whatever lives long must not come here: favorites, which the
tray asks for too, go through a process that lives for seconds (`steam_child`).
The window's own calls (subscribing, To reserve's check, unsubscribing) are made
in the window, and the connection is opened for the length of one action, because
there can be one at a time in a process. Valve does not sanction using an app id you do not own:
this is not a safety or licensing problem — the account, the machine and the
copy of Wallpaper Engine are all the user's, and workshop items are free — but
it is unsupported, and a Steam update could stop it working without warning.
Everything here is therefore optional: :meth:`SteamUgc.available` says whether
it can work at all, and the review falls back to opening Steam's own page.

The DLL is never shipped. It is loaded from the Wallpaper Engine install that
is already on the machine.
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

APP_ID = 431960
UGC_ACCESSOR = "SteamAPI_SteamUGC_v020"
# Initialization and shutdown affect every caller in this process, across tools.
_CONNECTION = threading.Lock()
# Well under the ~100 pending unsubscriptions Steam keeps; the rest it forgets.
UNSUBSCRIBE_BATCH = 50

# ISteamUGC::GetItemState, as a bitmask.
STATE_NONE = 0
STATE_SUBSCRIBED = 1
STATE_LEGACY = 2
STATE_INSTALLED = 4
STATE_NEEDS_UPDATE = 8
STATE_DOWNLOADING = 16
STATE_DOWNLOAD_PENDING = 32

# Steam EResult: FileNotFound, AccessDenied, ItemDeleted. Other failures are inconclusive.
UNAVAILABLE = (9, 15, 86)

# Favorites. Neighbouring versions are tried: the newer the SDK, the higher the number.
UTILS_ACCESSORS = tuple(f"SteamAPI_SteamUtils_v{n:03d}" for n in (10, 9, 11))
USER_ACCESSORS = tuple(f"SteamAPI_SteamUser_v{n:03d}" for n in (23, 22, 24))
FAVORITED_LIST = 5              # EUserUGCList
PAGE_SIZE = 50
QUERY_COMPLETED = 3401          # SteamUGCQueryCompleted_t
FAVORITES_CHANGED = 3407        # UserFavoriteItemsListChanged_t
_INVALID_QUERY = 2 ** 64 - 1


class UgcError(RuntimeError):
    """Steam is not there, or would not do what was asked."""


class FavoriteRefused(UgcError):
    """Steam answered, and would not change the favorite."""

    def __init__(self, item_id: str | int, result: int):
        self.result = result
        self.gone = result in UNAVAILABLE
        super().__init__(f"Steam would not change the favorite of {item_id} (result {result})")


class _QueryCompleted(ctypes.Structure):
    _pack_ = 8
    _fields_ = [("handle", ctypes.c_uint64), ("result", ctypes.c_int32),
                ("returned", ctypes.c_uint32), ("total", ctypes.c_uint32),
                ("cached", ctypes.c_bool), ("cursor", ctypes.c_char * 256)]


class _FavoriteChanged(ctypes.Structure):
    _pack_ = 8
    _fields_ = [("id", ctypes.c_uint64), ("result", ctypes.c_int32),
                ("was_add", ctypes.c_bool)]


@dataclass
class ItemState:
    """What Steam currently thinks about one workshop item."""

    id: str
    flags: int = 0

    @property
    def subscribed(self) -> bool:
        return bool(self.flags & STATE_SUBSCRIBED)

    @property
    def installed(self) -> bool:
        return bool(self.flags & STATE_INSTALLED)

    @property
    def downloading(self) -> bool:
        return bool(self.flags & (STATE_DOWNLOADING | STATE_DOWNLOAD_PENDING))

    @property
    def ready(self) -> bool:
        """Subscribed *and* on disk — the point at which a card can go green."""
        return self.subscribed and self.installed and not self.downloading

    def describe(self) -> str:
        if not self.flags:
            return "not subscribed"
        parts = []
        if self.subscribed:
            parts.append("subscribed")
        if self.downloading:
            parts.append("downloading")
        elif self.installed:
            parts.append("installed")
        if self.flags & STATE_NEEDS_UPDATE:
            parts.append("needs update")
        return ", ".join(parts) or f"state {self.flags}"


def find_steam_api(hint: str | Path | None = None) -> Path | None:
    """Wallpaper Engine's copy of the Steamworks DLL, if it is installed."""
    if hint and Path(hint).is_file():
        return Path(hint)
    # Not at the top: it brings the data folder, which the favorites' own process,
    # always told the path, has no business with (see steam_child).
    from .tracker import find_we_config
    config = find_we_config()
    path = Path(config).parent / "bin" / "steam_api64.dll" if config else None
    return path if path is not None and path.is_file() else None


class SteamUgc:
    """The Steamworks user-content interface, opened only while it is needed.

    Used as a context manager, so that the next caller in this process gets its turn::

        with SteamUgc() as ugc:
            ugc.subscribe("3796616409")
    """

    def __init__(self, dll: str | Path | None = None,
                 on_log: Callable[[str], None] | None = None, *,
                 cancelled: Callable[[], bool] = lambda: False):
        self.path = find_steam_api(dll)
        self._lib = None
        self._ugc = None
        self._owns_connection = False
        self._cancelled = cancelled
        self._log = on_log or (lambda _message: None)

    # -- availability ------------------------------------------------------

    @property
    def available(self) -> bool:
        """Whether the DLL is even there. Says nothing about Steam running."""
        return self.path is not None

    @property
    def open(self) -> bool:
        return self._ugc is not None

    def check(self) -> str:
        """A sentence for the settings panel: can this work, and if not why."""
        if not self.available:
            return "Wallpaper Engine's Steamworks library was not found"
        try:
            with self:
                return f"ready — Steam reports {self.subscribed_count()} subscriptions"
        except UgcError as err:
            return str(err)

    # -- opening and closing ----------------------------------------------

    def connect(self) -> "SteamUgc":
        if self._ugc is not None:
            return self
        while True:
            if self._cancelled():
                raise InterruptedError("Steam operation stopped.")
            if _CONNECTION.acquire(timeout=.1):
                break
        self._owns_connection = True
        try:
            if self._cancelled():
                raise InterruptedError("Steam operation stopped.")
            return self._connect()
        except BaseException:
            self.close()
            raise

    def _connect(self) -> "SteamUgc":
        if not self.available:
            raise UgcError("Wallpaper Engine's steam_api64.dll was not found")
        # Steam reads the app id from the environment when the process was not
        # launched by Steam itself.
        os.environ["SteamAppId"] = str(APP_ID)
        os.environ["SteamGameId"] = str(APP_ID)
        try:
            cookie = os.add_dll_directory(str(self.path.parent))
        except (AttributeError, OSError):
            cookie = None
        try:
            lib = ctypes.CDLL(str(self.path))
        except OSError as err:
            raise UgcError(f"could not load {self.path.name}: {err}") from err
        finally:
            if cookie is not None:
                cookie.close()

        message = ctypes.create_string_buffer(1024)
        lib.SteamAPI_InitFlat.restype = ctypes.c_int
        lib.SteamAPI_InitFlat.argtypes = [ctypes.c_char_p]
        if lib.SteamAPI_InitFlat(message) != 0:
            raise UgcError("Steam is not running, or is not signed in "
                           f"({message.value.decode(errors='replace') or 'no detail'})")

        accessor = getattr(lib, UGC_ACCESSOR, None)
        if accessor is None:
            lib.SteamAPI_Shutdown()
            raise UgcError(f"{self.path.name} has no {UGC_ACCESSOR}; "
                           "Wallpaper Engine's SDK version has moved on")
        accessor.restype = ctypes.c_void_p
        pointer = accessor()
        if not pointer:
            lib.SteamAPI_Shutdown()
            raise UgcError("Steam refused the user-content interface")

        self._lib, self._ugc = lib, pointer
        self._bind()
        return self

    def _bind(self) -> None:
        lib = self._lib
        lib.SteamAPI_ISteamUGC_SubscribeItem.restype = ctypes.c_uint64
        lib.SteamAPI_ISteamUGC_SubscribeItem.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        lib.SteamAPI_ISteamUGC_UnsubscribeItem.restype = ctypes.c_uint64
        lib.SteamAPI_ISteamUGC_UnsubscribeItem.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        lib.SteamAPI_ISteamUGC_GetItemState.restype = ctypes.c_uint32
        lib.SteamAPI_ISteamUGC_GetItemState.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        lib.SteamAPI_RunCallbacks.restype = None
        lib.SteamAPI_RunCallbacks.argtypes = []

    def close(self) -> None:
        if self._lib is not None:
            try:
                self._lib.SteamAPI_Shutdown()
            except Exception:  # noqa: BLE001 — closing must not raise
                pass
        self._lib = self._ugc = None
        if self._owns_connection:
            self._owns_connection = False
            _CONNECTION.release()

    def __enter__(self) -> "SteamUgc":
        return self.connect()

    def __exit__(self, *_exc) -> None:
        self.close()

    def _require(self):
        if self._ugc is None:
            raise UgcError("not connected to Steam")
        return self._ugc

    # -- reading -----------------------------------------------------------

    def subscribed_count(self) -> int:
        ugc = self._require()
        call = self._lib.SteamAPI_ISteamUGC_GetNumSubscribedItems
        call.restype = ctypes.c_uint32
        # The flag arrived in a later SDK; the older signature takes none.
        for argtypes, args in (([ctypes.c_void_p, ctypes.c_bool], (ugc, True)),
                               ([ctypes.c_void_p], (ugc,))):
            try:
                call.argtypes = argtypes
                return int(call(*args))
            except (ctypes.ArgumentError, TypeError):
                continue
        raise UgcError("GetNumSubscribedItems would not accept either signature")

    def state(self, item_id: str | int) -> ItemState:
        """What Steam thinks of one item — the truth behind a card's colour."""
        ugc = self._require()
        flags = self._lib.SteamAPI_ISteamUGC_GetItemState(ugc, int(item_id))
        return ItemState(id=str(item_id), flags=int(flags))

    def states(self, item_ids: Iterable[str | int]) -> dict[str, ItemState]:
        return {str(i): self.state(i) for i in item_ids}

    # -- writing -----------------------------------------------------------

    def subscribe(self, item_id: str | int, wait: float = 0.0) -> ItemState:
        """Subscribe, the way the Subscribe button does.

        The call is asynchronous and its result arrives on a callback nobody
        here is listening for, so success is read back from the item's own
        state instead — which is what the gallery needs anyway. ``wait``
        seconds of polling turns "asked for" into "Steam agrees it is
        subscribed"; the download itself takes longer and is watched by the
        library scan.
        """
        ugc = self._require()
        self._lib.SteamAPI_ISteamUGC_SubscribeItem(ugc, int(item_id))
        self._log(f"asked Steam to subscribe to {item_id}")
        return self._settle(item_id, wait, want=True)

    def unsubscribe(self, item_id: str | int, wait: float = 0.0) -> ItemState:
        ugc = self._require()
        self._lib.SteamAPI_ISteamUGC_UnsubscribeItem(ugc, int(item_id))
        self._log(f"asked Steam to unsubscribe from {item_id}")
        return self._settle(item_id, wait, want=False)

    def unsubscribe_many(self, item_ids: Sequence[str | int], wait: float = 0.0,
                         ) -> dict[str, ItemState]:
        """Drop many subscriptions, UNSUBSCRIBE_BATCH at a time: Steam silently
        forgets requests past ~100 pending (156 asked → exactly 100 dropped).
        Whatever a batch leaves subscribed is asked for once more."""
        item_ids = [str(i) for i in item_ids]
        states: dict[str, ItemState] = {}
        for start in range(0, len(item_ids), UNSUBSCRIBE_BATCH):
            batch = self._unsubscribe_batch(item_ids[start:start + UNSUBSCRIBE_BATCH], wait)
            left = [i for i, s in batch.items() if s.subscribed]
            if left:
                self._log(f"Steam kept {len(left)} item(s); asking again")
                batch.update(self._unsubscribe_batch(left, wait))
            states.update(batch)
        return states

    def _unsubscribe_batch(self, item_ids: list[str], wait: float) -> dict[str, ItemState]:
        """Ask for every item first, then wait for them together. Steam drops
        them one after another (~0.1-0.7 s each), so `wait` is how long it may
        go without dropping any, not a cap on the whole batch."""
        ugc = self._require()
        for item_id in item_ids:
            self._lib.SteamAPI_ISteamUGC_UnsubscribeItem(ugc, int(item_id))
        self._log(f"asked Steam to unsubscribe from {len(item_ids)} item(s)")
        states = self.states(item_ids)
        pending = sum(s.subscribed for s in states.values())
        deadline = time.monotonic() + max(0.0, wait)
        while pending and time.monotonic() < deadline:
            self._lib.SteamAPI_RunCallbacks()
            time.sleep(0.1)
            states.update(self.states(i for i, s in states.items() if s.subscribed))
            still = sum(s.subscribed for s in states.values())
            if still < pending:
                pending, deadline = still, time.monotonic() + max(0.0, wait)
        return states

    def subscribe_many(self, item_ids: Sequence[str | int], wait: float = 0.0,
                       on_progress: Callable[[int, int], None] | None = None,
                       ) -> dict[str, ItemState]:
        out: dict[str, ItemState] = {}
        for done, item_id in enumerate(item_ids, 1):
            out[str(item_id)] = self.subscribe(item_id, wait=wait)
            if on_progress:
                on_progress(done, len(item_ids))
        return out

    # -- favorites ---------------------------------------------------------
    # Bound on use, not in _bind: an SDK without these must still subscribe.

    def _export(self, name: str, restype, *argtypes):
        function = getattr(self._lib, name, None)
        if function is None:
            raise UgcError(f"{self.path.name} has no {name}; "
                           "Wallpaper Engine's SDK version has moved on")
        function.restype, function.argtypes = restype, list(argtypes)
        return function

    def _interface(self, names: Sequence[str]) -> int:
        name = next((n for n in names if hasattr(self._lib, n)), names[0])
        pointer = self._export(name, ctypes.c_void_p)()
        if not pointer:
            raise UgcError(f"Steam refused {name}")
        return pointer

    def _call_result(self, call: int, struct: type, callback: int, wait: float):
        """The answer to an asynchronous call, or UgcError after ``wait`` seconds."""
        if not call:
            raise UgcError("Steam would not take the request")
        utils = self._interface(UTILS_ACCESSORS)
        failed = ctypes.c_bool()
        flag = ctypes.POINTER(ctypes.c_bool)
        completed = self._export("SteamAPI_ISteamUtils_IsAPICallCompleted", ctypes.c_bool,
                                 ctypes.c_void_p, ctypes.c_uint64, flag)
        fetch = self._export("SteamAPI_ISteamUtils_GetAPICallResult", ctypes.c_bool,
                             ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                             ctypes.c_int, ctypes.c_int, flag)
        deadline = time.monotonic() + wait
        while not completed(utils, call, ctypes.byref(failed)):
            if self._cancelled():
                raise InterruptedError("Steam operation stopped.")
            if time.monotonic() >= deadline:
                raise UgcError("Steam did not answer in time")
            self._lib.SteamAPI_RunCallbacks()
            time.sleep(0.05)
        answer = struct()
        if not fetch(utils, call, ctypes.byref(answer), ctypes.sizeof(answer), callback,
                     ctypes.byref(failed)) or failed.value:
            raise UgcError("Steam could not complete the request")
        return answer

    def set_favorite(self, item_id: str | int, on: bool, wait: float = 10.0) -> None:
        ugc = self._require()
        verb = "AddItemToFavorites" if on else "RemoveItemFromFavorites"
        write = self._export(f"SteamAPI_ISteamUGC_{verb}", ctypes.c_uint64,
                             ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint64)
        answer = self._call_result(write(ugc, APP_ID, int(item_id)),
                                   _FavoriteChanged, FAVORITES_CHANGED, wait)
        if answer.result != 1:
            raise FavoriteRefused(item_id, answer.result)

    def favorites_page(self, page: int) -> tuple[list[str], int]:
        """The ids on one page (from 1) of the account's favorites, and how many there are."""
        ugc = self._require()
        void, u32, u64 = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint64
        user = self._interface(USER_ACCESSORS)
        steam_id = self._export("SteamAPI_ISteamUser_GetSteamID", u64, void)(user)
        create = self._export("SteamAPI_ISteamUGC_CreateQueryUserUGCRequest", u64,
                              void, u32, ctypes.c_int, ctypes.c_int, ctypes.c_int, u32, u32, u32)
        handle = create(ugc, steam_id & 0xFFFFFFFF, FAVORITED_LIST, 0, 0, APP_ID, APP_ID, page)
        if handle == _INVALID_QUERY:
            raise UgcError("Steam would not list the favorites")
        release = self._export("SteamAPI_ISteamUGC_ReleaseQueryUGCRequest", ctypes.c_bool, void, u64)
        try:
            self._export("SteamAPI_ISteamUGC_SetReturnOnlyIDs", ctypes.c_bool,
                         void, u64, ctypes.c_bool)(ugc, handle, True)
            send = self._export("SteamAPI_ISteamUGC_SendQueryUGCRequest", u64, void, u64)
            answer = self._call_result(send(ugc, handle), _QueryCompleted, QUERY_COMPLETED, 30.0)
            if answer.result != 1:
                raise UgcError(f"Steam would not list the favorites (result {answer.result})")
            read = self._export("SteamAPI_ISteamUGC_GetQueryUGCResult", ctypes.c_bool,
                                void, u64, u32, void)
            details = ctypes.create_string_buffer(16 * 1024)
            ids = [str(int.from_bytes(details.raw[:8], "little"))
                   for index in range(answer.returned) if read(ugc, handle, index, details)]
            return ids, answer.total
        finally:
            release(ugc, handle)

    def _settle(self, item_id: str | int, wait: float, want: bool) -> ItemState:
        deadline = time.monotonic() + max(0.0, wait)
        state = self.state(item_id)
        while state.subscribed != want and time.monotonic() < deadline:
            self._lib.SteamAPI_RunCallbacks()
            time.sleep(0.1)
            state = self.state(item_id)
        return state


def read_favorites(*, connect: Callable[[], SteamUgc] = lambda: SteamUgc(), group: int = 10,
                   between: Callable[[], int | None] = lambda: 0,
                   cancelled: Callable[[], bool] = lambda: False) -> set[str]:
    """Every favorite's id, or UgcError: a partial list is never returned.

    ``connect`` is used anew for each ``group`` pages, and ``between`` runs after
    it, so a click does not wait for the whole read. ``between`` returns how many
    favorites it changed: those do not make the read start over, and may be missing
    from the result or still in it.
    """
    for _attempt in range(2):   # the list may change under a read; once more
        found: set[str] = set()
        total, start, changes, done = 0, 1, 0, False
        while not done:
            if cancelled():
                raise InterruptedError("Steam operation stopped.")
            with connect() as ugc:
                # One page back: a removal in between moved an item onto a page already read.
                for page in range(max(1, start - 1), start + group):
                    if cancelled():
                        raise InterruptedError("Steam operation stopped.")
                    ids, count = ugc.favorites_page(page)
                    found.update(ids)
                    # The largest total seen: a removal mid-read shifts an item past us.
                    total = max(total, count)
                    done = not ids or page * PAGE_SIZE >= count
                    if done:
                        break
            if not done:
                start += group
                changes += between() or 0
        # More than Steam has now: something was removed outside after it was read.
        if total - changes <= len(found) <= count + changes:
            return found
    raise UgcError(f"Steam's favorites changed while they were read ({len(found)} of {total})")
