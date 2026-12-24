---
date: 2026-12-24
status: accepted
source: "owner, in chat"
tags: [ui]
---

# The desktop widget's glass is plain and stands still; only the heart shows a favorite

**Decision.** The widget's glass is dark neutral smoke with a hairline rim, the same
for every wallpaper, and nothing in it moves while a wallpaper plays. Whether that is
a favorite is said by the heart alone: full, hollow, or a broken line while it is not
known. Only the heart is animated, once and for at most 400 ms, when it changes.

**Why.** The owner lived with [the moving light](2026-12-23-living-widget-glass.md)
for a day and found that it draws too much attention for something that is on the
desktop all day. The still wine glass that marked a favorite before that light was
added went too: "the colour need not change either, only the icon does".

**Consequences.** The exception to
[Keep Python off per-frame GUI paths](2026-09-18-python-off-gui-paths.md) is gone:
between two changes a widget runs no timer of its own and paints nothing.
`tests/test_widget_marks.py` holds that, and the contrast of words and hearts. See
[Widget](../widget.md).
