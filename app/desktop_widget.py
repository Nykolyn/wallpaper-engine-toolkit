"""Tray-shaped or circular desktop readings, owned by the tray.

Only existing readings and asynchronously supplied metadata are written here, on
the glass that `widget_glass` prepares and lights.
Qt owns native movement and DPI; positions use each screen's logical work area.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QElapsedTimer, QEvent, QPoint, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QActionGroup, QBrush, QColor, QFont, QFontMetricsF, QIcon, QKeySequence,
                          QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QShortcut)
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMenu,
                              QScrollArea, QStyle, QStyleOptionToolButton, QToolButton, QVBoxLayout, QWidget)

from . import animations, theme, tray_words as words, widget_glass as glass
from .engines.favorites import mark_key
from .tray_icon import FINISHED, PAUSED, RUNNING, UNKNOWN
from .tray_menu import icon_pixmap
from .widget_desktop import apply_layer
from .widget_options import profile, set_option

WIDTH, HEADER_HEIGHT, ROW_HEIGHT = 380, 44, 104
ROW_EDGE = 80           # the square of an expanded row's lenses
STATE_COLOUR = {RUNNING: "widget.inner", PAUSED: "text.lo", FINISHED: "ok", UNKNOWN: "warn"}
STATE_TEXT = {RUNNING: "Tracking", PAUSED: "Paused", FINISHED: "Finished", UNKNOWN: "Unknown"}
FAVORITE_TEXT = {True: "favorite", False: "not a favorite", None: "favorite not known yet"}
NO_WALLPAPER = "", "unknown", "No wallpaper on this monitor"
HEART_PLACE, ROW_HEART_PLACE = 24, 26       # what takes the pointer: at least, in Compact, and in Expanded
DISPLAY = ("Segoe UI Variable", "Segoe UI")


def normalized_position(area, size: QSize, point: QPoint) -> tuple[float, float]:
    return tuple(max(0.0, min(1.0, (position - origin) / max(1, extent - edge)))
                 for position, origin, extent, edge in
                 ((point.x(), area.x(), area.width(), size.width()),
                  (point.y(), area.y(), area.height(), size.height())))


def screen_position(area, size: QSize, x: float, y: float) -> QPoint:
    return QPoint(area.x() + round(max(0, area.width() - size.width()) * max(0.0, min(1.0, x))),
                  area.y() + round(max(0, area.height() - size.height()) * max(0.0, min(1.0, y))))


def countdown_text(countdown) -> str:
    left = countdown.remaining if countdown is not None else None
    if left is None:
        return "—:—"
    minutes, seconds = divmod(math.ceil(left), 60)
    return f"{'≈' if countdown.approximate else ''}{minutes}:{seconds:02d}"


def file_size(size) -> str:
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        return "size unknown"
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f}".rstrip("0").rstrip(".") + " " + unit
        value /= 1024


def _sans(px, weight=QFont.Normal):
    font = QFont()
    font.setFamilies(list(DISPLAY))
    font.setPointSizeF(theme.point_size(px))
    font.setWeight(weight)
    return font


def _numbers(px):
    """The design's bold countdown face; Segoe UI digits are already tabular."""
    return _sans(px, QFont.Bold)


def _text(painter, rect, value, token, colour="text.mid", alignment=Qt.AlignVCenter, shrink=False):
    font = theme.font(token) if isinstance(token, str) else QFont(token)
    if shrink:
        width = QFontMetricsF(font).horizontalAdvance(value)
        if width > rect.width():
            font.setPointSizeF(max(1, font.pointSizeF() * rect.width() / width))
            while font.pointSizeF() > 1 and QFontMetricsF(font).horizontalAdvance(value) > rect.width():
                font.setPointSizeF(max(1, font.pointSizeF() - .5))
    painter.setFont(font)
    value = QFontMetricsF(font).elidedText(value, Qt.ElideRight, rect.width())
    painter.setPen(theme.color("widget.text.edge"))
    painter.drawText(rect.translated(0, 1), alignment, value)
    painter.setPen(theme.color(colour) if isinstance(colour, str) else colour)
    painter.drawText(rect, alignment, value)


PLAYER_BUTTON, PLAYER_GAP, PLAYER_TOP = 26, 6, 35     # an expanded row's Pause and Next
_PLAYER_STYLE = ("QToolButton { border-radius: 13px; background: rgba(255,255,255,.08);"
                 " border: 1px solid rgba(255,255,255,.32); }"
                 " QToolButton:hover { background: rgba(255,255,255,.16); }")


class _PlayerButton(QToolButton):
    """A button drawn once for each of its looks: the light under it moves 12 times
    a second, and a styled button is dear to draw."""

    _face = _made_for = None

    def paintEvent(self, event):  # noqa: N802
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        made_for = option.state, option.icon.cacheKey(), self.devicePixelRatioF()
        if made_for != self._made_for:
            self._made_for, self._face = made_for, QPixmap(self.size() * made_for[2])
            self._face.setDevicePixelRatio(made_for[2])
            self._face.fill(Qt.transparent)
            painter = QPainter(self._face)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)       # as Qt does on a widget at 150 %
            self.style().drawComplexControl(QStyle.CC_ToolButton, option, painter, self)
            painter.end()
        QPainter(self).drawPixmap(0, 0, self._face)


class _Heart(QWidget):
    """The place around a row's heart that takes the pointer; the row paints both."""

    def enterEvent(self, event):  # noqa: N802
        # Qt keeps tool tips to the active window, which a widget on the desktop rarely is.
        self.window().setAttribute(Qt.WA_AlwaysShowToolTips)
        self.update()

    def leaveEvent(self, event):  # noqa: N802
        self.window().setAttribute(Qt.WA_AlwaysShowToolTips, False)
        self.update()


class MonitorRow(QWidget):
    """A dual countdown: remaining wallpaper time and remaining playlist items."""

    player_clicked = Signal(str, str)       # "pause" | "play" | "next", this row's monitor

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.paused, self.running = False, True
        self.pause_button = self._player_button(
            lambda: self.player_clicked.emit("play" if self.paused else "pause", self.monitor))
        self.next_button = self._player_button(lambda: self.player_clicked.emit("next", self.monitor))
        self.progress = self.countdown = None
        self.monitor = self.wallpaper_title = ""
        self.state, self.fraction, self.playlist_fraction = UNKNOWN, None, None
        self.timer_text, self.remaining, self.size_text = "—:—", None, "size unknown"
        self.compact = True
        self.options = {}
        self.favorite, self.wallpaper, self.folder = "unknown", None, ""
        self.asked = False                  # the next change was asked for on this row's heart
        self.heart = _Heart(self)
        self.living, self.loop_start = glass.Living(), 0.0
        self._change = None
        self.forget()

    def _player_button(self, callback):
        button = _PlayerButton(self)
        button.setFixedSize(PLAYER_BUTTON, PLAYER_BUTTON)
        button.setStyleSheet(_PLAYER_STYLE)
        button.clicked.connect(callback)
        button.hide()
        return button

    def _render_player(self):
        dpr = self.devicePixelRatioF()
        colour = theme.color("text.hi")
        words_ = "Play all monitors" if self.paused else "Pause all monitors"
        for button, icon, name in ((self.pause_button, "play" if self.paused else "pause", words_),
                                   (self.next_button, "next", f"Next wallpaper on {self.monitor}")):
            button.setIcon(QIcon(icon_pixmap(icon, colour, 13, dpr)))
            button.setToolTip(name)
            button.setAccessibleName(name)
            button.setVisible(not self.compact)
            button.setEnabled(self.running)
        self._place_player()

    def _place_player(self):
        right = self.width() - 16
        self.next_button.move(right - PLAYER_BUTTON, PLAYER_TOP)
        self.pause_button.move(right - 2 * PLAYER_BUTTON - PLAYER_GAP, PLAYER_TOP)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._place_player()
        self._place_heart()

    @property
    def known(self) -> bool:
        """Whether there is a favorite to change."""
        return glass.is_lit(self.favorite) is not None

    def _heart_place(self):
        """The heart's middle, its size, and the size of the place around it."""
        if not self.compact:
            return glass.ROW_HEART, glass.ROW_GLYPH, ROW_HEART_PLACE
        edge = min(self.width(), self.height())
        return (glass.heart_at(self.options.get("design", "rectangles"), edge), edge * glass.GLYPH,
                max(HEART_PLACE, round(edge * .2)))

    def _place_heart(self):
        centre, _side, place = self._heart_place()
        self.heart.setGeometry(QRect(round(centre.x() - place / 2), round(centre.y() - place / 2), place, place))

    def _render_heart(self, note):
        self._place_heart()
        change = "Remove from favorites" if glass.is_lit(self.favorite) else "Add to favorites"
        refused = self.favorite.startswith("refused") and note
        self.heart.setToolTip(f"{note}. Click to try again" if refused else change if self.known else note)
        if self.known:
            self.heart.setCursor(Qt.PointingHandCursor)
        else:
            self.heart.unsetCursor()

    def render(self, monitor, progress, countdown, error="", *, metadata=None, options=None, compact=True,
               paused=False, running=True, folder="", favorite="unknown", note=""):
        """One reading. `favorite` is the state of the wallpaper's `folder` in the favorites
        service, and `note` why it is not known, or was not changed."""
        wallpaper = getattr(progress, "current", None)
        self._start_change(favorite, wallpaper)
        self.favorite, self.wallpaper, self.folder = favorite, wallpaper, folder
        self.monitor, self.progress, self.countdown = monitor, progress, countdown
        self.paused, self.running = paused, running
        self.options, self.compact = options or {}, compact
        self.state, _fill = words.icon_state(progress, countdown)
        self.fraction = countdown.fraction if countdown is not None and progress is not None else None
        self.timer_text = countdown_text(countdown) if progress is not None else "—:—"
        self.remaining = max(progress.total - progress.seen, 0) if progress is not None else None
        self.playlist_fraction = self.remaining / progress.total if progress is not None and progress.total else None
        playlist = progress.playlist if progress is not None else "No playlist"
        item = metadata or {}
        self.wallpaper_title = item.get("title") or getattr(progress, "current_title", "") or "Wallpaper unknown"
        self.size_text = file_size(item.get("size"))
        status = words.header_line(self.state, progress, error)
        timing = countdown.describe() if countdown is not None and progress is not None else "Timer unknown"
        remaining = f"{words.count(self.remaining)} of {words.count(progress.total)} wallpapers left" if progress else "Playlist unknown"
        liked = FAVORITE_TEXT[glass.is_lit(favorite)]
        self.setAccessibleName(f"{monitor} · {playlist} · {liked}")
        liked += f" · {note}" if note else ""
        self.setAccessibleDescription(f"{status} · {timing} · {remaining} · {self.wallpaper_title} · {self.size_text} · {liked}")
        diagram = ("Rear rectangle: playlist progress · front rectangle: wallpaper elapsed"
                   if self.options.get("design", "rectangles") == "rectangles"
                   else "Outer ring: time left · inner ring: playlist left")
        self.setToolTip(f"{monitor}\n{playlist}\n{status}\n{timing}\n{remaining}\n"
                        f"{self.wallpaper_title} · {self.size_text} · {liked}\n{diagram}\n"
                        "Right-click for options · double-click to change view")
        self.setFixedHeight(self.options.get("size", 144) if compact else ROW_HEIGHT)
        self._render_player()
        self._render_heart(note)
        if not (animations.ENABLED and self.isVisible()):
            self.settle()
        if not animations.ENABLED:
            self.living.phase = glass.STILL
        self.update()

    # -- the glass, its light and what is written on it

    @property
    def playing(self) -> bool:
        return self.state == RUNNING

    @property
    def moving(self) -> bool:
        return self.playing or self.living.strength > 0 or self._change is not None

    @property
    def changing(self) -> bool:
        return self._change is not None

    def advance(self, ms) -> None:
        """`ms` later: only what moved is painted again."""
        if not self.moving:
            return
        self.living.advance(ms, self.playing)
        if self._change is not None:
            self._change.ms += ms
            if self._change.over:
                self._change = None
            self.update()
        elif self._glass is not None:
            self.update(self._glass.area)

    def settle(self):
        """There at once: nobody sees it get there."""
        self._change = None
        self.living.settle(self.playing)

    def forget(self):
        """Prepare the pictures again at the next paint."""
        self._glass = self._ink = self._written = None

    def _start_change(self, favorite, wallpaper):
        """What a new favorite or wallpaper looks like on its way in."""
        was, now = glass.is_lit(self.favorite), glass.is_lit(favorite)
        if wallpaper == self.wallpaper and was == now:
            return
        asked, self.asked = self.asked, False
        if wallpaper != self.wallpaper or None in (was, now) or not asked:
            kind = "quiet"
        else:
            kind = "refused" if favorite.startswith("refused") else "add" if now else "remove"
        if self._glass is None or not (animations.ENABLED and self.isVisible()):
            self._change = None
            return
        running = self._change
        if running is None:
            self._change = glass.Change(kind, self._glass.still(self.living), bool(was))
        else:
            self._change = glass.Change(kind, running.picture(self._glass, self.living), bool(was),
                                        running.heart(bool(self._glass.look.lit)))

    def _prepare(self):
        """The pictures for this reading, where the last ones no longer say it."""
        dpr = self.devicePixelRatioF()
        rectangles = self.options.get("design", "rectangles") == "rectangles"
        if rectangles:
            seen = self.progress.seen / self.progress.total if self.progress is not None and self.progress.total else None
            shares = seen, words.icon_state(self.progress, self.countdown)[1]
        else:
            shares = self.fraction, self.playlist_fraction
        look = glass.Look("rectangles" if rectangles else "rings",
                          min(self.width(), self.height()) if self.compact else ROW_EDGE,
                          glass.is_lit(self.favorite), self.state, shares,
                          None if self.compact else (self.width(), self.height()))
        if self._glass is None or (self._glass.look, self._glass.dpr) != (look, dpr):
            self._glass = glass.Glass(look, dpr)
        if self._change is not None and self._change.before.size() != self._pixels(dpr):
            self._change = None             # the widget took another shape meanwhile
        written = (look, dpr, self.monitor, self.timer_text, self.remaining, self.progress and self.progress.percent,
                   self.progress and self.progress.playlist, self.wallpaper_title, self.size_text, self.favorite,
                   self.y() > 0, self.hasFocus(), self.changing, self.heart.underMouse())
        if written != self._written:
            self._ink, self._written = QPixmap(self._pixels(dpr)), written
            self._ink.setDevicePixelRatio(dpr)
            self._ink.fill(Qt.transparent)
            painter = QPainter(self._ink)
            painter.setRenderHint(QPainter.Antialiasing)
            self._write(painter, look)
            if not self.changing:
                self._paint_heart(painter)
            painter.end()

    def _pixels(self, dpr) -> QSize:
        return QSize(math.ceil(self.width() * dpr), math.ceil(self.height() * dpr))

    def _paint_heart(self, painter):
        centre, side, place = self._heart_place()
        if self.known and self.heart.underMouse():
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(theme.color("widget.heart.over"))
            painter.drawEllipse(centre, place / 2, place / 2)
        glass.paint_heart(painter, centre, side, self.favorite, self.devicePixelRatioF(), self._change)

    def paintEvent(self, event):  # noqa: N802
        self._prepare()
        painter = QPainter(self)
        if self._change is None:
            self._glass.paint(painter, self.living)
        else:
            painter.drawPixmap(0, 0, self._change.picture(self._glass, self.living))
        painter.drawPixmap(0, 0, self._ink)
        if self._change is not None:
            self._paint_heart(painter)

    def _write(self, painter, look):
        """Everything over the glass that is not the heart."""
        # For as long as Steam is slow, or has just refused, that takes the place of the lesser number.
        word = "Saving…" if self.favorite.startswith("saving") else ""
        if self.favorite.startswith("refused"):
            word = "Not saved" if self.folder and mark_key(self.folder)[0] == "local" else "Steam refused"
        painter.save()
        if not self.compact:
            painter.translate(glass.ROW_LENS)
        if look.design == "rectangles":
            self._write_rectangles(painter, look.edge, word if self.compact else "")
        else:
            self._write_rings(painter, look.edge, word if self.compact else "")
        painter.restore()
        if not self.compact:
            self._write_row(painter, look, word)
        if self.hasFocus():
            self._paint_focus(painter, look)

    def _write_rectangles(self, painter, edge, word):
        back, front = glass.lenses(edge)
        unit = back.width()
        size = max(10.0, unit * .17)
        if word:
            lines = word.split()
            for n, line in enumerate(lines):
                middle = back.top() + unit * (.28 + .18 * (n - (len(lines) - 1) / 2))
                _text(painter, QRectF(back.left() + unit * .06, middle - unit * .15, unit * .88, unit * .3), line,
                      _sans(size * .95, QFont.DemiBold), "text.hi", Qt.AlignCenter, True)
        else:
            known = self.progress is not None and self.progress.total
            _text(painter, QRectF(back.left() + unit * .08, back.top() + unit * .17, unit * .68, unit * .24),
                  f"{self.progress.percent}%" if known else "—%", _sans(size), "text.hi", Qt.AlignCenter, True)
        _text(painter, QRectF(front.left() + front.width() * .06, front.top() + front.height() * .28,
                              front.width() * .88, front.height() * .5),
              self.timer_text, _numbers(front.height() * .34), QColor(Qt.white), Qt.AlignCenter, True)

    def _write_rings(self, painter, edge, word):
        lens = glass.disc(edge)
        d = lens.width()

        def line(middle, height, value, font, colour="text.hi"):
            _text(painter, QRectF(lens.left() + d * .16, lens.top() + d * (middle - height / 2), d * .68, d * height),
                  value, font, colour, Qt.AlignCenter, True)

        count = word or (f"{words.count(self.remaining)} left" if self.remaining is not None else "— left")
        if self.compact:
            line(.245, .16, self.monitor, _sans(max(9.0, d * .085), QFont.DemiBold))
        line(.44 if self.compact else .43, .28, self.timer_text, _numbers(d * .19), QColor(Qt.white))
        line(.605 if self.compact else .65, .16, count, _sans(max(9.0, d * .072)))

    def _write_row(self, painter, look, word):
        start, right = 106, self.width() - 16
        small = "widget.row.note" if look.lit else "text.mid"
        _text(painter, QRectF(start, 11, max(0, right - 76 - start), 22), self.monitor, "type.h3", "text.hi")
        state_width = QFontMetricsF(theme.font("type.caption")).horizontalAdvance(STATE_TEXT[self.state])
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color(STATE_COLOUR[self.state]))
        painter.drawEllipse(QRectF(right - state_width - 9, 21, 4, 4))
        _text(painter, QRectF(right - 56, 12, 56, 20), STATE_TEXT[self.state],
              "type.caption", small, Qt.AlignRight | Qt.AlignVCenter)
        player = 2 * PLAYER_BUTTON + PLAYER_GAP + 9
        _text(painter, QRectF(start, 38, max(0, right - player - start), 20),
              self.progress.playlist if self.progress else "No playlist", "type.bodySm", "text.body")
        size = word or self.size_text
        size_width = QFontMetricsF(theme.font("type.caption")).horizontalAdvance(size)
        title = glass.ROW_HEART.x() + 17
        _text(painter, QRectF(title, 67, max(0, right - size_width - 9 - title), 20),
              self.wallpaper_title, "type.bodySm", "favorite.name" if look.lit else "text.mid")
        _text(painter, QRectF(right - size_width, 67, size_width, 20),
              size, "type.caption", "text.hi" if word else small, Qt.AlignRight | Qt.AlignVCenter)
        if self.y() > 0:
            divider = QLinearGradient(16, 0, right, 0)
            divider.setColorAt(0, QColor(255, 255, 255, 0))
            divider.setColorAt(.5, theme.color("border.control"))
            divider.setColorAt(1, QColor(255, 255, 255, 0))
            painter.fillRect(QRectF(16, 0, right - 16, 1), QBrush(divider))

    def _paint_focus(self, painter, look):
        """The ring follows the glass, so focus never draws a box on the desktop,
        on a dark line of its own: blue alone is lost on a red wallpaper."""
        everywhere = QPainterPath()
        everywhere.addRect(QRectF(self.rect()))
        if look.row:
            left, top = glass.ROW_INSET
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()).adjusted(left, top, -left, -top), glass.ROW_RADIUS, glass.ROW_RADIUS)
            widths = (("widget.focus.edge", 4.5), ("accent", 2))
        else:
            path = glass.lens_path(look.design, look.edge, -1)
            widths = (("widget.focus.edge", 6.5), ("accent", 4))
        painter.save()                          # the heart is drawn after it, inside
        if not look.row:
            painter.setClipPath(everywhere.subtracted(path))
        for colour, width in widths:
            painter.strokePath(path, QPen(theme.color(colour), width))
        painter.restore()


class DesktopWidget(QWidget):
    settings_requested = Signal()
    visibility_changed = Signal(bool)
    player_requested = Signal(str, str)     # "pause" | "play" | "next", the monitor
    favorite_requested = Signal(str)        # the folder whose favorite is to change

    def __init__(self, settings, parent=None, *, profile_key="default", screen=None):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint)
        self.settings, self.profile_key, self.initial_screen = settings, profile_key, screen
        self.mode, self.options = "compact", {}
        self.rows = []
        self.paused = False                 # a pause sent from the Toolkit; the tray sets it
        self.running = True                 # Wallpaper Engine is; the tray sets it
        self._readings = ([], {}, None, "", (), {}, {})
        self._asked = {}                    # the monitor whose heart was last clicked, by folder
        self._pressed = None                # where a heart was pressed, and its folder
        self._layout_key = None
        self._placing, self._restored, self._offset = True, False, None
        self.setWindowTitle("Wallpaper widget")
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.StrongFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.header = QWidget(self)
        self.header.setFixedHeight(HEADER_HEIGHT)
        self.header.installEventFilter(self)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(16, 4, 11, 2)
        header_layout.setSpacing(4)
        title = QLabel("Playlists")
        title.setFont(theme.font("type.labelStrong"))
        title.setAttribute(Qt.WA_TransparentForMouseEvents)
        header_layout.addWidget(title)
        header_layout.addStretch()
        self.mode_button = self._button("Compact", "Compact view", self._toggle_mode)
        header_layout.addWidget(self.mode_button)
        header_layout.addWidget(self._button("", "Widget options", self.show_options, "settings"))
        header_layout.addWidget(self._button("", "Hide widget", self.request_hide, "close"))
        layout.addWidget(self.header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.content = QWidget()
        self.row_layout = QVBoxLayout(self.content)
        self.row_layout.setContentsMargins(0, 0, 0, 0)
        self.row_layout.setSpacing(0)
        self.scroll.setWidget(self.content)
        self.scroll.viewport().setAutoFillBackground(False)
        self.content.setAutoFillBackground(False)
        layout.addWidget(self.scroll)
        self._position_timer = QTimer(self)
        self._position_timer.setSingleShot(True)
        self._position_timer.timeout.connect(self._settle_position)
        for shortcut, callback in (("Alt+F4", self.request_hide), ("Shift+F10", self.show_options),
                                   ("Menu", self.show_options), ("Return", self.show_options),
                                   ("F2", self.settings_requested.emit), ("Ctrl+M", self._toggle_mode),
                                   ("Ctrl+L", lambda: self._set_option("locked", not self.options["locked"]))):
            QShortcut(QKeySequence(shortcut), self, activated=callback)
        for key, dx, dy in (("Left", -10, 0), ("Right", 10, 0), ("Up", 0, -10), ("Down", 0, 10)):
            QShortcut(QKeySequence(f"Alt+{key}"), self, activated=lambda x=dx, y=dy: self._nudge(x, y))
        # One timer for every row's light, and none while no light moves or none is seen.
        self._light, self._light_clock = QTimer(self), QElapsedTimer()
        self._light.timeout.connect(lambda: self._advance(self._light_clock.restart()))
        self._panel = None
        app = QApplication.instance()
        app.screenAdded.connect(self._screen_added)
        app.screenRemoved.connect(self._screens_changed)
        for screen in app.screens():
            self._watch_screen(screen)
        self.sync_settings()
        self._placing = False

    def _advance(self, ms):
        for row in self.rows:
            row.advance(ms)
        self._sync_light()

    def _sync_light(self):
        if not (animations.ENABLED and self.isVisible() and any(row.moving for row in self.rows)):
            self._light.stop()
            return
        pace = animations.LoopDriver.FRAME if any(row.changing for row in self.rows) else animations.TIDE_TICK
        if not self._light.isActive() or self._light.interval() != pace:
            self._light_clock.start()           # a change does not count the slow tick it began in
            self._light.start(pace)

    def _button(self, text, description, callback, icon=""):
        button = QToolButton(self.header)
        button.setText(text)
        button.setFont(theme.font("type.bodySm"))
        button.setToolTip(description)
        button.setAccessibleName(description)
        button.setAutoRaise(True)
        button.setFixedSize(65 if text else 28, 28)
        if icon:
            button.setIcon(QIcon(icon_pixmap(icon, theme.color("text.mid"), 16, self.devicePixelRatioF())))
        button.clicked.connect(callback)
        return button

    def sync_settings(self):
        self.settings.reload_if_changed()
        previous = self.options
        self.options = profile(self.settings, self.profile_key)
        self.mode = self.options["mode"]
        self.header.setVisible(self.mode == "expanded")
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff if self.mode == "compact" else Qt.ScrollBarAsNeeded)
        self.setWindowOpacity(1)
        self.setCursor(Qt.ArrowCursor if self.options["locked"] else Qt.SizeAllCursor)
        self.render(*self._readings)
        if self.isVisible() and previous.get("position") != self.options.get("position"):
            self._restore_position()
        if self.isVisible() and previous.get("layer") != self.options["layer"]:
            apply_layer(self, self.options["layer"])

    def _set_option(self, name, value):
        set_option(self.settings, self.profile_key, name, value)
        self.sync_settings()

    def _toggle_mode(self):
        self._set_option("mode", "compact" if self.mode == "expanded" else "expanded")

    def render(self, results, countdowns, primary, error="", monitors=(), metadata=None, favorites=None):
        """`favorites`: for each monitor its wallpaper's folder, that one's state, and
        why it is not known or was not changed."""
        results = list(results)
        self._readings = (results, countdowns, primary, error, tuple(monitors), metadata or {}, favorites or {})
        readings = {progress.monitor: progress for progress in results}
        binding = self.options.get("monitor", "tray")
        if binding != "tray":
            names = [binding]
        elif self.mode == "expanded":
            names = list(dict.fromkeys((*monitors, *readings))) or ["Monitor"]
        else:
            names = [primary.monitor if primary is not None else self.settings.get("tracker", "primary", None) or "Monitor"]
        if len(self.rows) != len(names):
            for row in self.rows:
                self.row_layout.removeWidget(row)
                row.hide()
                row.deleteLater()
            self.setAttribute(Qt.WA_AlwaysShowToolTips, False)      # a heart that goes gets no leaveEvent
            self.rows = [MonitorRow(self.content) for _ in names]
            for row in self.rows:
                row.installEventFilter(self)
                row.heart.installEventFilter(self)
                row.player_clicked.connect(self.player_requested.emit)
                self.row_layout.addWidget(row)
        known = list(dict.fromkeys((*monitors, *readings)))
        for row, name in zip(self.rows, names):
            # Two monitors are half a loop apart, in one widget or in one each.
            start = known.index(name) % 2 / 2 if name in known else 0.0
            row.living.phase, row.loop_start = (row.living.phase + start - row.loop_start) % 1, start
            progress = readings.get(name)
            current = getattr(progress, "current", None)
            item = (metadata or {}).get(current, {})
            folder, favorite, note = (favorites or {}).get(name, NO_WALLPAPER)
            row.render(name, progress, countdowns.get(name), error, metadata=item,
                       options=self.options, compact=self.mode == "compact", paused=self.paused,
                       running=self.running, folder=folder, favorite=favorite, note=note)
        layout_key = (self.mode, self.options["size"], len(names))
        if layout_key != self._layout_key:
            self._fit_window()
            self._layout_key = layout_key
        self.setAccessibleName(self.rows[0].accessibleName() if self.mode == "compact" else "Wallpaper playlists")
        self.setAccessibleDescription(self.rows[0].accessibleDescription())
        self.setToolTip(self.rows[0].toolTip())
        self._sync_light()
        self.update()

    def _ask_favorite(self, folder, monitor):
        self._asked[folder] = monitor
        self.favorite_requested.emit(folder)

    def play_favorite(self, folder):
        """The change asked for here is about to show, or to go back: the row whose
        heart was clicked plays it, any other showing that wallpaper follows quietly."""
        for row in self.rows:
            row.asked = row.folder == folder and row.monitor == self._asked.get(folder)

    def _focused_row(self):
        return next((row for row in self.rows if row.hasFocus()), None)

    def keyPressEvent(self, event):  # noqa: N802
        row = self._focused_row() or (self.rows[0] if self.mode == "compact" else None)
        if event.key() != Qt.Key_Space or row is None:
            super().keyPressEvent(event)
        elif row.known and not event.isAutoRepeat():
            self._ask_favorite(row.folder, row.monitor)

    def build_menu(self, row=None):
        """`row`: the one it is for, or else the one in focus, or the first."""
        menu = QMenu(self)
        row = row or self._focused_row() or self.rows[0]

        def choices(label, key, values):
            submenu = menu.addMenu(label)
            group = QActionGroup(submenu)
            group.setExclusive(True)
            for title, value in values:
                action = submenu.addAction(title)
                action.setData((key, value))
                action.setCheckable(True)
                action.setChecked(self.options[key] == value)
                action.triggered.connect(lambda _checked=False, k=key, v=value: self._set_option(k, v))
                group.addAction(action)

        monitor, folder, liked = row.monitor, row.folder, glass.is_lit(row.favorite)
        whose = f" · {monitor}" if len(self.rows) > 1 else ""
        pause = menu.addAction("Play all monitors" if self.paused else "Pause all monitors",
                               lambda: self.player_requested.emit("play" if self.paused else "pause", monitor))
        skip = menu.addAction("Next wallpaper" + whose, lambda: self.player_requested.emit("next", monitor))
        for action in (pause, skip):
            action.setEnabled(self.running)

        def change():
            # The mark may have changed under the open menu: asking then does the opposite of its words.
            if any(folder == at and glass.is_lit(state) is liked for at, state, _note in self._readings[6].values()):
                self._ask_favorite(folder, monitor)

        favorite = menu.addAction(("Remove from favorites" if liked else "Add to favorites") + whose, change)
        favorite.setEnabled(row.known)
        menu.addSeparator()
        choices("View", "mode", (("Compact", "compact"), ("Expanded", "expanded")))
        choices("Design", "design", (("Rectangles", "rectangles"), ("Rings", "rings")))
        monitors = dict.fromkeys((*self._readings[4], *(p.monitor for p in self._readings[0])))
        if self.profile_key == "default":
            choices("Monitor", "monitor", (("Selected tray monitor", "tray"), *((name, name) for name in monitors)))
        else:
            menu.addAction(f"Monitor: {self.profile_key}").setEnabled(False)
        choices("Layer", "layer", (("On desktop", "desktop"), ("Normal", "normal"), ("Always on top", "top")))
        choices("Size", "size", (("Small · 112 px", 112), ("Medium · 144 px", 144), ("Large · 176 px", 176)))
        menu.addSeparator()
        lock = menu.addAction("Lock position")
        lock.setCheckable(True)
        lock.setChecked(self.options["locked"])
        lock.setShortcut(QKeySequence("Ctrl+L"))
        lock.triggered.connect(lambda checked: self._set_option("locked", checked))
        menu.addAction("Move: Alt + arrow keys").setEnabled(False)
        menu.addAction("Reset position", self.reset_position)
        menu.addSeparator()
        settings = menu.addAction("Widget settings", self.settings_requested.emit)
        settings.setShortcut(QKeySequence("F2"))
        menu.addAction("Hide widget", self.request_hide)
        return menu

    def show_options(self, position=None, row=None):
        self._pressed = None
        self._menu = self.build_menu(row)
        self._menu.aboutToHide.connect(self._menu.deleteLater)
        self._menu.popup(position if isinstance(position, QPoint) else self.mapToGlobal(self.rect().center()))

    def contextMenuEvent(self, event):  # noqa: N802
        self.show_options(event.globalPos(), next((row for row in self.rows if row.visibleRegion().contains(
            row.mapFromGlobal(event.globalPos()))), None))
        event.accept()

    def _heart_event(self, heart, event) -> bool:
        """A press on a heart is a click or a drag, whichever comes first."""
        kind, row = event.type(), heart.parent()
        if kind == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton:
            self._pressed = None            # the second click of two: it changes nothing back
            return True
        if kind == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            self._pressed = event.globalPosition().toPoint(), row.folder
            return True
        if self._pressed is None:           # let go after no click and no move: no place to save
            return kind == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton and self._offset is None
        start, folder = self._pressed
        if kind == QEvent.MouseMove and event.buttons() & Qt.LeftButton:
            far = (event.globalPosition().toPoint() - start).manhattanLength() >= QApplication.startDragDistance()
            if far and not self.options["locked"]:
                self._pressed = None
                self._start_move(event)
            return True
        if kind == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            self._pressed = None
            if row.known and row.folder == folder and heart.rect().contains(event.position().toPoint()):
                self._ask_favorite(folder, row.monitor)
            return True
        return False

    def eventFilter(self, watched, event):  # noqa: N802
        if isinstance(watched, _Heart) and self._heart_event(watched, event):
            return True
        if event.type() == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton:
            self._toggle_mode()
            return True
        if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            return self._start_move(event)
        if event.type() == QEvent.MouseMove and self._offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._offset)
            return True
        if event.type() == QEvent.MouseButtonRelease:
            self._offset = None
            self._position_timer.start(150)
        return super().eventFilter(watched, event)

    def _start_move(self, event):
        if self.options["locked"]:
            return False
        handle = self.windowHandle()
        if handle is None or not handle.startSystemMove():
            self._offset = event.globalPosition().toPoint() - self.pos()
        return True

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._start_move(event)

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._toggle_mode()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._offset)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._offset = None
        self._position_timer.start(150)

    def _nudge(self, dx, dy):
        if not self.options["locked"]:
            self.move(self.pos() + QPoint(dx, dy))
            self._settle_position()

    def _watch_screen(self, screen):
        for signal in (screen.availableGeometryChanged, screen.geometryChanged, screen.logicalDotsPerInchChanged):
            signal.connect(self._screens_changed)

    def _screen_added(self, screen):
        self._watch_screen(screen)
        self._screens_changed()

    def _screens_changed(self, *_args):
        QTimer.singleShot(0, self._restore_position)

    def _screen(self):
        app = QApplication.instance()
        return app.screenAt(self.geometry().center()) or self.screen() or app.primaryScreen()

    def _fit_window(self, screen=None, relative=None):
        screen = screen or self._screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        relative = relative or normalized_position(area, self.size(), self.pos())
        self._placing = True
        # Drop the expanded header's minimum width before resizing back to a circle.
        self.layout().activate()
        if self.mode == "compact":
            edge = min(self.options["size"], area.width(), area.height())
            self.resize(edge, edge)
            for row in self.rows:
                row.setFixedHeight(edge)
        else:
            self.resize(min(WIDTH, area.width()), min(HEADER_HEIGHT + ROW_HEIGHT * max(1, len(self.rows)), area.height()))
        self.move(screen_position(area, self.size(), *relative))
        self._placing = False

    def _restore_position(self):
        saved = self.options.get("position", {})
        saved = saved if isinstance(saved, dict) else {}
        app = QApplication.instance()
        screens = app.screens()
        fallback = self.initial_screen if self.initial_screen in screens else app.primaryScreen()
        screen = next((screen for screen in screens if screen.name() == saved.get("screen")), fallback)
        coordinates = []
        for key, default in (("x", .95), ("y", .1)):
            value = saved.get(key, default)
            coordinates.append(value if isinstance(value, (int, float)) and math.isfinite(value) else default)
        self._fit_window(screen, tuple(coordinates))
        self._restored = True

    def reset_position(self):
        screen = self.initial_screen if self.initial_screen in QApplication.screens() else self._screen()
        if screen is None:
            return
        self._set_option("position", {"screen": screen.name(), "x": .95, "y": .1})
        self._restore_position()

    def _settle_position(self):
        if QApplication.mouseButtons() & Qt.LeftButton:
            self._position_timer.start(150)
            return
        self._fit_window()
        self.save_position()

    def save_position(self):
        if not self._restored:
            return
        screen = self._screen()
        if screen is None:
            return
        x, y = normalized_position(screen.availableGeometry(), self.size(), self.pos())
        position = {"screen": screen.name(), "x": x, "y": y}
        set_option(self.settings, self.profile_key, "position", position)
        self.options["position"] = position

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._sync_light()
        if not self._restored:
            self._restore_position()
            self.windowHandle().screenChanged.connect(lambda _screen: self._position_timer.start(150))
        QTimer.singleShot(0, lambda: apply_layer(self, self.options["layer"]) if self.isVisible() else None)

    def hideEvent(self, event):  # noqa: N802
        super().hideEvent(event)
        self._pressed = None
        self._light.stop()
        for row in self.rows:
            row.settle()

    def moveEvent(self, event):  # noqa: N802
        super().moveEvent(event)
        if not self._placing and hasattr(self, "_position_timer"):
            self._position_timer.start(250)

    def request_hide(self):
        self.save_position()
        self.hide()
        self.visibility_changed.emit(False)

    def closeEvent(self, event):  # noqa: N802
        # QApplication.quit also closes windows; preserve the visibility preference.
        self.save_position()
        event.accept()

    def paintEvent(self, event):  # noqa: N802
        if self.mode == "compact":
            return
        made_for = self.size(), self.devicePixelRatioF()
        if self._panel is None or self._panel[0] != made_for:
            rect = QRectF(self.rect())
            self._panel = made_for, glass.picture(rect.width(), rect.height(), made_for[1],
                                                  lambda painter: glass.paint_panel(painter, rect))
        QPainter(self).drawPixmap(0, 0, self._panel[1])
