---
date: 2026-12-11
status: accepted
source: "owner, in chat"
tags: [engine, tracker]
---

# Read both Wallpaper Engine layouts, the 2.8 one and the 2.9 one

**Decision.** The toolkit reads `bin/playliststate.bin` in both its layouts —
`PLPV0005` (up to Wallpaper Engine 2.8) and `PLPV0008` (2.9) — and writes a
file back in the layout it was read in. It looks for the playlist object in
Wallpaper Engine's memory in both layouts too. In `PLPV0008` the u32 after the
four unknown numbers is taken for the pass number: it stood still across a
wallpaper change, as the old one did. The 2.9 object in memory has no pass
number, so a reading from it never counts as a different pass.

**Why.** Wallpaper Engine 2.9.3 (update applied 2026-12-11) changed both. The
state file stopped parsing ("no readable playliststate.bin"), the memory search
found nothing, and the countdown fell back to its estimate. Measured on the
live 2.9.3: the deck is still the entries to come in playlist order (the
wallpaper put on screen left it, nothing else moved); the timer ticks at +124
in step with the clock and stands still on a paused monitor. Keeping the 2.8
layout costs a few lines and keeps a machine that has not updated working.

**Consequences.** `wallpaper_timer.read_state_file` / `write_state_file` and
`we_memory.LAYOUTS` carry both. The meaning of the four numbers before the
pass number is unknown; they are carried through untouched. The update threw
away both monitors' passes (Wallpaper Engine could not read the old file), so
the first look with this version sees a reset — see
[Restore](../restore.md). Restoring was tried on the live 2.9.3: the tray's
Quit command still closes it, it took the rewritten `PLPV0008` deck (55 to
come) and drew the next wallpaper from it (54), without starting over.
