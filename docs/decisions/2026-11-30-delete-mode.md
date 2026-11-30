---
date: 2026-11-30
status: accepted
source: "owner, in chat"
tags: [data, ui]
---

# Delete recycles by default; permanent is a setting

**Decision.** A wallpaper's **Delete** (Tracker, Rotator, Cleaner) sends its
folder to the Recycle Bin unless Settings → Deleting is set to **Delete
permanently** (`suite.json` `delete.permanent`, off by default); then the
folder is erased. A Workshop item is unsubscribed first either way. Moving a
wallpaper to the reserve still recycles its source, whatever the setting.

**Why.** The owner deletes for good and does not want the Recycle Bin to fill
with wallpapers; the Recycle Bin stays the default because a click in a long
table can land on the wrong row. This is an opt-in exception to
[No leftovers](2026-09-21-no-leftovers.md)'s "never a hard delete", for this
one action.

**Consequences.** The question before Delete and the toast after it say which
it is. The setting is read once per Delete (once for a Cleaner selection), so
the question and the work agree. A permanent delete that Windows stops half
way says that part of the folder may already be gone.
