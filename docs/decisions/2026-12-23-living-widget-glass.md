---
date: 2026-12-23
status: superseded
superseded_by: "[The glass is plain and stands still](2026-12-24-still-widget-glass.md)"
source: "owner, in chat; measured on the favorites branch"
tags: [ui]
---

# The desktop widget's glass is lit, and its light moves while the wallpaper plays

**Decision.** The widget's glass carries a gradient that says whether the
wallpaper is a favorite: coral through rose to plum if it is, teal-blue through
indigo to lilac if not, with a full or a hollow heart, so colour is never the only
sign. While the wallpaper plays and its timer is known the gradient travels the
way progress does (**Tide**, at the strength **Clear**): one loop in 14 s, two
monitors half a loop apart. Otherwise it eases to rest where it is.

This is the one exception to
[Keep Python off per-frame GUI paths](2026-09-18-python-off-gui-paths.md), which
stays accepted for everything else. Its terms:

- about 12 ticks a second, on one timer a widget;
- a tick moves and lays down pictures prepared beforehand, over the lenses or a
  favorite's row alone, and draws no text and no shape;
- nothing runs while nothing moves, while the widget is hidden, or with Windows'
  animations off, when the light stands still.

A change of favorite or wallpaper plays on the same timer, at 16 ms a frame, for
under half a second.

**Why.** The owner chose a living gradient that is seen but does not draw the eye.
The light lies under the lenses in the widget's own paint, so Python runs at each
tick whatever drives it, and painting the old widget whole each time took
2.2–3.7 ms. The older rule is
about paints that compete with busy threads in the window; the widget lives in the
tray's process, which has no pages and moves no folders.

**Cost.** Measured at 150 %, 2026-12-23. On a real desktop, one widget in a
process, the whole process in percent of one core:

| | light moving | animations off |
|---|---|---|
| Rectangles, Compact | 1.7 and 2.9 | 1.0 |
| Rings, Compact | 1.4 and 2.5 | 0.9 |
| Expanded, two rows, one a favorite | 2.5 | 1.3 |

Compact was measured in two rounds, the higher with four such processes running at
once. So a widget takes 1.4–2.9 % with the light moving and 0.9–1.3 % without; the
light itself costs roughly 0.5–1.9 %. Offscreen, a tick paints in 0.2–0.95 ms on
average (p95 for three favorites' rows: 1.04–1.16 ms), which leaves out handing
the picture to Windows.

**Consequences.** The budget is 1 ms a tick, painted offscreen; Expanded grows with
every favorite's row, and a fourth goes over it. `tests/test_widget_living.py`
holds the terms above. Another animation that needs Python per frame needs a note
of its own. See [Widget](../widget.md) and [Motion](../development.md#motion).
