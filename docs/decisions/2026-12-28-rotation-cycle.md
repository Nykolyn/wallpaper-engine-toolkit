---
date: 2026-12-28
status: accepted
source: "owner, in chat; measured on the owner's library"
tags: [rotator, ui]
---

# A cycle shows every wallpaper once, draws what was not shown first, and can be started over

Supersedes [Multiplier quotas](2026-10-12-multiplier-quotas.md) and
[Batch shares](2026-12-23-batch-shares.md). What still holds of them is repeated here.

**Decision.**

*A wallpaper's turns*

- A wallpaper has one folder and a **Multiplier**, 1 unless changed: how many times it
  may be drawn in a cycle. **Remaining** is what is left. It is a number, not physical
  copies in the reserve; the Copier stays removed.
- Each successful move into `myprojects` spends one appearance, and makes the
  wallpaper *shown*. A batch holds a wallpaper once. Changing a Multiplier keeps what
  was spent.

*Who is drawn first*

- Each batch keeps two minimum shares, 10 % each by default: favorites, then
  wallpapers with a Multiplier above 1. A share is a number, or a percentage of
  Folders per run, rounded up; 0 reserves nothing. If the two ask for more than the
  batch, favorites are filled first. A shortage is filled by the ordinary draw, and said.
- In both shares those not shown come first, at random, then the others with equal
  chances. **The favorites' share also takes used-up ones**, which stay at Remaining 0;
  the Multiplier's needs Remaining.
- The rest is drawn from everything with Remaining, weighted by it, as before. Once all
  those not shown fit in it, they go first.
- Favorites are the [local marks](2026-12-23-favorites-steam-and-local.md); a run never
  asks Steam. If they cannot be read it goes ahead with none reserved, and warns.

*The end of a cycle*

- A new cycle begins by itself at the first run that finds every wallpaper shown, not
  when every Remaining is 0. What large Multipliers had left is dropped. A batch near
  the end may be short, and is not filled from the next cycle.
- A folder that this cycle failed to move does not hold it open. Those that failed in
  the newest run are drawn last.

*Starting over by hand*

- One wallpaper, the ordinary ones, those with a Multiplier, or both groups, which is a
  new cycle. It asks first and says what the next batch becomes.
- A reset is kept in `multipliers.json`, **never in the history**: `history.json` keeps
  its shape and its runs. An older version still reads both files; it does not
  know resets of one wallpaper or one group and counts without them.
- If the run a cycle is counted from is lost, there are no numbers and no run until the
  owner starts a new cycle. Files that cannot be read are never taken as empty.

*The look* was chosen by the owner from three working mock-ups: A, a ring and a card, for
the page; B, the groups with Now and After, for the resets. The state in a row has a mark and a word,
so colour is never the only sign.

**Why.** The owner gives wallpapers a Multiplier and marks favorites, and wants what
has not been shown before anything repeats. The old draw weighted everything by
Remaining: one wallpaper with 1 000 came in every run, and one with 2 waited for dozens.
The end of a cycle did not work. In a simulation of a library of 38 000 with batches of
200, the batch fell to 28 after about 195 runs, then to 3, and stayed there for some 800:
three wallpapers with a Multiplier of 1 000 held the cycle open. The rest of the batch
stays weighted: the owner's rules were about the two shares, and a large Multiplier
should still mean often.

The older note kept used-up favorites out, so that none returned while other wallpapers
had not been shown. The owner decided otherwise: the share is there to bring favorites in
every run, and those not shown still go first.

Resets are kept beside the Multipliers because the alternatives cost more. Marking or
removing runs in the history would lose what the Tracker and the log need, and could not
reset one wallpaper. A counter for every wallpaper would be a second truth that can drift
from the history.

A folder that never moves would have kept a cycle open for ever, with runs that move
nothing. The price is that one that failed for a passing reason may wait for the next
cycle, unless its run is retried.

**Consequences.** Wallpapers added to the reserve are not shown, so they keep a cycle
open. Shares that fill the whole batch leave the rest no place, and the page warns that
the cycle may never end. A few runs can move nothing when more folders than a batch holds
turn out to be stuck at the end. A reset cannot be undone. `multipliers.json` has one new
optional key, `resets`, and its version stays 1. The words are *shown*, *not shown*,
*partly*, *used up*, *cycle* and *reset*; the pages no longer say "quota". See
[Rotator](../rotator.md#the-cycle) and [Development](../development.md#multiplier-state).
