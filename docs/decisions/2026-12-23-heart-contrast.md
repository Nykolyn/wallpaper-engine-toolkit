---
date: 2026-12-23
status: accepted
source: "review of the favorites mark, on the favorites branch"
tags: [ui]
---

# The favorite's heart keeps 3:1 on every ground, over the mock-up's exact tones

**Decision.** A heart, full or hollow, stands out 3:1 or better from the ground
it is painted on: a row or card at rest, under the pointer or selected, with
the pointer on the heart itself, at the lightest corner of a panel's glass. The
shapes, sizes and motion are the approved mock-up's; four tones are not:
`favorite` is `#FF92B8` (was `#FF86B0`, kept as `favorite.light` for the light
behind the name), `favorite.off` is `#98A1B3` (was `#8590A5`), the chip under
the pointer is dark (`surface.press`), and a card's light starts at 20 %, not 24.

**Why.** The heart is a control and says something, so WCAG's 3:1 for graphics
applies. With the mock-up's tones a light chip on a lit, hovered row left it
2.2:1, and a hovered card 2.9:1: it was weakest at the moment it is clicked.

**Consequences.** `tests/test_theme.py` computes every pair over the grounds
that are painted; a change of these tones or of the light has to pass it.
