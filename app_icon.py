# ------------------------------------------------------------------------------
# File:          app_icon.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
app_icon.py - the icon of the program, drawn here: a scorecard on a clipboard, with a first-aid cross.

The window uses it as it is. The programs of the distribution and their shortcuts use icons/myMeddPiccDoctor.ico: after a
change of the drawing write it again with
    python app_icon.py
"""
import os
import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap

SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)
ICON_FILE: str         = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "myMeddPiccDoctor.ico")
SCORES: tuple[tuple[str, float], ...] = (("#43a047", 104), ("#fb8c00", 72), ("#43a047", 104))    # colour, length of a score bar


def _draw(painter: QPainter) -> None:
    """ on a 256 x 256 canvas """
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#1565c0"))
    painter.drawRoundedRect(QRectF(28, 24, 168, 220), 18, 18)       # the board
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(QRectF(44, 48, 136, 180), 6, 6)         # the paper
    painter.setBrush(QColor("#90a4ae"))
    painter.drawRoundedRect(QRectF(76, 10, 72, 40), 10, 10)         # the clip
    for i, (color, length) in enumerate(SCORES):
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(QRectF(60, 72 + 38 * i, length, 20), 6, 6)
    painter.setBrush(QColor("#ffffff"))
    painter.drawEllipse(QPointF(184, 184), 68, 68)
    painter.setBrush(QColor("#e53935"))
    painter.drawEllipse(QPointF(184, 184), 60, 60)
    painter.setBrush(QColor("#ffffff"))
    painter.drawRect(QRectF(171, 146, 26, 76))                      # the cross
    painter.drawRect(QRectF(146, 171, 76, 26))


def _image(size: int) -> QImage:
    result = QImage(size, size, QImage.Format.Format_ARGB32)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 256, size / 256)
    _draw(painter)
    painter.end()
    return result


def icon() -> QIcon:
    """ the icon in every size, for the window """
    result = QIcon()
    for size in SIZES:
        result.addPixmap(QPixmap.fromImage(_image(size)))
    return result


def set_taskbar_identity(name: str) -> None:
    """ Windows shows on the taskbar the icon of the window, not the one of Python: call it before the first window """
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(name)


def write_ico(path: str) -> None:
    """ the icon as a Windows .ico file: every size, each a PNG """
    header: bytes = struct.pack("<HHH", 0, 1, len(SIZES))
    images: bytes = b""
    offset: int = len(header) + 16 * len(SIZES)
    for size in SIZES:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        _image(size).save(buffer, "PNG")
        png: bytes = buffer.data().data()
        header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset + len(images))
        images += png
    with open(path, "wb") as ico_file:
        ico_file.write(header + images)


if __name__ == "__main__":
    os.makedirs(os.path.dirname(ICON_FILE), exist_ok=True)
    write_ico(ICON_FILE)
    print(f"Written {ICON_FILE}")
