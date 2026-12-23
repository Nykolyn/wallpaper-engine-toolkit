"""A faint gradient in eight bits without its bands.

A light this faint has some forty steps of alpha in eight bits, and its red,
green and blue step in different places: wide bands with a cast of their own. So
it is drawn in sixteen bits, noise of less than one step is added, and the high
bytes are kept. The kit's marks and the desktop widget share it; it stays out of
`app/ui`, which the tray never loads.
"""
from __future__ import annotations

from PySide6.QtGui import QBrush, QImage, QPainter

NOISE = 64              # px: the side of the noise's tile
_noise: QImage | None = None


def dithered(deep: QImage) -> QImage:
    """`deep`, an RGBA64_Premultiplied picture, in eight bits a channel. What is
    fully transparent stays so. `deep` is used up."""
    global _noise
    if _noise is None:
        levels = bytearray()
        for y in range(NOISE):
            for x in range(NOISE):      # interleaved gradient noise: even, and no pattern
                level = int(256 * (52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1) % 1))
                levels += bytes((level, 0)) * 4
        _noise = QImage(bytes(levels), NOISE, NOISE, NOISE * 8,
                        QImage.Format_RGBA64_Premultiplied).copy()
    dpr, width, height = deep.devicePixelRatio(), deep.width(), deep.height()
    deep.setDevicePixelRatio(1)         # one grain of noise a device pixel
    painter = QPainter(deep)
    painter.setCompositionMode(QPainter.CompositionMode_Plus)
    painter.fillRect(deep.rect(), QBrush(_noise))
    painter.end()
    high = bytes(deep.constBits())[1::2]
    found = QImage(high, width, height, width * 4, QImage.Format_RGBA8888_Premultiplied).copy()
    found.setDevicePixelRatio(dpr)
    return found
