
import logging
from PIL import Image

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QWidget, QVBoxLayout

from interface.preview.section.content import Content
from interface.preview.section.header import Header
from interface.preview.section.tools import Tools

from core.instances.file import File


class Preview(QWidget):
    def __init__(self, parent: QWidget):
        super().__init__()
        self.parent = parent
        self.file = None

        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(8)
        self.layout.setContentsMargins(0, 0, 0, 0)

        self.content = Content()
        self.header = Header()
        self.tools = Tools()

        self.layout.addWidget(self.header)
        self.layout.addWidget(self.content)
        self.layout.addWidget(self.tools)

    def set(self, file: File | None):
        logging.debug(f"Set file: {file.path if file else file}")
        self.file = file
        self.reload()

    def clear(self):
        logging.debug("Preview cleared")
        self.set(None)
        self.reload()

    def reload(self):
        try:
            if not self.file:
                self.content.setText("No file to preview")
                self.header.setText("")
                return

            self.header.setText(self.file.name)

            if self.file.is_video:
                self.content.setText("This file is not supported by Huyo")
                return

            with Image.open(self.file.path) as image:
                image.load()
                pixmap: QPixmap = image.toqpixmap()

            if pixmap.isNull():
                self.content.setText("This file is not supported by Huyo")
                return

            self.content.setPixmap(
                pixmap.scaled(
                    self.content.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
            )
        except Exception as error:
            self.content.setText("⚠️")
            logging.exception(f"Cannot load the file ({self.file.path}): {error}")

        logging.info(f"Preview has just been reloaded. File: {self.file.path}")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reload()
