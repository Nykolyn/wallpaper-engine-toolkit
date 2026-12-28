"""Made-up counts for what is given a `Tally`."""
from __future__ import annotations

from collections import Counter

from app.engines.rotator.core import Tally


def tally_of(available: int, favorites: int, multiplied: int, both: int = 0, *,
             used: int = 0, state: str = "not") -> Tally:
    """`available` wallpapers in one `state`, and `used` ordinary ones used up."""
    plain = available - favorites - multiplied + both
    assert plain >= 0, "more favorites and Multipliers than wallpapers"
    cells = Counter({(True, state, True): both, (True, state, False): multiplied - both,
                     (False, state, True): favorites - both, (False, state, False): plain})
    cells[False, "used", False] += used
    return Tally(cells, 0, 0)
