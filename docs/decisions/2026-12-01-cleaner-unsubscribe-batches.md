---
date: 2026-12-01
status: accepted
source: "measurement"
tags: [engine, steam]
---

# Cleaner unsubscribes 50 at a time, and asks again for what Steam kept

**Decision.** Within its one Steam session, Cleaner asks Steam to unsubscribe
from at most 50 wallpapers at a time, waits until Steam has dropped them (or
5 s pass without one dropped), then asks for the next 50. Whatever a batch
leaves subscribed is asked for once more before Cleaner reports it as failed.

**Why.** Steam keeps only about 100 unsubscription requests pending and
silently forgets the rest. Real runs that asked for the whole selection at once
dropped exactly 100: 100 of 204, then 100 of 156, and the other 56 were still
subscribed afterwards, so waiting longer could never help. Fifty leaves room
under that limit; Steam drops a batch in a few seconds, so batching costs
little.

**Consequences.** A selection of any size is unsubscribed in full when Steam
is working. When Steam stalls, a batch gives up after 5 s, and again after the
re-ask: about 10 s per batch, then the rest of the selection carries on.
Refines [Cleaner asks Steam once per selection](2026-11-26-cleaner-batch-steam-and-rename.md).
See [Cleaner](../cleaner.md).
