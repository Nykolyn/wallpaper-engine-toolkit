"""Workshop favorites through Steam, against a fake steam_api64.dll. No Steam."""
from __future__ import annotations

import ctypes
import os
import sys
import tempfile
import unittest
from pathlib import Path

scratch = tempfile.TemporaryDirectory(prefix="favorites-test-")
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(Path(scratch.name) / "data")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.engines import steam_ugc, unavailable
from app.engines.steam_ugc import FavoriteRefused, SteamUgc, UgcError, read_favorites

STEAM_ID = 0x0110000100000007


class Lib:
    """The exports the favorite calls use. Plain functions, so argtypes can be set."""

    def __init__(self, ids=(), *, total=None, result=1, answers=True):
        self.ids = [str(i) for i in ids]
        self.total = len(self.ids) if total is None else total
        self.result, self.answers = result, answers
        self.pages, self.released, self.writes, self.accounts = [], [], [], []

        def query(ugc, account, kind, matching, order, creator, consumer, page):
            assert (kind, matching, order, creator, consumer) == (5, 0, 0, 431960, 431960)
            self.accounts.append(account)
            self.pages.append(page)
            return page

        def result_of(utils, call, out, size, callback, failed):
            answer = out._obj
            assert size == ctypes.sizeof(answer)
            if callback == 3401:
                answer.handle, answer.result, answer.total = call, 1, self.total
                answer.returned = len(self.ids[(call - 1) * 50:call * 50])
            else:
                assert callback == 3407
                answer.result = self.result
            return True

        def details(ugc, handle, index, out):
            item = int(self.ids[(handle - 1) * 50 + index])
            ctypes.memmove(out, item.to_bytes(8, "little"), 8)
            return True

        def write(add):
            def call(ugc, app, item):
                self.writes.append((add, app, item))
                return 900
            return call

        self.SteamAPI_Shutdown = lambda: None
        self.SteamAPI_RunCallbacks = lambda: None
        self.SteamAPI_SteamUtils_v010 = lambda: 11
        self.SteamAPI_SteamUser_v023 = lambda: 22
        self.SteamAPI_ISteamUser_GetSteamID = lambda user: STEAM_ID
        self.SteamAPI_ISteamUtils_IsAPICallCompleted = lambda utils, call, failed: self.answers
        self.SteamAPI_ISteamUtils_GetAPICallResult = result_of
        self.SteamAPI_ISteamUGC_CreateQueryUserUGCRequest = query
        self.SteamAPI_ISteamUGC_SetReturnOnlyIDs = lambda ugc, handle, only: True
        self.SteamAPI_ISteamUGC_SendQueryUGCRequest = lambda ugc, handle: handle
        self.SteamAPI_ISteamUGC_GetQueryUGCResult = details
        self.SteamAPI_ISteamUGC_ReleaseQueryUGCRequest = lambda ugc, handle: self.released.append(handle)
        self.SteamAPI_ISteamUGC_AddItemToFavorites = write(True)
        self.SteamAPI_ISteamUGC_RemoveItemFromFavorites = write(False)


class Fake(SteamUgc):
    def __init__(self, lib):
        super().__init__(dll="missing.dll")
        self.path = Path("missing.dll")     # named in refusals; found only where Wallpaper Engine is
        self.lib = lib

    def _connect(self):
        self._lib, self._ugc = self.lib, 33
        return self


IDS = [str(1000 + n) for n in range(120)]


class Reading(unittest.TestCase):
    def read(self, lib, **options):
        return read_favorites(connect=lambda: Fake(lib), **options)

    def test_pages_until_total(self):
        lib = Lib(IDS)
        self.assertEqual(self.read(lib), set(IDS))
        self.assertEqual(lib.pages, [1, 2, 3])
        self.assertEqual(lib.released, [1, 2, 3])
        self.assertEqual(set(lib.accounts), {7})

    def test_groups_let_go(self):
        held = []
        self.read(Lib(IDS), group=1,
                  between=lambda: held.append(steam_ugc._CONNECTION.locked()))
        self.assertEqual(held, [False, False])

    def change_after_page_2(self, change, ours):
        """A read one page at a time, with ``change`` made to the list once, after page 2."""
        lib, calls = Lib(IDS), []

        def between():
            calls.append(1)
            if len(calls) == 2:
                change(lib.ids)
                lib.total = len(lib.ids)
                return 1 if ours else None

        return self.read(lib, group=1, between=between), lib

    def test_our_add_does_not_start_over(self):
        found, lib = self.change_after_page_2(lambda ids: ids.insert(0, "5"), ours=True)
        self.assertEqual(lib.pages, [1, 1, 2, 2, 3])
        self.assertEqual(found, set(IDS))               # but the clicked one

    def test_our_removal_does_not_start_over(self):
        # the first item of page 3 moves to page 2, which has been read
        found, lib = self.change_after_page_2(lambda ids: ids.pop(0), ours=True)
        self.assertEqual(lib.pages, [1, 1, 2, 2, 3])
        self.assertEqual(found, set(IDS))

    def test_outside_changes_start_over(self):
        for change in (lambda ids: ids.insert(0, "5"), lambda ids: ids.pop(0)):
            found, lib = self.change_after_page_2(change, ours=False)
            self.assertEqual(lib.pages, [1, 1, 2, 2, 3] * 2)
            self.assertEqual(found, set(lib.ids))

    def test_short_read_is_an_error(self):
        lib = Lib(IDS[:119], total=120)
        with self.assertRaises(UgcError):
            self.read(lib)
        self.assertEqual(lib.pages, [1, 2, 3] * 2)

    def test_empty_page_below_total_ends(self):
        lib = Lib([], total=5)
        with self.assertRaises(UgcError):
            self.read(lib)
        self.assertEqual(lib.pages, [1, 1])

    def test_total_shrinking_mid_read_is_short(self):
        lib = Lib(IDS[:100])
        lib.ids[99] = lib.ids[0]        # a shifted page: one id twice, one missed
        query = lib.SteamAPI_ISteamUGC_CreateQueryUserUGCRequest

        def shrinking(*args):
            lib.total = 100 if args[-1] == 1 else 99
            return query(*args)

        lib.SteamAPI_ISteamUGC_CreateQueryUserUGCRequest = shrinking
        with self.assertRaises(UgcError):
            self.read(lib)

    def test_no_favorites(self):
        self.assertEqual(self.read(Lib()), set())

    def test_cancelled(self):
        lib = Lib(IDS)
        with self.assertRaises(InterruptedError):
            self.read(lib, cancelled=lambda: bool(lib.pages))
        self.assertEqual(lib.pages, [1])


class Writing(unittest.TestCase):
    def set(self, lib, on=True, **options):
        with Fake(lib) as ugc:
            ugc.set_favorite("1001", on, **options)

    def refused(self, result):
        with self.assertRaises(FavoriteRefused) as caught:
            self.set(Lib(result=result))
        self.assertEqual(caught.exception.result, result)
        return caught.exception.gone

    def test_set_favorite_ok(self):
        lib = Lib()
        self.set(lib)
        self.set(lib, False)
        self.assertEqual(lib.writes, [(True, 431960, 1001), (False, 431960, 1001)])

    def test_set_favorite_refused(self):
        self.assertFalse(self.refused(10))

    def test_set_favorite_gone(self):
        self.assertTrue(self.refused(9))
        self.assertIs(unavailable.UNAVAILABLE, steam_ugc.UNAVAILABLE)

    def test_set_favorite_no_answer(self):
        with self.assertRaises(UgcError) as caught:
            self.set(Lib(answers=False), wait=0.2)
        self.assertNotIsInstance(caught.exception, FavoriteRefused)

    def test_stopping_does_not_wait_for_an_answer(self):
        with Fake(Lib(answers=False)) as ugc:
            ugc._cancelled = lambda: True
            with self.assertRaises(InterruptedError):
                ugc.set_favorite("1001", True)
            with self.assertRaises(InterruptedError):
                ugc.favorites_page(1)

    def test_missing_accessor(self):
        lib = Lib()
        del lib.SteamAPI_SteamUtils_v010
        with self.assertRaisesRegex(UgcError, "SteamUtils"):
            self.set(lib)
        lib.SteamAPI_SteamUtils_v009 = lambda: 11
        self.set(lib)


if __name__ == "__main__":
    unittest.main()
