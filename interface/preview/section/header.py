
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QLabel, QSizePolicy, QGraphicsOpacityEffect


class Header(QLabel):
    def __init__(self):
        super().__init__()

        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Fixed
        )

        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(0.5)
        self.setGraphicsEffect(effect)

        self.setStyleSheet("font-size: 14px; color: palette(window-text)")

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.contentsRect()

        text = self.fontMetrics().elidedText(
            self.text(),
            Qt.TextElideMode.ElideRight,
            rect.width()
        )

        painter.drawText(rect, self.alignment(), text)
