
import logging

from PyQt6 import sip
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QWidget, QScrollArea, QMenu, QWIDGETSIZE_MAX

from interface.filmstrip.item import Item
from interface.filmstrip.content import Content
from core.instances.file import File


class Filmstrip(QScrollArea):
    selected = pyqtSignal(File)

    def __init__(self, parent: QWidget):
        super().__init__()

        self.parent = parent
        self.w = QWidget()
        self.w.setObjectName("filmstripContent")

        self.setWidget(self.w)
        self.setWidgetResizable(True)

        self.setStyleSheet("""
            QScrollArea {
                background: none;
                border: none;
            }

            QWidget#filmstripContent {
                background-color: none;
            }

            Item {
                background-color: palette(alternate-base);
                color: palette(text);
                font-size: 11px;
            }

            Item:hover {
                background-color: palette(midlight);
            }

            Item[highlighted="true"] {
                background-color: palette(highlight);
            }
        """)

        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sheight = 4 + self.horizontalScrollBar().sizeHint().height()

        self.setFixedHeight(72 + sheight)

        self.content = Content(self.w)

    def set_loading(self, loading: bool):
        self.content.setEnabled(not loading)
        self.w.setMaximumWidth(0 if loading else QWIDGETSIZE_MAX)
        if not loading:
            self.content.activate()

    def add_item(self, file: File) -> Item:
        item = Item(file = file)
        item.clicked.connect(self.on_item_click)
        item.selected.connect(self.on_item_select)

        self.content.add(item)
        return item

    def on_item_click(self, item: Item):
        if self.content.current is not item:
            if self.content.current is not None:
                self.content.current.highlight(False)
            self.content.current = item
            item.highlight()
        self.selected.emit(item.file)
        logging.debug(f"File selected: {item.file.path}")

    def on_item_select(self, item: Item):
        menu = QMenu(self)

        open_file = menu.addAction("Open")
        show_in_explorer = menu.addAction("Show in Explorer")
        menu.addSeparator()
        select = menu.addAction("Select")

        try:
            action = menu.exec(QCursor.pos())
            if action is None or sip.isdeleted(item) or self.content.indexOf(item) < 0:
                return

            if action == open_file:
                item.file.open()
            elif action == show_in_explorer:
                item.file.in_explorer()
            elif action == select:
                self.on_item_click(item)
        except (OSError, NotImplementedError) as error:
            self.parent.exception(error, f"Cannot open «{item.file.path}»", popup_exc_show=True)
        finally:
            if not sip.isdeleted(menu):
                menu.deleteLater()

    def filter(self, photos: bool = False, videos: bool = False):
        layout = self.content.layout()
        visible = not self.w.isHidden()
        changed = False

        for i in range(layout.count()):
            widget = layout.itemAt(i).widget()

            if widget is None:
                continue

            file: File = widget.file
            show = photos if file.is_image else videos
            if widget.isHidden() == (not show):
                continue

            if visible and not changed:
                self.w.hide()
            changed = True
            widget.setVisible(show)

        if visible and changed:
            self.w.show()

        logging.info(f"Filtered: Photo {photos}, Video {videos}")
