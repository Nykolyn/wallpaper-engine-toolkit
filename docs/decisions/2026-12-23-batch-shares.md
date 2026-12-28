---
date: 2026-12-23
status: superseded
superseded_by: "[The rotation cycle](2026-12-28-rotation-cycle.md)"
source: "owner, in chat, on the favorites branch"
tags: [rotator]
---

# A batch keeps guaranteed shares for favorites and for a Multiplier above 1

**Decision.** Each batch reserves two shares, both 10 % by default: one for
favorites, one for wallpapers with a Multiplier above 1.

- A share is a number of wallpapers, or a percentage **of the batch**, rounded up.
  0 reserves nothing. It is a **minimum**: the rest of the batch is drawn as
  before, from everything left, and may bring more of either.
- Favorites are drawn first, then the Multiplier share from what they left. A
  wallpaper that is both counts as a favorite. The second share is sized from what
  is really left after the first draw, so the preview can only say "at least".
- [Quotas](2026-10-12-multiplier-quotas.md) keep their meaning: only wallpapers
  with Remaining are drawn, weighted by it, each spends one appearance, and the
  cycle ends as it did.
- A shortage is filled by the ordinary draw and said: on the page, in the question
  before the run and in its log. If the two ask for more than the batch,
  favorites are filled first.

**Why.** The owner wants every rotation to bring some of the wallpapers they like,
not to leave it to a draw from a reserve of tens of thousands. A percentage of all
favorites would have been hundreds a run in one real library, more than its
batch of 200. A favorite outside the quotas could return while other wallpapers have
not been shown once, and the cycle would lose its meaning.

**Consequences.** `config.json` has four more settings, `run_meta.json` two more
counts, and `history.json` keeps its shape. The share uses the
[local favorites](2026-12-23-favorites-steam-and-local.md), so a run never waits
for Steam; if they cannot be read it goes ahead with none reserved, and warns. See
[Shares of a batch](../rotator.md#shares-of-a-batch).
