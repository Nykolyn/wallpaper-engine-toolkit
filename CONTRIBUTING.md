# Contributing

**GitHub is the source of truth for this project.** The `main` branch is what
the project *is*; a change that only exists on someone's disk does not exist.
Every source change — code, documentation, a one-line fix — arrives through a
pull request. The manual release workflow may commit only the version and
changelog metadata it prepares.

## The loop

**Start every piece of work from the latest `main`** — reading the code to
understand a bug counts. A local `main` goes stale without saying so, and code
read from it may already have been rewritten upstream.

```
git switch main
git pull --ff-only                        # start from what is on GitHub
git switch -c short-branch-name           # never commit to main directly

# ...make the change...

.venv\Scripts\python.exe tests\test_whatever.py     # the tests it touches
git add -A
git commit -m "Say what changed and why"
git push -u origin short-branch-name
gh pr create --fill                       # or open it on github.com
```

Then merge the pull request on GitHub, and:

```
git switch main
git pull
git branch -d short-branch-name
```

### Why not commit straight to main

Because a pull request is a place to read the change before it becomes the
truth — including your own, a day later. It also gives every change a URL, which
is what makes "when did this break?" answerable.

## Branch names

Short, lowercase, hyphenated, and about the change rather than the file:

```
tracker-web-wallpaper-credit
fix-gallery-freeze
docs-rotator-reserve-check
```

## Commit messages

A summary line in the imperative, under about 70 characters, then a blank line
and as much prose as the change deserves.

**The body is for the decision, not the diff.** The diff already says what
changed; the message is where "why this and not the obvious thing" lives.

```
Credit web wallpapers from access times only

An .html wallpaper is read once by a browser process and never held
open, so the file-handle probe can never catch one. Two of them on a
208-item playlist meant the count stalled at 206 for ever and the
"time to rotate" cue never fired.

The ten-minute access-time sweep already credits them; it just was not
running often enough to matter on a short playlist.
```

## Before you open a pull request

1. **Run the tests the change touches.** They are plain scripts:

   ```
   .venv\Scripts\python.exe tests\test_tracker.py
   ```

   Run all of them for anything that is not obviously local:

   ```
   for %f in (tests\test_*.py) do .venv\Scripts\python.exe %f
   ```

   CI runs Python with `-u -X faulthandler` and reports each failed process's
   exit code. Use those flags locally when a GUI test ends without a traceback:
   they preserve its last printed check and enable Python's crash diagnostics.

2. **Check it still imports as a whole**, since nothing here is lazy-loaded at
   test time but plenty is at runtime:

   ```
   .venv\Scripts\python.exe run_app.py --selfcheck
   ```

3. **Update the documentation in the same pull request.** A behaviour change
   with stale docs is a half-finished change. The pages are in [`docs/`](docs/),
   which is also an Obsidian vault and the source of truth for requirements.
   A change that settles a choice adds or updates a note in
   [`docs/decisions/`](docs/decisions/README.md).

4. **Write the change up under `## [Unreleased]`** in CHANGELOG.md and leave
   the version alone — see [Versions](#versions). The pull request cannot go
   green without it.

## Versions

Releases are made by hand, so several merged changes ship together. A pull
request writes its change up under `## [Unreleased]` and does not touch the
version. The version lives in one place —
`__version__` in [`app/__init__.py`](app/__init__.py) — and follows
[Semantic Versioning](https://semver.org/):

| Raise | When the change… | Example |
|---|---|---|
| **patch** `1.0.0 → 1.0.1` | fixes something, or only touches docs, tests or the build | a freeze fixed, a doc page corrected |
| **minor** `1.0.1 → 1.1.0` | adds something you can see or use | a new tab, a new setting, a new flag |
| **major** `1.1.0 → 2.0.0` | breaks what was there | a setting that no longer carries over, `data/` in a shape an older build cannot read |

A manual run of **Release** on `main` prepares the next **patch** release from the
entries waiting under `[Unreleased]`. It raises the version, dates the notes,
updates the comparison links, and commits only `app/__init__.py` and
`CHANGELOG.md` as the release bot. All subsequent jobs use that exact commit.
For a minor or major release, prepare the version and notes in a pull request
first; the workflow reuses prepared metadata when `[Unreleased]` is empty.
The resulting changelog has the new release below an empty `## [Unreleased]`:

```
## [Unreleased]

## [1.0.1] - 2026-09-19

### Fixed

- **What a user would notice**, then why, in a sentence or two.
```

Use the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) headings —
Added, Changed, Deprecated, Removed, Fixed, Security — and update the link
references at the foot of the file (`[Unreleased]` compares from the new tag;
the new version gets a line of its own).

The **CI** workflow runs `tools/release.py check` on every pull request. One
that keeps the version fails when nothing is written up under `[Unreleased]`;
one that raises it fails when the version is lower than the last release on
`main`, when it has no dated section, or when entries are left under
`[Unreleased]`. Run the same check before pushing:

```
.venv\Scripts\python.exe tools\release.py check --base origin/main
```

Merging runs nothing. Whenever you want to ship the merged changes, run the
**Release** workflow by hand on `main` (Actions → Release → Run workflow, or
`gh workflow run release.yml --ref main`). No separate patch-release pull request
is needed. It prepares the release, runs the full tests, then builds and checks
the installer before tagging `vX.Y.Z` and publishing the notes and installer.
Manual runs on the same branch are serialized. If a run fails, start it again:
without new pending notes it keeps the prepared version, and a version already
published is left alone. A manual run on another branch checks the build without
preparing metadata or publishing a release. The version also shows
in the window title, in `run_app.py --version`, at the top of
`data/selfcheck.txt`, and on the built exe's Details tab.

**CI** runs the full Windows test suite and source selfcheck for pull requests.
**Release** calls the same checks before building the installer. A new
commit cancels the previous run for the same PR. The installer is built and
checked only on a manual **Release** workflow run; packaging failures therefore
block the release rather than the merge. To check
packaging before merging, run the workflow manually against the PR branch.
CI installs the versions in `requirements-ci.txt` using the existing pip cache;
update those pins when upgrading dependencies. Temporary installer artifacts
expire after one day; installers attached to GitHub releases remain available.

**Two pull requests open at once** both add to `[Unreleased]`; the second to
merge rebases and keeps both sets of entries.

## What must never be committed

`.gitignore` covers these, but they are worth knowing by name:

| Never | Why |
|---|---|
| `data/` | Your Steam API key (DPAPI-encrypted, still private), your authors database and its backups, your tracker history, 150 MB of cached thumbnails. |
| `dist/`, `build/`, `.venv/` | Build output and the virtualenv. |

**No credential, hostname or personal path belongs in source.** Folder
defaults are detected from Steam's own registry entry; and the live tests skip themselves
unless an environment variable names what to talk to. If a change needs a new
one of these, add an environment variable — do not type the value into a file.

## Style

The codebase has a voice, and matching it matters more than any rule:

- **Comments explain the decision, not the syntax.** If a piece of code is
  shaped oddly, the comment says which simpler version was tried and what it
  cost.
- **Numbers are measured, not estimated.** If you write a figure in a comment or
  a doc page, it came from a run you did.
- **Nothing writes without saying what it would write.** The database plans
  first; the reserve check confirms first; a rotation states the move first.
  Keep that.
- Four-space indent, `from __future__ import annotations`, type hints on
  anything public.
- Line endings are normalised by `.gitattributes` — LF everywhere except `.cmd`
  files. Do not fight it.

## Reporting a bug

Open an issue with:

- What you expected and what happened.
- The relevant lines from `data/tracker.log` (tray and autostart problems) or
  `data/selfcheck.txt` (anything that looks like a missing dependency).
- Whether you are on a source run or a build, and the Wallpaper Engine version
  if it is a Tracker issue — the countdown reads offsets that an update can
  move.

**Redact before pasting.** Those files carry real folder paths. They never carry
credentials, but they do describe your disk.
