---
date: 2026-12-28
status: accepted
source: "a bug the owner reported; measured on Qt 6.11 and 6.12"
tags: [ui]
---

# A number field without arrows is styled, never `NoButtons`

**Decision.** A `SpinBox` that should show no arrows gets the property `bare`, and the
stylesheet gives its buttons no width. Qt's `setButtonSymbols(NoButtons)` is not used.
What a control draws is checked on the Qt that releases are built with, the one pinned in
`requirements-ci.txt`, not only on the one in the local `.venv`.

**Why.** Under a stylesheet, Qt 6.12 leaves the digits of a `NoButtons` field one pixel
of room. The two fields of [Split of the batch](../rotator.md#shares-of-a-batch) looked
empty in 4.12.0, though they held their numbers. It went unseen until the release:
`requirements.txt` allows a range, the local `.venv` had 6.11, where the same field is
drawn well, and the tests asked for the value, not for what was on screen.

**Consequences.** `tests/test_batch_split.py` checks the room the digits have. A `.venv`
made earlier is not brought up to the pinned version by itself: install
`requirements-ci.txt` in one to see what a release will look like. See
[Development](../development.md#the-kit).
