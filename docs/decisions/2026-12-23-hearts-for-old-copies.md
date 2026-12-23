---
date: 2026-12-23
status: accepted
source: "owner, in chat, on the favorites branch"
tags: [data, rotator]
---

# Copies made earlier of Steam favorites get their heart once

**Decision.** When Steam's list has been read whole and the reserve and
`myprojects` have been walked, every copy whose folder name, or the id in its
`project.json`, is in that list becomes a local favorite. The favorites file
records that this was done, so it never runs again.

**Why.** Copies made before there were hearts know nothing, so the batch's share
of favorites would have had almost none to draw. Running it again would bring
back hearts that were removed since.

**Consequences.** Afterwards a copy and its Workshop item are changed apart
(see [Favorites](../rotator.md#favorites)). The walk is the Rotator page's, so
the marks are made once that page has been open long enough to read the folders.
