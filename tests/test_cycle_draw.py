"""Who a batch is drawn from, what is promised of it, and how a cycle ends."""
from __future__ import annotations

import os
import random
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
TMP = Path(tempfile.mkdtemp(prefix="cycle_draw_test_"))
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir()

from app.engines.favorites import Favorites, FavoritesStore               # noqa: E402
from app.engines.multipliers import MultiplierStore                       # noqa: E402
from app.engines.rotator import config as rc                              # noqa: E402
from app.engines.rotator import core                                      # noqa: E402
from app.engines.rotator.config import Config, History, RunRecord         # noqa: E402
from app.engines.rotator.core import Tally, split_batch, take_tally       # noqa: E402

History._snapshot = lambda self, text: None      # hundreds of runs, and none reads a copy
NEW_CYCLE = "Every wallpaper has been shown. A new cycle begins."
STUCK_CYCLE = "Every wallpaper that could be moved has been shown. A new cycle begins."


def names(prefix, n):
    return [f"{prefix}{i:02d}" for i in range(n)]


def world(tag, reserve, current=(), favorites=(), multipliers=None, drawn=(), **settings):
    """A reserve and a myprojects of their own; `drawn`: one entry for each time a
    wallpaper was drawn in this cycle."""
    root = TMP / tag
    src, dst, dup = root / "reserve", root / "myprojects", root / "duplicates"
    for folder in (src, dst, dup):
        folder.mkdir(parents=True)
    for folder, inside in ((src, reserve), (dst, current)):
        for name in inside:
            (folder / name).mkdir()
    rc.HISTORY_PATH = root / "history.json"
    history = History([RunRecord("old", "2026-10-01 10:00:00", list(drawn))] if drawn else [])
    history.save()
    store = MultiplierStore()
    for name, value in (multipliers or {}).items():
        store.set_multiplier(name, value)
    marks = FavoritesStore(root / "favorites.sqlite")
    marks.import_copies(list(favorites))
    cfg = Config(source=str(src), destination=str(dst), duplicates=str(dup),
                 refresh_playlist=False, **settings)
    return cfg, history, marks


def run(cfg, history, marks):
    events = []
    record = core.Rotator(cfg, history, marks).run(events.append)
    return record, [e.message for e in events if e.phase == "select"]


def failing(*names):
    """Every move of these folders fails."""
    real_move = shutil.move

    def move(src, dst):
        if Path(src).name in names:
            raise PermissionError("in use")
        return real_move(src, dst)

    return patch.object(core.shutil, "move", move)


def runs_from(cfg, history, marks, times):
    """`times` runs with a seed each, all from the history as it is now."""
    for seed in range(times):
        random.seed(seed)
        yield run(cfg, History(list(history.runs)), marks)[0].moved


# ---- the counts --------------------------------------------------------------

def cells(ordinary, multiplied):
    """`ordinary`: (not shown, used up), `multiplied`: (not shown, partly, used up),
    each (favorites, others)."""
    found = Counter()
    for has, states, groups in ((False, ("not", "used"), ordinary),
                                (True, ("not", "partly", "used"), multiplied)):
        for state, (marked, others) in zip(states, groups):
            found[has, state, True], found[has, state, False] = marked, others
    return found


# 34 100 ordinary, 300 with a Multiplier, 4 775 favorites, 40 of them both
MIDWAY = Tally(cells([(3149, 18491), (1586, 10874)], [(16, 104), (20, 130), (4, 26)]), 3180, 4200)
LAST = Tally(cells([(12, 28), (4723, 29337)], [(3, 19), (10, 18), (27, 223)]), 310, 4200)
COMPLETE = Tally(cells([(0, 0), (4735, 29365)], [(0, 0), (10, 28), (30, 232)]), 260, 4200)
N200 = Config(count=200)


def test_sample():
    for tally in (MIDWAY, LAST, COMPLETE):
        assert (tally.total, tally.count(multiplied=False), tally.count(multiplied=True),
                tally.count(favorite=True)) == (34400, 34100, 300, 4775)
    assert (MIDWAY.shown, MIDWAY.unseen, MIDWAY.available) == (12640, 21760, 21910)
    s = split_batch(N200, MIDWAY)
    assert (s.batch, s.batch_most, s.runs_left) == (200, 200, 109)
    assert (s.favorites, s.multiplied, s.rest) == (20, 20, 160)
    assert (s.favorites_ready, s.multiplied_ready) == (4775, 270)
    assert not (s.last or s.short or s.new_cycle or s.full)
    s = split_batch(N200, LAST)
    assert (s.batch, s.batch_most, s.runs_left) == (90, 95, 1)
    assert s.last and s.short and not s.new_cycle and not s.full
    s = split_batch(N200, COMPLETE)
    assert s.new_cycle and not s.last and not s.short
    assert (s.batch, s.batch_most, s.runs_left) == (200, 200, 172)
    assert (s.favorites, s.multiplied, s.rest) == (20, 20, 160)


def test_spec_range():
    """90 with Remaining and used-up favorites: at most 110, 90 to 95 with 15 not shown."""
    s = split_batch(N200, Tally(cells([(0, 60), (4000, 0)], [(0, 10), (0, 20), (0, 0)]), 0, 0))
    assert (s.batch, s.batch_most) == (110, 110)
    s = split_batch(N200, Tally(cells([(15, 45), (4000, 0)], [(0, 10), (0, 20), (0, 0)]), 0, 0))
    assert (s.batch, s.batch_most) == (95, 95)


def test_last_is_said_when_it_is_certain():
    def last(ordinary, multiplied, **settings):
        return split_batch(Config(count=10, favorite_unit="number", multiplier_unit="number",
                                  **settings), Tally(cells(ordinary, multiplied), 0, 0)).last

    # the shares bring those not shown first, so these need no place in the rest
    for plain, certain in ((5, True), (6, False)):
        assert last([(0, plain), (0, 50)], [(0, 5), (0, 9), (0, 0)],
                    favorite_share=0, multiplier_share=5) is certain
        assert last([(5, plain), (0, 50)], [(0, 0)] * 3,
                    favorite_share=5, multiplier_share=0) is certain
        # the favorites may take the two that are both, and leave fewer for the other share
        assert last([(2, plain - 2), (0, 50)], [(2, 1), (0, 9), (0, 0)],
                    favorite_share=2, multiplier_share=3) is certain
    # everything with Remaining comes, whichever share brings it
    assert last([(0, 5), (0, 50)], [(0, 0), (5, 0), (0, 0)],
                favorite_share=5, multiplier_share=5)


def test_draws_keep_what_was_promised():
    dice = random.Random(3)
    random.seed(3)
    said = Counter()
    for i in range(4000):
        numbers = {}
        for name in names("w", dice.randint(1, 16)):
            multiplier = dice.choice([1, 1, 2, 5])
            numbers[name] = multiplier, dice.choice([multiplier, dice.randint(0, multiplier)])
        marks = Favorites(frozenset(dice.sample(list(numbers), dice.randint(0, len(numbers)))))
        size = dice.randint(1, 16)
        cfg = Config(count=size, favorite_unit="number", multiplier_unit="number",
                     favorite_share=dice.randint(0, size), multiplier_share=dice.randint(0, size))
        failed, late = (set(dice.sample(list(numbers), dice.randint(0, len(numbers) // 2)))
                        if dice.random() < 0.5 else set() for _ in range(2))
        tally = take_tally(numbers, SimpleNamespace(at=numbers.__getitem__), marks, failed, late)
        split = split_batch(cfg, tally)
        if split.new_cycle:
            continue
        said[split.last] += 1
        for _ in range(5):
            picked, drawn = core._draw(numbers, marks, split, size, late)
            left = [n for n, (m, r) in numbers.items()
                    if m == r and n not in picked and n not in failed]
            assert drawn.favorites == split.favorites
            if set(picked) & late:      # only when no other was there to take the place
                assert all(n in picked for n, (_, r) in numbers.items() if r and n not in late), i
            assert split.batch <= len(picked) <= split.batch_most, i
            assert split.multiplied <= drawn.multiplied <= split.multiplied_most, i
            assert not (split.last and left), (i, split, left)
    assert min(said[True], said[False]) > 500, said


def test_after_a_reset():
    assert MIDWAY.resettable(ordinary=True, multiplied=True) == 12640
    assert MIDWAY.resettable(ordinary=True, multiplied=False) == 12460
    assert MIDWAY.resettable(ordinary=False, multiplied=True) == 180
    assert MIDWAY.resettable(ordinary=False, multiplied=False) == 0
    both = MIDWAY.after_reset(ordinary=True, multiplied=True)
    assert (both.total, both.unseen, both.left) == (34400, 34400, 4200)
    assert both.count(favorite=True, state="not") == 4775
    one = MIDWAY.after_reset(ordinary=True, multiplied=False)
    assert (one.left, one.count(multiplied=True, state="partly")) == (3180, 150)
    assert one.count(multiplied=False, state="not") == 34100
    other = MIDWAY.after_reset(ordinary=False, multiplied=True)
    assert (other.left, other.unseen) == (4200, 21640 + 300)
    assert MIDWAY.after_reset(ordinary=False, multiplied=False) == MIDWAY


def test_after_one():
    after = MIDWAY.after_one(20, 13, True)
    assert (after.left, after.appearances, after.unseen) == (3187, 4200, 21761)
    assert after.count(multiplied=True, state="partly", favorite=True) == 19
    after = MIDWAY.after_one(1, 0, False)
    assert (after.left, after.unseen, after.total) == (3180, 21761, 34400)
    assert MIDWAY.after_one(3, 3, False) == MIDWAY == MIDWAY.after_one(1, 1, True)


def test_take_tally():
    store = MultiplierStore(TMP / "tally" / "multipliers.json")
    for name, value in (("a", 3), ("b", 3), ("c", 2)):
        store.set_multiplier(name, value)
    quotas = store.usage([RunRecord("r", "", ["a", "c", "c", "d", "e", "e"])])
    tally = take_tally("abcdef", quotas, Favorites(frozenset("acef")))
    assert tally == Tally(Counter({
        (True, "partly", True): 1, (True, "not", False): 1, (True, "used", True): 1,
        (False, "used", False): 1, (False, "used", True): 1, (False, "not", True): 1}), 5, 8)


def test_not_counted():
    s = split_batch(Config(count=200, favorite_share=70, multiplier_share=50), None)
    assert (s.batch, s.batch_most, s.favorites, s.multiplied, s.rest) == (200, 200, 140, 60, 0)
    assert s.runs_left is None and not (s.new_cycle or s.last or s.short or s.full)


def test_empty_library():
    s = split_batch(N200, Tally(Counter(), 0, 0))
    assert s.batch == s.batch_most == s.favorites == s.rest == 0
    assert not s.new_cycle and not s.last


def test_shares_that_fill_the_batch():
    every = Config(count=200, favorite_share=100, multiplier_share=0)
    s = split_batch(every, MIDWAY)
    assert s.full and s.runs_left is None and s.batch == 200
    assert split_batch(Config(count=200, favorite_share=60, multiplier_share=40), MIDWAY).full
    # with too few to fill a share, the rest gets places whatever was asked for
    half = Config(count=200, favorite_share=50, multiplier_share=50)
    s = split_batch(half, Tally(cells([(200, 9000), (0, 0)], [(0, 30), (0, 0), (0, 0)]), 0, 0))
    assert not s.full and s.runs_left == 47 and (s.multiplied, s.rest) == (30, 70)
    # fewer favorites than their share leave the rest its places
    few = Tally(cells([(3, 500), (2, 100)], [(0, 0)] * 3), 0, 0)
    s = split_batch(every, few)
    assert not s.full and s.runs_left == 3 and (s.favorites, s.rest) == (5, 195)
    # a library that fits in one batch is not held open by any shares
    s = split_batch(every, Tally(cells([(200, 0), (0, 0)], [(0, 0)] * 3), 0, 0))
    assert not s.full and s.runs_left == 1


# ---- the draw ----------------------------------------------------------------

def test_favorites_not_shown_first():
    new, seen = names("n", 3), names("s", 5)
    for tag, share, from_seen in (("more", 5, 2), ("fewer", 2, 0)):
        cfg, history, marks = world(f"unseen-{tag}", new + seen + names("o", 60),
                                    favorites=new + seen, drawn=seen, count=10, multiplier_share=0,
                                    favorite_share=share, favorite_unit="number")
        for moved in runs_from(cfg, history, marks, 20):
            assert len(moved) == 10 and len(set(moved) & set(seen)) == from_seen
            assert len(set(moved) & set(new)) >= min(share, 3)


def even(counts, among):
    assert set(counts) == set(among), counts
    assert max(counts.values()) < 1.5 * min(counts.values()), counts


def test_shown_favorites_have_equal_chances():
    marked = names("f", 10)
    cfg, history, marks = world("equal-fav", marked + names("o", 5), favorites=marked,
                                multipliers={"f00": 1000, "f01": 3}, drawn=marked, count=3,
                                favorite_share=100, multiplier_share=0)
    even(Counter(n for moved in runs_from(cfg, history, marks, 400) for n in moved), marked)
    run(cfg, history, marks)
    usage = MultiplierStore().usage(history.runs)
    assert all(usage.remaining(name) == 0 for name in marked[2:])       # used up, and stays so


def test_multipliers_have_equal_chances():
    many = names("m", 10)
    cfg, history, marks = world(
        "equal-mult", [*many, "spent", *names("o", 5)], count=3, favorite_share=0,
        multipliers={"spent": 2, **{n: 1000 if i % 2 else 2 for i, n in enumerate(many)}},
        drawn=[*many, "spent", "spent"], multiplier_share=100)
    even(Counter(n for moved in runs_from(cfg, history, marks, 400) for n in moved), many)


def test_multipliers_not_shown_first():
    cfg, history, marks = world(
        "mult-first", names("m", 8) + names("o", 40), count=4, favorite_share=0,
        multipliers=dict.fromkeys(names("m", 8), 1000), drawn=names("m", 6),
        multiplier_share=50)
    for moved in runs_from(cfg, history, marks, 20):
        assert {"m06", "m07"} <= set(moved)


def test_both_can_come_from_either_share():
    cfg, history, marks = world("either", ["x", "y", *names("o", 40)], favorites=["x", "y"],
                                multipliers={"x": 5}, count=2, favorite_share=50,
                                multiplier_share=50)
    with_y = Counter()
    for moved in runs_from(cfg, history, marks, 40):
        assert len(set(moved)) == 2 and "x" in moved
        with_y["y" in moved] += 1
    assert with_y[True] and with_y[False]       # x by the Multiplier's share, and by favorites'


def test_last_batch_brings_all_not_shown():
    many = names("m", 30)
    for tag, unseen, last in (("fits", 9, True), ("too-many", 10, False)):
        cfg, history, marks = world(f"last-{tag}", many + names("o", unseen), count=10,
                                    multipliers=dict.fromkeys(many, 1000), drawn=many)
        promised = core.Rotator(cfg, history, marks).preview()["split"]
        assert promised.last is last and not promised.short
        for seed in range(20):
            random.seed(seed)
            record, said = run(cfg, History(list(history.runs)), marks)
            if last:
                assert set(names("o", unseen)) <= set(record.moved)
            assert ("The last batch of this cycle: 10 wallpapers." in said) is last


def test_short_batch_is_not_said_to_be_filled():
    cfg, history, marks = world("short", ["f", "s", *names("o", 3)], favorites=["f"],
                                drawn=["s"], count=20)
    _record, said = run(cfg, history, marks)
    assert "1 favorites · 0 with a Multiplier · 3 drawn from the rest" in said
    assert "Only 1 favorite in the reserve." in said
    assert "No wallpapers with a Multiplier have Remaining left." in said
    assert "The last batch of this cycle: 4 wallpapers." in said


# ---- the end of a cycle ------------------------------------------------------

def test_new_cycle_drops_what_large_multipliers_had_left():
    cfg, history, marks = world("ends", ["big", *names("o", 5)], multipliers={"big": 1000},
                                drawn=["big", *names("o", 5)], count=3)
    preview = core.Rotator(cfg, history, marks).preview()
    assert preview["will_reset"] and preview["available_unique"] == 1
    record, said = run(cfg, history, marks)
    assert record.history_reset and record.moved_count == 3 and NEW_CYCLE in said
    usage = MultiplierStore().usage(history.runs)
    assert usage.remaining("big") == 1000 - record.moved.count("big")


def test_whole_cycles():
    """Every cycle shows everything, takes no fewer runs than it said, and no run is empty."""
    dice = random.Random(7)
    ended = 0
    for i in range(30):
        random.seed(i)
        everyone = names("w", dice.randint(1, 14))
        some = lambda: dice.sample(everyone, dice.randint(0, len(everyone)))
        cfg, history, marks = world(
            f"cycles{i}", everyone, favorites=some(), count=dice.randint(1, 16),
            multipliers={name: dice.choice([1, 2, 5, 1000]) for name in some()},
            favorite_share=dice.choice([0, 10, 40, 100]),
            multiplier_share=dice.choice([0, 10, 40]))
        shown, runs, said, cycles = set(), 0, None, 0
        for _ in range(60):
            if cycles == 3:
                break
            promised = core.Rotator(cfg, history, marks).preview()["split"]
            record, _said = run(cfg, history, marks)
            assert record.moved and record.history_reset == promised.new_cycle, i
            assert promised.batch <= record.moved_count <= promised.batch_most, i
            if promised.new_cycle:
                assert shown == set(everyone) and runs >= said, i
                shown, runs, said, cycles = set(), 0, None, cycles + 1
            said = said or promised.runs_left or 1
            shown |= set(record.moved)
            runs += 1
            if promised.last:
                assert shown == set(everyone), i
        assert promised.full or cycles == 3, i
        ended += cycles
    assert ended > 60


def test_library_smaller_than_a_batch():
    cfg, history, marks = world("small", names("o", 4), count=20)
    for number in range(4):
        record, _said = run(cfg, history, marks)
        assert record.moved_count == 4 and record.history_reset is (number > 0)


def test_more_favorites_than_a_full_share():
    marked = names("f", 12)
    cfg, history, marks = world("all-fav", marked + names("o", 6), favorites=marked, count=5,
                                favorite_share=100, multiplier_share=0)
    for _ in range(8):
        split = core.Rotator(cfg, history, marks).preview()["split"]
        assert split.full and split.runs_left is None and not split.new_cycle
        assert run(cfg, history, marks)[0].moved_count == 5


def test_one_not_shown_that_could_not_be_returned():
    """It is not shown yet, so the cycle goes on, but for one run only."""
    cfg, history, marks = world("held", ["big", "o"], current=["held"], count=1,
                                multipliers={"big": 3}, drawn=["big", "o"])
    with failing("held"):
        record, _said = run(cfg, history, marks)
        assert record.moved == ["big"] and not record.history_reset
        assert core.Rotator(cfg, history, marks).preview()["will_reset"]
        record, said = run(cfg, history, marks)
    assert record.history_reset and record.moved_count == 1 and STUCK_CYCLE in said


def test_one_not_returned_and_nothing_else_with_remaining():
    cfg, history, marks = world("held-alone", ["o"], current=["held"], count=1, drawn=["o"])
    with failing("held"):
        record, _said = run(cfg, history, marks)
    assert record.history_reset and record.moved == ["o"]


def test_one_that_never_moves():
    """Its cycle goes on without it. A batch of it alone is drawn once at most."""
    for tag, large, current in (("alone", [], []), ("large", names("m", 3), []),
                                ("both", [], ["bad"])):         # also stuck in myprojects
        others = names("o", 20) + large
        for seed in range(4):
            random.seed(seed)
            cfg, history, marks = world(f"never-{tag}{seed}", ["bad", *others], current=current,
                                        multipliers=dict.fromkeys(large, 1000), count=5)
            shown, cycles, failed = set(), 0, []
            with failing("bad"):
                for _ in range(24):
                    promised = core.Rotator(cfg, history, marks).preview()["split"]
                    record, _said = run(cfg, history, marks)
                    assert record.history_reset == promised.new_cycle
                    if record.history_reset:
                        assert shown == set(others)
                        shown, cycles = set(), cycles + 1
                    shown |= set(record.moved)
                    assert record.moved or not (large or current or "bad" in failed)
                    failed = record.failed
            assert cycles >= (2 if large else 4)    # large ones take most of a batch


def test_more_that_never_move_than_a_batch_tries():
    """Each empty run tries others, so there are no more in a row than it takes to try
    them all once: one, when they are no more than a batch."""
    for tag, size, stuck, total, settings in (
            ("seven", 5, 7, 30, {}), ("three", 2, 3, 8, {"favorite_share": 0, "multiplier_share": 0}),
            ("two", 1, 2, 6, {}), ("favorite", 1, 1, 6, {})):
        bad, good = names("b", stuck), names("o", total - stuck)
        for seed in range(4):
            random.seed(seed)
            cfg, history, marks = world(f"more-{tag}{seed}", bad + good, count=size,
                                        favorites=bad if tag == "favorite" else (), **settings)
            shown, cycles, empty, longest, was_last = set(), 0, 0, 0, False
            with failing(*bad):
                for _ in range(30):
                    promised = core.Rotator(cfg, history, marks).preview()["split"]
                    record, said = run(cfg, history, marks)
                    tried = record.moved_count + len(record.failed)
                    assert promised.batch <= tried <= promised.batch_most
                    assert record.history_reset == promised.new_cycle
                    assert promised.new_cycle or not was_last       # `last` was kept
                    was_last = promised.last
                    if record.history_reset:
                        assert shown == set(good) and any("could be moved" in s for s in said)
                        shown, cycles = set(), cycles + 1
                    shown |= set(record.moved)
                    empty = 0 if record.moved else empty + 1
                    longest = max(longest, empty)
            assert longest <= -(-stuck // size) and cycles >= 2, (tag, seed, longest, cycles)


def test_a_passing_failure_is_still_shown():
    """One of an earlier run of the cycle is drawn like any other: it is only the newest
    run's that wait until there is nothing else."""
    for seed in range(6):
        random.seed(seed)
        cfg, history, marks = world(f"passing{seed}", ["bad", *names("o", 9)], favorites=["bad"],
                                    count=2, favorite_share=50, multiplier_share=0)
        with failing("bad"):
            assert run(cfg, history, marks)[0].failed == ["bad"]
        assert "bad" not in run(cfg, history, marks)[0].moved
        record, _said = run(cfg, history, marks)
        assert "bad" in record.moved and not record.history_reset


def test_failures_of_another_cycle():
    """They wait in the draw, but hold this cycle open until they are tried again."""
    cfg, history, marks = world("before", ["bad", *names("o", 3)], count=1, favorites=["bad"],
                                favorite_share=100, multiplier_share=0)
    with failing("bad"):
        assert run(cfg, history, marks)[0].failed == ["bad"]
        tally = core.Rotator(cfg, history, marks).preview()["tally"]
        assert tally.stuck == 1 and tally.after_reset(ordinary=True, multiplied=True).stuck == 0
        MultiplierStore().new_cycle(history.runs)
        assert core.Rotator(cfg, history, marks).preview()["tally"].stuck == 0
        assert run(cfg, history, marks)[0].moved
        assert run(cfg, history, marks)[0].failed == ["bad"]
        assert core.Rotator(cfg, history, marks).preview()["tally"].stuck == 1
    # moved since it failed, then reset by hand: it is not one that cannot be moved
    cfg, history, marks = world("since", ["bad", "o"], drawn=["o"], count=1)
    history.runs = [RunRecord("r2", "2026-10-02 10:00:00", ["bad"]),
                    RunRecord("r1", "2026-10-01 10:00:00", ["o"], failed=["bad"])]
    history.save()
    MultiplierStore().reset(history.runs, ["bad"])
    preview = core.Rotator(cfg, history, marks).preview()
    assert preview["tally"].stuck == 0 and not preview["will_reset"]


def test_reset_of_one_that_failed_to_return():
    """It was moved in, so it can be moved: a reset by hand opens the cycle for it."""
    for size in (1, 3):
        for seed in range(3):
            random.seed(seed)
            cfg, history, marks = world(f"back{size}{seed}", names("o", 6), count=size,
                                        favorite_share=0, multiplier_share=0)
            b = run(cfg, history, marks)[0].moved[0]
            with failing(b):
                assert run(cfg, history, marks)[0].failed == [b]
            while not core.Rotator(cfg, history, marks).preview()["will_reset"]:
                assert run(cfg, history, marks)[0].moved
            asked = core.Rotator(cfg, history, marks).preview()["tally"].after_one(1, 0, False)
            assert MultiplierStore().reset(history.runs, [b]) == 1
            preview = core.Rotator(cfg, history, marks).preview()
            assert (asked.cells, asked.stuck) == (preview["tally"].cells, 0)
            assert preview["tally"].stuck == 0
            assert split_batch(cfg, asked) == preview["split"]
            assert preview["split"].last and not preview["will_reset"]
            record, _said = run(cfg, history, marks)
            assert record.moved == [b] and not record.history_reset


def test_reset_of_one_that_never_moves_in_again():
    """Reset while it is in myprojects, it returns, and from then on it cannot be moved."""
    for tag, size, many in (("one", 1, []), ("five", 5, []), ("large", 5, names("m", 3))):
        for seed in range(3):
            random.seed(seed)
            cfg, history, marks = world(f"again-{tag}{seed}", names("o", 6) + many, count=size,
                                        multipliers=dict.fromkeys(many, 1000))
            while not core.Rotator(cfg, history, marks).preview()["will_reset"]:
                record, _said = run(cfg, history, marks)
            x = next(name for name in record.moved if name not in many)
            assert MultiplierStore().reset(history.runs, [x]) == 1
            real_move = shutil.move

            def move(src, dst):
                if Path(src) == Path(cfg.source) / x:
                    raise PermissionError("in use")
                return real_move(src, dst)

            with patch.object(core.shutil, "move", move):
                records = [run(cfg, history, marks)[0] for _ in range(20)]
            assert sum(record.history_reset for record in records) >= 2, (tag, seed)
            # the first failure passes for one to return it, so it takes two to know
            assert all(any(r.moved for r in records[i:i + 3]) for i in range(18)), (tag, seed)


def test_one_from_the_last_cycle_that_never_returns():
    """Not shown in this one, it must not hold it open for as long as a large Multiplier lasts."""
    many = names("m", 3)
    cfg, history, marks = world("stays", names("o", 6) + many, count=5,
                                multipliers=dict.fromkeys(many, 1000))
    b = next(name for name in run(cfg, history, marks)[0].moved if name not in many)
    MultiplierStore().new_cycle(history.runs)
    with failing(b):
        cycles = sum(run(cfg, history, marks)[0].history_reset for _ in range(12))
    assert cycles >= 2


def test_retry_that_succeeds_counts_as_usual():
    cfg, history, marks = world("retried", ["bad", *names("o", 7)], count=8, multiplier_share=0)
    with failing("bad"):
        record, _said = run(cfg, history, marks)
    preview = core.Rotator(cfg, history, marks).preview()
    assert preview["will_reset"] and preview["tally"].unseen == 1
    (Path(cfg.source) / "new").mkdir()          # not shown, and it did not fail
    preview = core.Rotator(cfg, history, marks).preview()
    assert not preview["will_reset"] and preview["tally"].unseen == 2
    assert core.Rotator(cfg, history, marks).retry(record, [], ["bad"]).moved == ["bad"]
    assert MultiplierStore().usage(history.runs).remaining("bad") == 0
    preview = core.Rotator(cfg, history, marks).preview()
    assert not preview["will_reset"] and preview["tally"].unseen == 1
    assert run(cfg, history, marks)[0].moved == ["new"]


# ---- resets and retries, through the Rotator ---------------------------------

def test_reset_of_one_in_myprojects():
    cfg, history, marks = world("reset-one", ["b"], current=["a"], multipliers={"a": 3},
                                drawn=["a"], count=5)
    assert MultiplierStore().reset(history.runs, ["a"]) == 1
    assert core.Rotator(cfg, history, marks).preview()["tally"].unseen == 2
    record, _said = run(cfg, history, marks)
    assert set(record.moved) == {"a", "b"} and not record.history_reset
    assert MultiplierStore().usage(history.runs).remaining("a") == 2


def test_reset_then_an_older_history():
    cfg, history, marks = world("older", names("o", 6), count=3)
    for _ in range(2):
        run(cfg, history, marks)
    assert MultiplierStore().reset(history.runs, names("o", 6)) == 6
    history.runs = []
    history.save()
    before = MultiplierStore().path.read_bytes()
    with patch.object(rc, "_write_atomically", side_effect=PermissionError("read-only")):
        try:
            run(cfg, history, marks)
            raise AssertionError("It ran")
        except PermissionError:
            pass
    assert MultiplierStore().path.read_bytes() == before and history.runs == []
    assert len(core.list_subfolders(cfg.destination)) == 3      # nothing went back
    assert run(cfg, history, marks)[0].moved_count == 3
    preview = core.Rotator(cfg, history, marks).preview()
    assert preview["tally"].unseen == 3 and preview["split"].last
    run(cfg, history, marks)
    assert core.Rotator(cfg, history, marks).preview()["tally"].unseen == 0


def test_retry_after_an_older_history():
    failed = RunRecord("old", "2026-10-01 10:00:00", failed=["a"])
    cfg, history, marks = world("older-retry", ["a", "b"], multipliers={"a": 3}, count=1)
    history.runs = [RunRecord("r2", "2026-10-02 10:00:00", ["a"]), failed]
    assert MultiplierStore().reset(history.runs, ["a"]) == 1
    history.runs = [failed]
    history.save()
    assert core.Rotator(cfg, history, marks).retry(failed, [], ["a"]).moved == ["a"]
    assert MultiplierStore().usage(history.runs).remaining("a") == 2


def test_lost_anchor():
    cfg, history, marks = world("anchor", names("o", 4), drawn=["o00"], count=2)
    MultiplierStore().new_cycle(history.runs)
    history.runs = []
    rotator = core.Rotator(cfg, history, marks)
    assert rotator.validate()
    MultiplierStore().new_cycle(history.runs)
    assert rotator.validate() is None
    assert run(cfg, history, marks)[0].moved_count == 2


def test_retry_of_a_used_up_favorite():
    failed = RunRecord("old", "2026-10-01 10:00:00", ["f", "o"], failed=["f", "o"])
    cfg, history, marks = world("retry", ["f", "o"], favorites=["f"], count=2)
    history.runs = [failed]
    history.save()
    result = core.Rotator(cfg, history, marks).retry(failed, [], ["f", "o"])
    assert result.moved == ["f"] and result.still_failed == ["o"]
    assert MultiplierStore().usage(history.runs).remaining("f") == 0


for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
        print("ok", name)

shutil.rmtree(TMP, ignore_errors=True)
print("all passed")
