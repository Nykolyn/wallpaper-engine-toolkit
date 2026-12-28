"""Resets of one wallpaper, a group or the whole cycle, kept beside the Multipliers."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
TMP = Path(tempfile.mkdtemp(prefix="cycle_reset_test_"))
os.environ["WALLPAPER_TOOLKIT_DATA"] = str(TMP / "data")
(TMP / "data").mkdir()

from app.engines.multipliers import CycleLost, MultiplierStore, identity   # noqa: E402
from app.engines.rotator import config as rc                               # noqa: E402
from app.engines.rotator.config import RunRecord                           # noqa: E402


def run(run_id, *moved, reset=False):
    return RunRecord(run_id, "2026-10-01 10:00:00", list(moved), history_reset=reset)


def store_of(tag, **multipliers):
    store = MultiplierStore(TMP / tag / "multipliers.json")
    for name, value in multipliers.items():
        store.set_multiplier(name, value)
    return store


def remaining(store, runs, *names):
    """As another copy of the file has it, which must agree with this one."""
    usage = store.usage(runs)
    again = MultiplierStore(store.path).usage(runs)
    found = [usage.remaining(name) for name in names]
    assert found == [again.remaining(name) for name in names]
    return found[0] if len(names) == 1 else found


def saved(store):
    return json.loads(store.path.read_text(encoding="utf-8"))


def refused(action, kind=ValueError):
    try:
        action()
    except kind:
        return
    raise AssertionError("It was accepted")


# ---- one wallpaper and a group -----------------------------------------------

store = store_of("one", a=3)
runs = [run("r1", "a", "b")]
usage = store.usage(runs)
assert usage.shown("a") and usage.shown("[protected] B") and not usage.shown("c")
assert (usage.used_at("a"), usage.used_at("c")) == (1, 0)
assert usage.resettable(ordinary=True, multiplied=True) == ["a", "b"]
assert usage.resettable(ordinary=True, multiplied=False) == ["b"]
assert usage.resettable(ordinary=False, multiplied=True) == ["a"]
assert usage.resettable(ordinary=False, multiplied=False) == []

assert store.reset(runs, ["[protected] A"]) == 1
assert remaining(store, runs, "a", "b") == [3, 0] and not store.usage(runs).shown("a")
assert saved(store)["version"] == 1
assert saved(store)["resets"] == {"cycle": "initial", "used": {"a": 1}}
runs.insert(0, run("r2", "a"))              # it was in myprojects, came back and was drawn
assert remaining(store, runs, "a") == 2 and store.usage(runs).used("a") == 1

before = store.path.read_bytes()
assert store.reset(runs, ["never", "drawn"]) == 0 and store.reset(runs, []) == 0
assert store.path.read_bytes() == before
assert store.reset(runs, ["b", "b", "never"]) == 1
after = store.path.read_bytes()
assert store.reset(runs, ["b"]) == 0        # pressed twice
assert store.path.read_bytes() == after
assert remaining(store, runs, "b") == 1
runs.insert(0, run("r3", "b"))
assert remaining(store, runs, "a", "b") == [2, 0]
assert store.reset(runs, store.usage(runs).resettable(ordinary=True, multiplied=True)) == 2
assert remaining(store, runs, "a", "b") == [3, 1]

nothing = store_of("untouched")
assert nothing.reset([run("r1", "a")], ["b"]) == 0 and not nothing.path.exists()

# A Multiplier changed after the reset, both ways and to 1.
store = store_of("changed", a=3)
runs = [run("r2", "a"), run("r1", "a")]
assert store.reset(runs, ["a"]) == 1
runs.insert(0, run("r3", "a"))
for multiplier, left in ((3, 2), (5, 4), (1, 0), (2, 1)):
    store.set_multiplier("a", multiplier)
    assert remaining(store, runs, "a") == left

# The history put back from a snapshot older than the reset.
store = store_of("older", a=3)
runs = [run("r3", "a"), run("r2", "a"), run("r1", "a", "b")]
assert store.reset(runs, ["a", "b"]) == 2
for shorter in (runs[1:], runs[2:], []):
    assert remaining(store, shorter, "a", "b") == [3, 1]
    assert store.usage(shorter).used("a") == 0

# What the shorter history no longer has is not forgiven a second time either.
before = store.path.read_bytes()
store.settle(runs)
assert store.path.read_bytes() == before
store.settle(runs[2:])
assert saved(store)["resets"] == {"cycle": "initial", "used": {"a": 1, "b": 1}}
assert remaining(store, runs[2:], "a", "b") == [3, 1]
assert remaining(store, [run("r4", "a", "b"), *runs[2:]], "a", "b") == [2, 0]
with patch.object(rc, "_write_atomically", side_effect=PermissionError("read-only")):
    refused(lambda: store.settle([]), OSError)
assert saved(store)["resets"]["used"] == {"a": 1, "b": 1}
store.settle([])
assert saved(store)["resets"]["used"] == {} and remaining(store, [], "a") == 3

# A favorite is drawn over its Multiplier: the reset gives back no more than that.
store = store_of("over")
runs = [run("r2", "a"), run("r1", "a")]
assert remaining(store, runs, "a") == 0
assert store.reset(runs, ["a"]) == 1 and remaining(store, runs, "a") == 1
runs.insert(0, run("r3", "a"))
assert remaining(store, runs, "a") == 0

# ---- a new cycle by itself leaves the credits behind -------------------------

store = store_of("credits", a=3)
runs = [run("r1", "a")]
store.reset(runs, ["a"])
runs.insert(0, run("r2", "a", reset=True))
assert remaining(store, runs, "a") == 2     # not forgiven a second time
runs.insert(0, run("r3", "b"))
assert store.reset(runs, ["b"]) == 1
assert saved(store)["resets"] == {"cycle": "reset:r2", "used": {"b": 1}}
old = run("r0")
runs.append(old)
runs.insert(0, run("r4", reset=True))
store.record_retry(runs, old, "a")
assert "resets" not in saved(store)

# ---- a new cycle by hand -----------------------------------------------------

store = store_of("cycle", a=3)
runs = [run("r2", "a", "b"), run("r1", "a", "c")]
store.reset(runs, ["b"])
store.new_cycle(runs)
assert remaining(store, runs, "a", "b", "c") == [3, 1, 1]
assert store.usage(runs).resettable(ordinary=True, multiplied=True) == []
assert saved(store) == {"version": 1, "multipliers": {"a": 3}, "retries": [],
                        "baseline": {"run_id": "r2", "moved_count": 2, "active": []}}
store.record_retry(runs, runs[0], "a")
runs[0].moved.append("a")                   # the retry of the run it starts from
assert store.usage(runs).used("a") == 1
runs.insert(0, run("r3", "a", "c"))
assert remaining(store, runs, "a", "b", "c") == [1, 1, 0]
store.reset(runs, ["c"])
assert remaining(store, runs, "a", "b", "c") == [1, 1, 1]

store = store_of("twice", a=3)
runs = [run("r2", "b"), run("r1")]
store.new_cycle(runs)
store.record_retry(runs, runs[1], "a")      # an older run's, and the newest one's
runs[1].moved.append("a")
runs[0].moved.append("a")
assert remaining(store, runs, "a") == 1
store.new_cycle(runs)
assert remaining(store, runs, "a", "b") == [3, 1]
store.new_cycle(runs)
assert remaining(store, runs, "a", "b") == [3, 1]

store = store_of("first", a=2)
store.new_cycle([])
assert remaining(store, [], "a") == 2
runs = [run("r1", "a", "b")]
assert remaining(store, runs, "a", "b") == [1, 0]

store = store_of("from-a-reset", a=2)
runs = [run("r1", "a", reset=True)]
store.new_cycle(runs)
assert remaining(store, runs, "a") == 2

# ---- the run it is counted from is gone --------------------------------------

store = store_of("lost", a=2)
runs = [run("r2", "a"), run("r1", "a", "b")]
store.new_cycle(runs)
restored = runs[1:]
for lost in (restored, []):
    refused(lambda: store.usage(lost), CycleLost)
    refused(lambda: store.reset(lost, ["a"]), CycleLost)
assert issubclass(CycleLost, ValueError)
store.new_cycle(restored)
assert remaining(store, restored, "a", "b") == [2, 1]
restored.insert(0, run("r3", "a"))
assert remaining(store, restored, "a", "b") == [1, 1]

# ---- what cannot be read or written ------------------------------------------

store = store_of("refused", a=2)
good = {"version": 1, "multipliers": {"a": 2}, "baseline": None, "retries": []}
runs = [run("r1", "a")]
for resets in (None, [], {"cycle": 1}, {"cycle": "initial"}, {"used": {}},
               {"cycle": 1, "used": {}}, {"cycle": "initial", "used": []},
               *({"cycle": "initial", "used": {"a": count}} for count in (0, -1, True, 1.0, "1")),
               {"cycle": "initial", "used": {"A": 1}}, {"cycle": "initial", "used": {"a/b": 1}}):
    store.path.write_text(json.dumps({**good, "resets": resets}), encoding="utf-8")
    before = store.path.read_bytes()
    broken = MultiplierStore(store.path)
    assert broken.problem, resets
    refused(lambda: broken.usage(runs))
    refused(lambda: broken.reset(runs, ["a"]))
    refused(lambda: broken.new_cycle(runs))
    assert store.path.read_bytes() == before
store.path.write_text(json.dumps(good), encoding="utf-8")
store.reload()

# A name with the prefix twice must not write a key that the file is then refused for.
twice = [run("r1", "[protected] [protected] a")]
assert store.reset(twice, [twice[0].moved[0]]) == 1
assert remaining(store, twice, "a") == 2 and identity(twice[0].moved[0]) == "a"

store.path.write_text(json.dumps(good), encoding="utf-8")
store.reload()
with patch.object(rc, "_write_atomically", side_effect=PermissionError("read-only")):
    refused(lambda: store.reset(runs, ["a"]), OSError)
    assert store.usage(runs).remaining("a") == 1
    refused(lambda: store.new_cycle(runs), OSError)
assert remaining(store, runs, "a") == 1 and saved(store) == good

shutil.rmtree(TMP)
print("PASS resets of a wallpaper, a group and the cycle; lost, malformed and unwritable files")
