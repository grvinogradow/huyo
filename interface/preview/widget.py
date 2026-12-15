
import logging
from PIL import Image, ImageOps

from PyQt6.QtCore import Qt, QTimer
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
        self.file: File | None = None
        self.pixmap = QPixmap()
        self.resize_timer = QTimer(self)
        self.resize_timer.setSingleShot(True)
        self.resize_timer.timeout.connect(self.scale)

        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(8)
        self.layout.setContentsMargins(0, 0, 0, 0)

        self.content = Content()
        self.header = Header()
        self.tools = Tools()

        self.layout.addWidget(self.header)
        self.layout.addWidget(self.content)
        self.layout.addWidget(self.tools)
        self.reload()

    def set(self, file: File | None):
        logging.debug(f"Set file: {file.path if file else file}")
        self.file = file
        self.reload()

    def clear(self):
        logging.debug("Preview cleared")
        self.set(None)

    def reload(self):
        self.resize_timer.stop()
        self.pixmap = QPixmap()
        if not self.file:
            self.content.setText("No file to preview")
            self.header.setText("")
            return

        self.header.setText(self.file.name)

        if self.file.is_video:
            self.content.setText("This file is not supported by Huyo")
            return

        try:
            with Image.open(self.file.path) as image:
                size = self.screen().size().expandedTo(self.content.size())
                side = max(size.width(), size.height())
                image.thumbnail((side, side), Image.Resampling.LANCZOS)
                ImageOps.exif_transpose(image, in_place=True)
                if image.mode in ("CMYK", "LA", "PA", "P", "I", "F"):
                    image = image.convert("RGBA")
                self.pixmap = image.toqpixmap()
        except Exception as error:
            self.content.setText("⚠️")
            logging.exception(f"Cannot load the file ({self.file.path}): {error}")
            return

        if self.pixmap.isNull():
            self.content.setText("This file is not supported by Huyo")
            return

        self.scale()
        logging.info(f"Preview has just been reloaded. File: {self.file.path}")

    def scale(self):
        if self.pixmap.isNull() or self.content.size().isEmpty():
            self.content.clear()
            return

        self.content.setPixmap(
            self.pixmap.scaled(
                self.content.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.pixmap.isNull():
            self.resize_timer.start(100)
