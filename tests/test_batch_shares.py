"""Guaranteed shares of a batch for favorites and for Multiplier above 1."""
from __future__ import annotations

import json
import os
import random
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
TMP = Path(tempfile.mkdtemp(prefix="batch_shares_test_"))
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir()

from app.engines.favorites import FavoritesStore                          # noqa: E402
from app.engines.multipliers import MultiplierStore                       # noqa: E402
from app.engines.rotator import config as rc, core                        # noqa: E402
from app.engines.rotator.config import Config, History, RunRecord         # noqa: E402
from app.engines.rotator.meta import read_meta                            # noqa: E402
from app.engines.rotator.runner import RotationRun                        # noqa: E402
from tallies import tally_of                                              # noqa: E402


def names(prefix, n):
    return [f"{prefix}{i:02d}" for i in range(n)]


def world(tag, reserve, current=(), favorites=(), multiplied=(), used=(), **settings):
    """A reserve and a myprojects of their own; `used` were drawn by an earlier run."""
    root = TMP / tag
    src, dst, dup = root / "reserve", root / "myprojects", root / "duplicates"
    for folder in (src, dst, dup):
        folder.mkdir(parents=True)
    for folder, inside in ((src, reserve), (dst, current)):
        for name in inside:
            (folder / name).mkdir()
    rc.HISTORY_PATH = root / "history.json"
    history = History([RunRecord("old", "2026-10-01 10:00:00", list(used))] if used else [])
    history.save()
    store = MultiplierStore()
    for name in multiplied:
        store.set_multiplier(name, 3)
    marks = FavoritesStore(root / "favorites.sqlite")
    for name in favorites:
        marks.set_local(name, True)
    cfg = Config(source=str(src), destination=str(dst), duplicates=str(dup),
                 refresh_playlist=False, **settings)
    return cfg, history, marks


def run(cfg, history, marks):
    events = []
    rotator = core.Rotator(cfg, history, marks)
    record = rotator.run(events.append)
    return rotator, record, events


def warnings(events):
    return [e.message for e in events if e.level == "WARN"]


def lines(events):
    return [e.message for e in events if e.phase == "select"]


def shortages(events):
    """The share lines after the split: what came short, or was not there."""
    said = lines(events)
    at = next(i for i, line in enumerate(said) if "drawn from the rest" in line)
    return [line for line in said[at + 1:]
            if not line.startswith(("Selected ", "The last batch "))]


# ---- sizes and settings ------------------------------------------------------

assert core.share_size(10, "percent", 200) == 20
assert core.share_size(10, "percent", 5) == 1
assert core.share_size(0, "percent", 200) == 0
assert core.share_size(300, "number", 200) == 200
assert core.share_size(300, "percent", 10) == 10          # never more than the batch
assert core.share_size(7, "number", 200) == 7

SHARES = ("favorite_share", "favorite_unit", "multiplier_share", "multiplier_unit")


def shares(c):
    return tuple(getattr(c, f) for f in SHARES)


DEFAULTS = (10, "percent", 10, "percent")


def test_zero_share_survives():
    rc.CONFIG_PATH = TMP / "zero.json"
    Config(favorite_share=0, multiplier_share=0, multiplier_unit="number").save()
    assert shares(Config.load()) == (0, "percent", 0, "number")


def test_old_config_gets_defaults():
    old = Config.from_dict({"count": 5, "source": "x", "newer_key": 1})
    assert shares(old) == DEFAULTS and old.count == 5 and old._extra == {"newer_key": 1}


def test_bad_values_fall_back():
    def of(**data):
        return shares(Config.from_dict(data))

    assert of(favorite_share=101, multiplier_share=-1) == DEFAULTS
    assert of(favorite_share=True, multiplier_share="20") == DEFAULTS
    assert of(favorite_share=2.5, favorite_unit="pct", multiplier_unit=["number"]) == DEFAULTS
    assert of(favorite_share=100_001, favorite_unit="number") == (10, "number", 10, "percent")
    assert of(favorite_share=100_000, favorite_unit="number", multiplier_share=100) == \
        (100_000, "number", 100, "percent")
    # one bad value takes only its own field with it
    assert of(favorite_share=30, multiplier_share=200) == (30, "percent", 10, "percent")
    # an unknown unit is percent, so the share is held to percent's limit
    assert of(favorite_share=300, favorite_unit="pct") == DEFAULTS
    assert Config.from_dict({"count": 0}).count == 1000


def split(fav=10, mult=10, count=200, available=1000, favorites=500, multiplied=500, both=0):
    cfg = Config(favorite_share=fav, multiplier_share=mult, count=count)
    return core.split_batch(cfg, tally_of(available, favorites, multiplied, both))


def test_split_batch():
    s = split(70, 50)
    assert (s.batch, s.favorites, s.multiplied, s.rest) == (200, 140, 60, 0)
    assert (s.favorites_asked, s.multiplied_asked) == (140, 100)
    assert (s.favorites_ready, s.multiplied_ready) == (500, 500)
    s = split(50, 50, favorites=100, multiplied=100, both=100)   # all of them both
    assert (s.favorites, s.multiplied, s.rest) == (100, 0, 100)
    s = split(10, 50, favorites=100, multiplied=100, both=90)    # 80 are certain
    assert (s.favorites, s.multiplied, s.rest) == (20, 80, 100)
    s = split(available=5, favorites=0, multiplied=0)            # a short tail
    assert (s.batch, s.favorites, s.multiplied, s.rest) == (5, 0, 0, 5)
    assert (s.favorites_asked, s.multiplied_asked) == (20, 20)   # of the 200, not of the 5


# ---- the draw ----------------------------------------------------------------

def test_run_takes_at_least_the_shares():
    fav, mult = names("f", 10), names("m", 10)
    all_favorites_first = []
    for seed in range(10):
        random.seed(seed)
        cfg, history, marks = world(f"take{seed}", fav + mult + names("o", 80),
                                    favorites=fav, multiplied=mult, count=20,
                                    favorite_share=50, multiplier_share=50)
        rotator, record, events = run(cfg, history, marks)
        assert sorted(record.moved) == sorted(fav + mult)
        assert (rotator.drawn_favorites, rotator.drawn_multiplied) == (10, 10)
        assert "10 favorites · 10 with a Multiplier · 0 drawn from the rest" in lines(events)
        all_favorites_first.append(set(record.moved[:10]) == set(fav))
    assert not any(all_favorites_first)          # a run stopped part-way is a mix


def test_shortage_is_filled_by_the_rest():
    fav, mult = names("f", 3), names("m", 1)
    cfg, history, marks = world("short", fav + mult + names("o", 30), favorites=fav,
                                multiplied=mult, count=20,
                                favorite_share=50, multiplier_share=25)
    rotator, record, events = run(cfg, history, marks)
    assert record.moved_count == 20 and set(fav + mult) <= set(record.moved)
    assert (rotator.drawn_favorites, rotator.drawn_multiplied) == (3, 1)
    assert "3 favorites · 1 with a Multiplier · 16 drawn from the rest" in lines(events)
    assert shortages(events) == [
        "Only 3 favorites in the reserve; the ordinary draw fills the other 7.",
        "Only 1 with a Multiplier has Remaining left; the ordinary draw fills the other 4."]
    assert warnings(events) == []                # a shortage is not a problem


def test_second_share_gets_what_is_left():
    fav, mult = names("f", 10), names("m", 10)
    cfg, history, marks = world("full", fav + mult, favorites=fav, multiplied=mult,
                                count=10, favorite_share=70, multiplier_share=50)
    rotator, _record, events = run(cfg, history, marks)
    assert (rotator.drawn_favorites, rotator.drawn_multiplied) == (7, 3)
    assert shortages(events) == [
        "With a Multiplier gets 3 of the 5 asked for: favorites are filled first."]


def test_used_up_favorite_is_drawn_by_its_share_only():
    for share, drawn in ((2, 2), (1, 1)):
        cfg, history, marks = world(f"spent{share}", ["spent", "fresh", *names("o", 8)],
                                    favorites=["spent", "fresh"], used=["spent"], count=5,
                                    favorite_share=share, favorite_unit="number",
                                    multiplier_share=0)
        rotator, record, _events = run(cfg, history, marks)
        assert ("spent" in record.moved) is (share == 2) and "fresh" in record.moved
        assert rotator.drawn_favorites == drawn
        assert MultiplierStore().usage(history.runs).remaining("spent") == 0


def test_both_counts_once():
    both = names("b", 4)
    cfg, history, marks = world("both", both + names("o", 20), favorites=both,
                                multiplied=both, count=8,
                                favorite_share=50, multiplier_share=50)
    rotator, record, events = run(cfg, history, marks)
    assert record.moved_count == 8 and set(both) <= set(record.moved)
    assert (rotator.drawn_favorites, rotator.drawn_multiplied) == (4, 0)
    assert shortages(events) == ["Every wallpaper with a Multiplier and Remaining is already "
                                 "drawn as a favorite; the ordinary draw fills the 4."]


def test_nothing_to_draw_from():
    cfg, history, marks = world("none", names("o", 30), count=20,
                                favorite_share=100, multiplier_share=0)
    assert shortages(run(cfg, history, marks)[2]) == [
        "No favorites in the reserve; the ordinary draw fills the 20."]
    cfg, history, marks = world("none2", names("o", 30), count=20,
                                favorite_share=0, multiplier_share=25)
    assert shortages(run(cfg, history, marks)[2]) == [
        "No wallpapers with a Multiplier have Remaining left; the ordinary draw fills the 5."]


def test_few_multiplied_mostly_favorites():
    fav = names("f", 300)
    mult = fav[:36] + names("m", 4)
    cfg, _history, marks = world("overlap", fav + names("m", 4) + names("o", 696),
                                 count=100, favorite_share=10, multiplier_share=10)
    store = MultiplierStore()
    for name in mult:
        store.set_multiplier(name, 3)
    marks.import_copies(fav)
    for seed in range(10):
        random.seed(seed)
        _rotator, record, events = run(cfg, History([]), marks)
        assert "10 favorites · 10 with a Multiplier · 80 drawn from the rest" in lines(events)
        assert shortages(events) == []
        assert len(set(record.moved) & set(mult)) >= 10


def test_never_less_than_preview_promised():
    dice, seen_by = random.Random(1), Counter()
    for i in range(150):
        random.seed(i)
        everyone = names("w", dice.randint(1, 12))
        some = lambda: dice.sample(everyone, dice.randint(0, len(everyone)))
        cfg, history, marks = world(
            f"rand{i}", everyone, favorites=some(), multiplied=some(),
            used=some() + some() + some(),
            count=dice.randint(1, 12), favorite_share=dice.choice([0, 10, 50, 100]),
            multiplier_share=dice.choice([0, 10, 50, 100]))
        preview = core.Rotator(cfg, history, marks).preview()
        promised = preview["split"]
        _rotator, record, events = run(cfg, history, marks)
        said = next(line for line in lines(events) if "drawn from the rest" in line)
        favorites, multiplied, rest = (int(part.split()[0]) for part in said.split(" · "))
        assert favorites == promised.favorites, (i, promised, said)
        assert promised.multiplied <= multiplied <= promised.multiplied_most, (i, promised, said)
        assert favorites + multiplied + rest == record.moved_count
        assert promised.batch <= record.moved_count <= promised.batch_most, (i, promised, said)
        assert promised.new_cycle == preview["will_reset"] == record.history_reset
        after = core.Rotator(cfg, history, marks).preview()["tally"]
        if promised.last:
            assert not after.unseen, (i, promised, said)
        seen_by[promised.last, promised.new_cycle, promised.batch < promised.batch_most] += 1
    assert len(seen_by) == 4, seen_by       # ordinary, last, last of an unsure size, new cycle


def test_protected_favorite_stays_and_is_not_counted():
    cfg, history, marks = world("kept", ["p", *names("o", 6)], current=["[protected] p"],
                                favorites=["p"], count=4, favorite_share=50)
    seen = core.Rotator(cfg, history, marks).preview()["split"]
    assert (seen.favorites_ready, seen.favorites, seen.batch) == (0, 0, 4)
    rotator, record, _events = run(cfg, history, marks)
    assert "p" not in record.moved and rotator.drawn_favorites == 0
    assert (Path(cfg.destination) / "[protected] p").is_dir()


def test_shares_after_a_reset():
    everyone = ["f", "m", *names("o", 8)]
    cfg, history, marks = world("reset", everyone, favorites=["f"], count=4,
                                favorite_share=25, multiplier_share=25)
    MultiplierStore().set_multiplier("m", 2)
    history.runs[:0] = [RunRecord("a", "2026-10-01 10:00:00", everyone)]
    history.save()
    preview = core.Rotator(cfg, history, marks).preview()
    assert preview["will_reset"] and preview["available_unique"] == 1
    assert (preview["split"].favorites, preview["split"].multiplied,
            preview["split"].rest) == (1, 1, 2)
    rotator, record, _events = run(cfg, history, marks)
    assert record.history_reset and {"f", "m"} <= set(record.moved)
    assert (rotator.drawn_favorites, rotator.drawn_multiplied) == (1, 1)


def test_preview_counts_what_returns():
    cfg, history, marks = world("seen", names("o", 6), current=["f", "m"],
                                favorites=["f"], multiplied=["m"], count=8,
                                favorite_share=50, multiplier_share=25)
    preview = core.Rotator(cfg, history, marks).preview()
    assert preview["favorites_problem"] == ""
    assert preview["split"] == core.Split(
        8, 8, 1, 1, 6, 4, 2, 1, 1, 1, new_cycle=False, last=True, short=False, full=False,
        runs_left=1)
    # other shares, from the same counts, without looking at the folders again
    cfg.favorite_share = 0
    assert core.split_batch(cfg, preview["tally"]) == \
        core.Rotator(cfg, history, marks).preview()["split"]


def test_unreadable_favorites_still_runs():
    cfg, history, marks = world("garbage", names("o", 6), count=4)
    marks.path.write_bytes(b"not a database" * 100)
    assert core.Rotator(cfg, history, marks).validate() is None
    preview = core.Rotator(cfg, history, marks).preview()
    assert preview["favorites_problem"] and preview["split"].favorites == 0
    rotator, record, events = run(cfg, history, marks)
    assert record.moved_count == 4 and rotator.drawn_favorites == 0
    assert sum("Favorites could not be read" in w for w in warnings(events)) == 1


def test_meta_keeps_counts():
    both, fav, mult = ["b"], ["f"], ["m"]
    cfg, history, _ = world("meta", both + fav + mult, multiplied=both + mult, count=3)
    store = FavoritesStore()                      # the one a run makes for itself
    for name in both + fav:
        store.set_local(name, True)
    session = RotationRun(cfg, history)
    session.execute()
    meta = read_meta()[session.run_id]
    assert (meta.favorites, meta.multiplied) == (2, 1)
    store.path.unlink()


def test_no_wallpaper_twice():
    fav, mult = names("x", 15), names("x", 25)[10:]
    for seed in range(10):
        random.seed(seed)
        cfg, history, marks = world(f"once{seed}", names("x", 30), favorites=fav,
                                    multiplied=mult, count=25,
                                    favorite_share=40, multiplier_share=40)
        _rotator, record, _events = run(cfg, history, marks)
        assert len(record.moved) == len(set(record.moved)) == 25


for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
        print("ok", name)

shutil.rmtree(TMP, ignore_errors=True)
print("all passed")
