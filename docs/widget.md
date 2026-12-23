# Widget

Open **Utilities > Widget** (Ctrl+7) and turn on **Show widgets**. The widget
starts the background tracker if needed and keeps working with the main
Toolkit window closed. Hiding widgets leaves the tracker counting. The tray
also offers **Show widgets / Hide widgets** and **Widget…** to open the controls.

**Compact** is the default view. Its default **Rectangles** design uses two
overlapping glass lenses. The rear shows the percentage of the playlist
viewed and the front the countdown to the next wallpaper. Both fill from left
to right with a tint as progress elapses, while the countdown decreases.

Choose **Rings** for a circular glass lens and numeric countdown. Its outer ring
shows time remaining until the next wallpaper; the inner ring shows the share
of the playlist still unseen. Both empty towards completion. Design and
compact/expanded view are separate choices.

Running, paused, unknown and finished follow the tray's states. `≈` marks an
estimate; an unavailable timer shows a dash. A paused timer freezes.
Paused is grey and a finished playlist's Rectangles are green. Compact keeps the state text in its tooltip and accessibility description;
Expanded also shows the state beside each monitor.

**Expanded** uses compact monitor rows: monitor and playlist names, countdown,
playlist progress, and the current wallpaper's name and file size. Size refers
to the actual wallpaper file in the playlist, not its folder. Missing file
information is marked as unknown. Names and sizes load on a worker and are cached for
the session; there are no previews.

Both designs share the rounded **Glass Panel** in expanded mode, with a status
dot beside each monitor and more room for the wallpaper title and size.

**The glass says whether the wallpaper is a favorite.** A favorite's is lit from
coral through rose to plum, with a rose rim and a full heart; any other
wallpaper's runs from teal-blue through indigo to lilac, with a hairline rim and
a hollow heart. While the favorites are not known yet, the rim and the heart are
broken lines, so no state depends on its colour. In Expanded a favorite's whole
row is lit and the heart stands before the wallpaper's name. While Steam saves a
change the widget says **Saving…**, and **Steam refused** with a "!" on the heart
when it did not hold: in place of the percentage, of the number left (Rings) or
of the file's size (Expanded). A local copy's change that could not be written
says **Not saved**.

**A click on the heart changes the favorite**, on release: in Steam for a Workshop
wallpaper, in the Toolkit's own file for any other folder, as on the
[Tracker page](tracker.md#favorites). A press that moves on drags the widget and
changes nothing; a locked widget still takes the click. A double-click on the heart
changes it once and does not switch the view. **Space** does the same for the
focused monitor (in Compact, for the widget), and so does **Add to favorites** /
**Remove from favorites**, third in the right-click menu. The tool tip and the
screen reader's text say whether it is a favorite; after a refusal they give the
reason, and the words stay for five seconds. While the favorite is not known the
heart takes no click and its tool tip says why: Steam's list has not been read, the
favorites cannot be read, or there is no wallpaper on the monitor.

A change made in the window shows here within about two seconds. While a widget is
shown, the tracker also reads Steam's list if nobody did for a day: it looks a minute
after it starts at the earliest, and then every hour. Without Steam the last list
stays, `data/tracker.log` has a line about it, and the tracker tries again later.

**The light moves while the wallpaper plays** and its timer is known: soft bands
of these colours travel the way progress does, left to right across the
Rectangles, clockwise around the Rings, and through a favorite's row in Expanded.
A loop takes 14 seconds, and two monitors are half a loop apart. When the
wallpaper pauses, the playlist finishes or the timer is lost, the light slows for
three seconds, stops where it is and dims; it goes on from there. A hidden widget
moves nothing. A wallpaper that becomes a favorite is lit from its heart outwards,
one that stops being a favorite cools at once, and the next wallpaper's glass
fades in. Only the widget whose heart was clicked plays that; another one showing
the same wallpaper, and a change made in the window, fades over quietly. With
Windows' **Animation effects** off the light stands still and every
change is immediate.

The glass is painted by the widget itself: smoke, light, rims and a soft shadow,
with smooth edges at any display scaling. Only the lenses, circle or panel are
drawn; everything around them is fully transparent and lets clicks through.
Windows cannot blur behind a shape like two overlapping lenses, so what little of
the desktop shows through the glass is not blurred. Words keep a contrast of at
least 4.5:1 and the heart 3:1 over any wallpaper, at every place of the light.
The widget does not take desktop screenshots.

Colours and material transparency are fixed across all profiles; old saved colour
and opacity values no longer affect rendering. Countdowns use bold proportional
numerals, and every word has a dark edge below it.

Choose a **single widget** or **one per monitor**. The single widget follows
the monitor selected for the tray by default; it can also be bound to a
specific monitor. In expanded mode it can show all monitors. Each per-monitor
widget stays bound to its own monitor and has independent visibility,
appearance and saved position. Turning off global visibility keeps those
individual preferences for the next time widgets are shown.

For each widget, choose a design, compact/expanded view, small/medium/large
compact size and a movement lock. Each monitor remembers its own choices. Reset restores
the default rectangle design, appearance and position while retaining its
monitor binding and visibility.

The window layer defaults to **On desktop**, behind ordinary application
windows. **Normal** behaves like a normal window; **Always on top** stays above
ordinary windows. These choices are independent for each widget.

**Expanded** rows carry two round buttons: ⏸ pauses every monitor (then ▶
plays them again) and ⏭ skips to the next wallpaper on that row's monitor.
**Compact** keeps them out of the way: they are the first two items of the
right-click menu. In Expanded the menu is for the row under the pointer or the
focused one, and with several rows **Next wallpaper** and the favorite item name its
monitor. See [Player controls](tracker.md#player-controls).

Right-click a widget for its controls, or open the same menu with the Menu key,
Shift+F10 or Enter. Double-click switches compact/expanded mode. Drag an unlocked
widget to move it, or use Alt+arrow keys. Positions are stored relative to a screen's available area;
Windows handles display scaling. Resolution or scaling changes keep the widget
reachable, and removing its screen returns it to an available one.

**Start with Windows** is independent of the tracker's existing startup
switch. It registers a per-user Run entry for `--widget-startup`, which
shows widgets only while **Show widgets** is enabled. When both switches are on,
the tracker also restores widgets itself, so simultaneous logon launches cannot
lose the widget if its separate startup request times out. Opening Toolkit also
restores enabled widgets. Hiding a per-monitor widget affects only that monitor;
hiding the single widget turns off global visibility.

From source, `python run_app.py --widget` shows widgets without opening
the main window. It shares the tray's existing tracker and timer; another
launch asks that process to show its widgets. Updating or uninstalling Toolkit
closes both together and removes this copy's widget startup entry.
