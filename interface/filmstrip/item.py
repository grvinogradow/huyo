
import logging

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap, QCursor
from PyQt6.QtCore import QPoint
from PyQt6.QtGui import QPainter, QColor, QPolygon
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QScrollArea, QLabel, QMenu

from core.instances.file import File
from root import ASSETS


class Item(QLabel):
    clicked = pyqtSignal(object)
    selected = pyqtSignal(object)

    def __init__(self, file: File):
        super().__init__()

        self.file = file
        self.loaded = False

        self.setProperty("highlighted", False)
        self.setFixedSize(96, 72)

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self.file.name)

        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setText(self.file.name)


    def load_thumbnail(self):
        if self.loaded:
            return

        thumbnail = QPixmap()
        try:
            cached = self.file.thumbnail
            file = cached.load()
            if not thumbnail.loadFromData(file) and cached.path != ASSETS / "blank.webp":
                cached.path.unlink(missing_ok=True)
                thumbnail.loadFromData(self.file.thumbnail.load())

            if not thumbnail.isNull():
                self.setPixmap(thumbnail)
        except (OSError, RuntimeError) as error:
            logging.warning(str(error))

        self.loaded = True

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self)
        elif event.button() == Qt.MouseButton.RightButton:
            self.selected.emit(self)

    def highlight(self, state=True):
        if self.property("highlighted") == state:
            return

        self.setProperty("highlighted", state)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def paintEvent(self, event):
        self.load_thumbnail()
        super().paintEvent(event)

        if not self.file.is_video:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        x = self.width() - 24
        y = self.height() - 20

        painter.setBrush(QColor(0, 0, 0, 160))
        painter.drawRect(x, y, 20, 16)

        painter.setBrush(QColor(255, 255, 255))
        painter.drawPolygon(QPolygon([
            QPoint(x + 7, y + 4),
            QPoint(x + 7, y + 12),
            QPoint(x + 14, y + 8)
        ]))

        painter.end()
