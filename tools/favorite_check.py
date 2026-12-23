"""Live check of writing a favorite: python tools/favorite_check.py <workshop id>

Talks to the real Steam account: reads the mark, changes it, reads it back and
puts it back. Run it only with the owner's yes.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.engines.steam_ugc import SteamUgc, read_favorites


def main(item_id: str) -> None:
    def write(on: bool) -> None:
        with SteamUgc() as ugc:
            ugc.set_favorite(item_id, on)
        print(f"asked Steam to {'add' if on else 'remove'}: accepted")

    def read() -> bool:
        found = item_id in read_favorites()
        print(f"{item_id} favorite: {found}")
        return found

    before = read()
    try:
        write(not before)
        read()
    finally:
        write(before)
    read()


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit(__doc__)
    main(sys.argv[1])
