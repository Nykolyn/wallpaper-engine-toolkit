"""ThumbGrid: a TableModel's rows as cards — the preview, the title and a line
under it — for a page that offers Grid beside its Table.

It reads the same model the table does (`thumb_source`, `cell`, `row_dimmed`,
`group_rows`), so a filter, a sort or a new list shows in both. Group headers
are rows in a table and nothing in a grid: they are hidden here. The cards are
as big as the table's thumbs (`theme.THUMB["row"]`), which Settings chooses.
A title that is a `MarkCell` has its heart before both lines: `mark_clicked`.
"""
from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QEvent, QModelIndex, QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFontMetricsF, QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QListView, QStyle, QStyledItemDelegate, QToolTip, QWidget,
)

from ... import theme
from . import format as fmt, marks
from .tables import Cell, MarkCell, TableModel, _text_of, paint_row_ground, thumb_tile
from .thumbs import ThumbLoader

SIZE = "row"
PAD = theme.SP_8            # a card's edge to its preview, and its words
TITLE_GAP = theme.SP_6      # the preview to the title
META_GAP = theme.SP_2       # the title to the line under it
TITLE_TYPE, META_TYPE = "type.bodySm", "type.monoXs"


def card_size() -> QSize:
    side = theme.THUMB[SIZE][0]
    words = (TITLE_GAP + theme.line_height(TITLE_TYPE) + META_GAP
             + theme.line_height(META_TYPE))
    return QSize(side + 2 * PAD, round(side + words) + 2 * PAD)


def mark_box(card: QRectF) -> QRectF:
    """Where a card's heart is: under the preview, beside both lines."""
    words = card.top() + PAD + theme.THUMB[SIZE][0] + TITLE_GAP
    middle = (words + card.bottom() - PAD) / 2
    return QRectF(card.left() + PAD, round(middle - theme.MARK / 2), theme.MARK, theme.MARK)


class _CardDelegate(QStyledItemDelegate):
    def __init__(self, grid: "ThumbGrid"):
        super().__init__(grid)
        self.grid = grid

    def sizeHint(self, option, index) -> QSize:   # noqa: N802 - Qt's name
        return card_size()

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        grid = self.grid
        model: TableModel = index.model()
        item = model.item_at(index.row())
        if item is None:
            return
        rect = QRectF(option.rect)
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        paint_row_ground(painter, rect, selected=selected, hovered=hovered,
                         radius=theme.RADIUS["r.lg"])
        painter.save()
        if model.row_dimmed(item) and not selected:
            painter.setOpacity(theme.DIM_OPACITY)
        side = theme.THUMB[SIZE][0]
        x, y = rect.left() + PAD, rect.top() + PAD
        title = model.cell(item, grid.title_column)
        if isinstance(title, MarkCell):
            self._light(painter, index.row(), title, rect)
        state, pixmap = grid.thumb_state(model.thumb_source(item))
        painter.drawPixmap(round(x), round(y), thumb_tile(pixmap, state, SIZE, grid.devicePixelRatioF()))
        tone = title.tone if isinstance(title, Cell) and title.tone else "text.body"
        meta_tone, width = "text.lo", side
        if isinstance(title, MarkCell):
            self._mark(painter, index.row(), title, rect)
            if marks.is_on(title.mark):
                tone, meta_tone = "favorite.name", "text.mid"
            x = mark_box(rect).right() + theme.MARK_GAP[1]
            width = rect.left() + PAD + side - x
        y += side + TITLE_GAP
        y = self._line(painter, QRectF(x, y, width, theme.line_height(TITLE_TYPE)),
                       _text_of(title), TITLE_TYPE, tone) + META_GAP
        meta = " · ".join(t for t in (_text_of(model.cell(item, c)) for c in grid.meta_columns)
                          if t and t != fmt.DASH)
        self._line(painter, QRectF(x, y, width, theme.line_height(META_TYPE)), meta, META_TYPE,
                   meta_tone)
        painter.restore()

    def _light(self, painter: QPainter, row: int, cell: MarkCell, rect: QRectF) -> None:
        """A favorite's light behind its words, joined to the preview's round
        foot. A card is not a tile: a change of the mark is drawn straight on it."""
        on = marks.is_on(cell.mark)
        how, ms = self.grid.mark_change(row) or ("", 0.0)
        strength = 1.0 if on else 0.0
        if how in ("remove", "refused"):
            gone = marks.fade(how, ms)
            strength = gone if on else 1 - gone
        if not strength:
            return
        _, side, radius = theme.THUMB[SIZE]
        lit = QRectF(rect.left() + PAD, rect.top() + PAD, side, rect.height() - PAD - theme.SP_2)
        area = lit.adjusted(0, side - radius, 0, 0)
        shape, preview = QPainterPath(), QPainterPath()
        shape.addRoundedRect(lit, radius, radius)
        preview.addRoundedRect(QRectF(lit.topLeft(), QSize(side, side)), radius, radius)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setClipPath(shape.subtracted(preview))
        if how == "add":
            painter.setClipRect(marks.spread(area, mark_box(rect).center().x(), ms),
                                Qt.IntersectClip)
        painter.setOpacity(painter.opacity() * strength)
        painter.drawPixmap(area.topLeft(), marks.wash_pixmap(
            area.width(), area.height(), theme.MARK_WASH_CARD, 0, self.grid.devicePixelRatioF()))
        painter.restore()

    def _mark(self, painter: QPainter, row: int, cell: MarkCell, rect: QRectF) -> None:
        """The card's heart. Leaves the painter dimmed as the words are."""
        grid, dpr = self.grid, self.grid.devicePixelRatioF()
        on = marks.is_on(cell.mark)
        how, ms = grid.mark_change(row) or ("", 0.0)
        faded = painter.opacity()
        dimmed = faded == theme.DIM_OPACITY
        box = mark_box(rect)
        if dimmed:
            painter.setOpacity(1.0)
        if how != "refused":
            state = {"add": "lit", "remove": "off"}.get(how, cell.mark)
            painter.drawPixmap(box.topLeft(), marks.mark_pixmap(state, grid.mark_look(row), dpr))
        if how:
            marks.paint_heart_frame(painter, box.center(), how, ms, dpr, on)
        if dimmed:
            painter.setOpacity(theme.MARK_NAME_DIM if on else faded)

    @staticmethod
    def _line(painter: QPainter, box: QRectF, text: str, token: str, tone: str) -> float:
        font = theme.font(token)
        painter.setFont(font)
        painter.setPen(theme.color(tone))
        words = QFontMetricsF(font).elidedText(text, Qt.ElideRight, box.width())
        painter.drawText(box, Qt.AlignLeft | Qt.AlignVCenter, words)
        return box.bottom()


class ThumbGrid(QListView):
    """The rows of a TableModel as cards. `title_column` names the card;
    `meta_columns` make the line under it, joined with " · "."""

    SETTLE = 90         # ms of stillness before previews are asked for
    CACHE = 400         # previews kept

    item_clicked = Signal(QModelIndex)
    mark_clicked = Signal(int)      # row: a card's heart, never a click on the card

    def __init__(self, title_column: int, meta_columns: tuple[int, ...] = (),
                 parent: QWidget | None = None, *, loader: ThumbLoader | None = None):
        super().__init__(parent)
        self.title_column = title_column
        self.meta_columns = meta_columns
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setUniformItemSizes(True)
        self.setSpacing(theme.SP_4)
        self.setFrameShape(QListView.NoFrame)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_Hover)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.viewport().setAutoFillBackground(False)
        self.setItemDelegate(_CardDelegate(self))
        self._pixmaps: OrderedDict[str, QPixmap | None] = OrderedDict()
        self._loader = loader or ThumbLoader(self)
        self._loader.local_done.connect(self._arrived)
        self._settle = QTimer(self, singleShot=True, interval=self.SETTLE)
        self._settle.timeout.connect(self.request_visible_thumbs)
        self.verticalScrollBar().valueChanged.connect(self._settle.start)
        self._marks = marks.MarkPlayer(self, self._update_card)
        self._hot_mark = self._pressed_mark = -1    # the row whose heart is under the pointer, held
        self.clicked.connect(self.item_clicked)
        self.activated.connect(self.item_clicked)

    def setModel(self, model: TableModel) -> None:   # noqa: N802 - Qt's name
        super().setModel(model)
        self.setModelColumn(self.title_column)
        for name in ("modelReset", "layoutChanged", "rowsInserted", "rowsRemoved"):
            getattr(model, name).connect(self._rows_changed)
        self._rows_changed()

    def _rows_changed(self, *_args) -> None:
        self._marks.stop()
        self._hot_mark = self._pressed_mark = -1
        model = self.model()
        groups = set(model.group_rows())
        for row in range(model.rowCount()):
            self.setRowHidden(row, row in groups)
        self._settle.start()

    def resizeEvent(self, event) -> None:       # noqa: N802 - Qt's name
        super().resizeEvent(event)
        self._settle.start()

    def showEvent(self, event) -> None:         # noqa: N802 - Qt's name
        super().showEvent(event)
        self._settle.start()

    def hideEvent(self, event) -> None:         # noqa: N802 - Qt's name
        super().hideEvent(event)
        self._marks.stop()

    # -- a favorite's heart

    def _mark(self, row: int) -> MarkCell | None:
        model = self.model()
        item = model.item_at(row) if model is not None else None
        cell = model.cell(item, self.title_column) if item is not None else None
        return cell if isinstance(cell, MarkCell) else None

    def _card(self, row: int) -> QRectF:
        return QRectF(self.visualRect(self.model().index(row, self.title_column)))

    def mark_box(self, row: int) -> QRectF | None:
        """Where a card's heart is on the viewport; None for a card without one."""
        return mark_box(self._card(row)) if self._mark(row) is not None else None

    def _mark_at(self, pos) -> int:
        """The row whose heart is at a viewport point, or -1."""
        row = self.indexAt(pos.toPoint()).row()
        box = self.mark_box(row)
        return row if box is not None and box.contains(pos) else -1

    def mark_look(self, row: int) -> str:
        if row not in (self._hot_mark, self._pressed_mark) or not self.isEnabled():
            return "default"
        return "pressed" if self._hot_mark == self._pressed_mark else "hover"

    def play_mark(self, row: int, how: str) -> None:
        """`Table.play_mark` for a card."""
        self._marks.play(row, how)

    def mark_change(self, row: int) -> tuple[str, float] | None:
        return self._marks.at(row)

    def _update_card(self, row: int) -> bool:
        """Repaint a card from its preview down; False when it is not on screen."""
        if self._mark(row) is None:
            return False
        card = self._card(row)
        card.setTop(card.top() + PAD + theme.THUMB[SIZE][0])
        seen = card.toAlignedRect().intersected(self.viewport().rect())
        self.viewport().update(seen)
        return not seen.isEmpty()

    def _set_hot_mark(self, row: int) -> None:
        if row >= 0 and self._mark(row).mark == "unknown":
            row = -1
        if row != self._hot_mark:
            old, self._hot_mark = self._hot_mark, row
            for changed in (old, row):
                self._update_card(changed)
            self.viewport().setCursor(Qt.PointingHandCursor if row >= 0 else Qt.ArrowCursor)

    def mouseMoveEvent(self, event) -> None:    # noqa: N802 - Qt's name
        self._set_hot_mark(self._mark_at(event.position()))
        if self._pressed_mark < 0:
            super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:   # noqa: N802 - Qt's name
        row = self._mark_at(event.position()) if event.button() == Qt.LeftButton else -1
        if row < 0:
            super().mousePressEvent(event)
            return
        # An unknown heart is held too: it takes no click, and the card gets none.
        self._pressed_mark = row
        self._set_hot_mark(row)
        self._update_card(row)

    def mouseDoubleClickEvent(self, event) -> None:     # noqa: N802 - Qt's name
        if event.button() == Qt.LeftButton and self._mark_at(event.position()) >= 0:
            self.mousePressEvent(event)
        else:
            super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event) -> None:     # noqa: N802 - Qt's name
        row, self._pressed_mark = self._pressed_mark, -1
        if row < 0:
            super().mouseReleaseEvent(event)
            return
        self._update_card(row)
        if event.button() == Qt.LeftButton and self._mark_at(event.position()) == row \
                and self._mark(row).mark != "unknown":
            self.mark_clicked.emit(row)

    def viewportEvent(self, event) -> bool:     # noqa: N802 - Qt's name
        if event.type() == QEvent.Leave:
            self._set_hot_mark(-1)
        elif event.type() == QEvent.ToolTip:
            row = self._mark_at(event.pos().toPointF())
            if row >= 0:
                cell = self._mark(row)
                QToolTip.showText(event.globalPos(), cell.mark_tip or marks.tip(cell.mark),
                                  self.viewport())
                return True
        return super().viewportEvent(event)

    # -- previews

    def thumb_state(self, source) -> tuple[str, QPixmap | None]:
        if not source:
            return "placeholder", None
        key = str(source)
        if key in self._pixmaps:
            pixmap = self._pixmaps[key]
            return ("image", pixmap) if pixmap is not None else ("placeholder", None)
        return "loading", None

    def visible_rows(self) -> list[int]:
        model = self.model()
        if model is None:
            return []
        area = self.viewport().rect()
        return [r for r in range(model.rowCount()) if not self.isRowHidden(r)
                and self.visualRect(model.index(r, self.title_column)).intersects(area)]

    def request_visible_thumbs(self) -> None:
        model = self.model()
        if model is None or not self.isVisible():
            return
        self._loader.retarget_local()
        dpr = self.devicePixelRatioF()
        side = round(theme.THUMB[SIZE][0] * dpr)
        for row in self.visible_rows():
            source = model.thumb_source(model.item_at(row))
            if not source:
                continue
            key = str(source)
            if key in self._pixmaps:
                self._pixmaps.move_to_end(key)
            else:
                self._loader.request_local(key, key, QSize(side, side), True)

    def _arrived(self, key: str, image: QImage) -> None:
        pixmap = None
        if not image.isNull():
            pixmap = QPixmap.fromImage(image)
            pixmap.setDevicePixelRatio(self.devicePixelRatioF())
        self._pixmaps[key] = pixmap
        while len(self._pixmaps) > self.CACHE:
            self._pixmaps.popitem(last=False)
        self.viewport().update()

    def thumbs_resized(self) -> None:
        """`theme.THUMB["row"]` changed (Settings): new cards, previews read again."""
        self._pixmaps.clear()
        self.scheduleDelayedItemsLayout()
        self.viewport().update()
        self._settle.start()

    # -- following the table

    def scroll_to_row(self, row: int) -> None:
        model = self.model()
        if model is not None and 0 <= row < model.rowCount():
            self.scrollTo(model.index(row, self.title_column), QAbstractItemView.PositionAtTop)

    def first_visible_row(self) -> int:
        """The row of the card at the top left, -1 when there is none."""
        return self.indexAt(QPoint(PAD, PAD)).row()
