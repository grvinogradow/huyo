
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QMainWindow, QLabel, QStatusBar, QSizePolicy, QPushButton
)


class StatusBar(QStatusBar):
    def __init__(self, window: QMainWindow):
        super().__init__(window)
        window.setStatusBar(self)
        self.sep = "|"

        self.cancel = QPushButton("Cancel")
        self.cancel.hide()
        self.addPermanentWidget(self.cancel)

        self.columns = {
            "path": ElidedLabel("The folder is not selected"),
            "photos": QLabel("No photos"),
            "videos": QLabel("No videos")
        }

        for index, (key, widget) in enumerate(self.columns.items(), 1):
            self.addPermanentWidget(widget, stretch=1 if key == "path" else 0)

            if index < len(self.columns):
                self.addPermanentWidget(QLabel(self.sep))

        self.messageChanged.connect(self.update_path_width)

    def set(self, column: str, value: str):
        if column in self.columns:
            self.columns[column].setText(value)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_path_width()

    def update_path_width(self):
        width = self.width() - self.minimumSizeHint().width()
        width -= self.fontMetrics().horizontalAdvance(self.currentMessage())
        self.columns["path"].setMaximumWidth(max(0, min(self.width() // 2, width - 2 * self.layout().spacing())))


class ElidedLabel(QLabel):
    def __init__(self, text=""):
        super().__init__()
        self.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Preferred
        )
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setText(text)

    def setText(self, text):
        self.full_text = text
        self.setToolTip(text)
        self.update_text()

    def update_text(self):
        super().setText(
            self.fontMetrics().elidedText(
                self.full_text,
                Qt.TextElideMode.ElideMiddle,
                self.contentsRect().width()
            )
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_text()
