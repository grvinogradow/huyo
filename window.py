
import sys

from PyQt6 import sip
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPalette, QColor, QIcon
from PyQt6.QtWidgets import QApplication

from core.identity import Identity

from core.instances.directory import Directory
from interface.main import Window


class Interface:
    def __init__(self, identity: Identity, argv=sys.argv):
        self.app = Application(argv)
        self.identity = identity

        self.app.setApplicationName(self.identity.APP_NAME)
        self.app.setApplicationDisplayName(self.identity.APP_NAME)
        self.app.setDesktopFileName(self.identity.APP_ID)
        self.app.setApplicationVersion(self.identity.APP_VERSION)

        if sys.platform != "darwin":
            self.app.setWindowIcon(
                QIcon(str(self.identity.PATH / "icons" / "icon.svg"))
            )

        self.gui = Window(identity = self.identity)
        self.gui.initialize()

    def show(self):
        #try:
        #    database = Database(...)
        #except (..., OSError) as error:
        #    QMessageBox.critical(None, f"Cannot open {APP_NAME} database", str(error))
        #    return
        #try:
            self.gui.show()
            result = self.app.exec()

            thread = self.gui.scan_thread
            if thread is not None and not sip.isdeleted(thread):
                thread.requestInterruption()
                thread.wait()

            return result
        #finally:
        #    database.close()

    def select_directory(self):
        self.gui.select_directory()

    def open_directory(self, directory: Directory):
        self.gui.load_directory(directory = directory)


class Application(QApplication):
    def __init__(self, argv):
        super().__init__(argv)

        self.styleHints().colorSchemeChanged.connect(
            self.schedule_palette_update
        )

        self.update_palette()

    def schedule_palette_update(self, scheme):
        QTimer.singleShot(0, self.update_palette)

    def update_palette(self):
        palette = self.palette()

        palette.setColor(
            QPalette.ColorRole.AlternateBase,
            palette.color(QPalette.ColorRole.Window).darker(122)
        )

        palette.setColor(
            QPalette.ColorRole.Highlight,
            QColor("#9E9E9E")
        )

        self.setPalette(palette)
        self.refresh_styles()

    def refresh_styles(self):
        for widget in self.allWidgets():
            stylesheet = widget.styleSheet()

            if stylesheet:
                widget.setStyleSheet("")
                widget.setStyleSheet(stylesheet)
