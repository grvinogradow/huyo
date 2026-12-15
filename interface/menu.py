
import sys
from typing import TYPE_CHECKING

from PyQt6.QtCore import QSignalBlocker, pyqtSignal, QUrl
from PyQt6.QtGui import QAction, QKeySequence, QDesktopServices
from PyQt6.QtWidgets import (
    QApplication, QMenuBar, QMessageBox
)

from core.identity import Identity

if TYPE_CHECKING:
    from interface.main import Window


class Menu(QMenuBar):
    filter_content = pyqtSignal()

    def __init__(self, window: Window):
        super().__init__(window)
        self.window = window
        self.identity: Identity = self.window.identity

        self.setNativeMenuBar(True)

        self.File()
        self.View()
        self.Help()

    def about(self):
        QMessageBox.about(
            self,
            f"About {self.identity.APP_NAME}",

            f"<h2>{self.identity.APP_NAME}</h2>"
            f"<p>Version {QApplication.applicationVersion()}</p>"
            f"<p>© 2026 vinogradow</p>"
            "<p>Licensed under the GNU General Public License v3.0</p>"
        )

    def File(self):
        menu = self.addMenu("File")

        # Open Folder

        open_directory = QAction("Open Folder…", self.window)
        open_directory.setShortcut(QKeySequence.StandardKey.Open)
        open_directory.triggered.connect(self.window.select_directory)
        self.open_directory = open_directory

        # Show in Finder/Explorer

        match sys.platform:
            case "darwin":
                self.show_in_explorer = QAction("Show in Finder", self.window)
            case "win32":
                self.show_in_explorer = QAction("Show in Explorer", self.window)
            case _:
                self.show_in_explorer = QAction("Show in File Manager", self.window)

        def show_in_explorer():
            if self.window.directory is None:
                return

            try:
                self.window.directory.in_explorer(wait=False)
            except OSError as error:
                self.window.exception(error, "Cannot show the folder", popup_exc_show=True)

        self.show_in_explorer.triggered.connect(show_in_explorer)

        self.reload_directory = QAction("Reload", self.window)
        self.reload_directory.setShortcut(QKeySequence.StandardKey.Refresh)
        self.reload_directory.triggered.connect(self.window.reload_directory)

        self.load_recursive = QAction("Recursive", self.window)
        self.load_recursive.setCheckable(True)
        self.load_recursive.setChecked(self.window.recursive)
        self.load_recursive.toggled.connect(lambda v: setattr(self.window, "recursive", v))

        if not self.window.directory:
            self.reload_directory.setDisabled(True)
            self.load_recursive.setDisabled(True)
            self.show_in_explorer.setDisabled(True)

        # Quit

        quit = QAction("Quit", self.window)
        quit.setShortcut(QKeySequence.StandardKey.Quit)
        quit.triggered.connect(self.window.close)

        menu.addAction(open_directory)
        menu.addAction(self.load_recursive)
        menu.addSeparator()
        menu.addAction(self.reload_directory)
        menu.addAction(self.show_in_explorer)
        menu.addSeparator()
        menu.addAction(quit)

    def View(self):
        menu = self.addMenu("View")

        # Hide Filmstrip

        toggle_filmstrip = QAction("Toggle Filmstrip", self.window)
        toggle_filmstrip.setShortcut(QKeySequence("Ctrl+T"))
        toggle_filmstrip.triggered.connect(self.window.toggle_filmstrip)

        # Filters

        def update_filters():
            if not self.filter_images.isChecked() and not self.filter_videos.isChecked():
                action = self.sender()
                with QSignalBlocker(action):
                    action.setChecked(True)
                return

            self.filter_content.emit()

        self.filter_images = QAction("Images", self.window)
        self.filter_images.setCheckable(True)
        self.filter_images.setChecked(True)
        self.filter_images.toggled.connect(update_filters)

        self.filter_videos = QAction("Videos", self.window)
        self.filter_videos.setCheckable(True)
        self.filter_videos.setChecked(True)
        self.filter_videos.toggled.connect(update_filters)

        menu.addAction(toggle_filmstrip)
        menu.addSection("Filter")
        menu.addAction(self.filter_images)
        menu.addAction(self.filter_videos)
        menu.addSeparator()


    def Help(self):
        menu = self.addMenu("Help")

        website = QAction("View Website", self.window)
        website.setShortcut(QKeySequence("F1"))
        website.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl(self.window.identity.WEBSITE)
            )
        )

        github = QAction("View GitHub", self.window)
        github.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl(self.window.identity.GITHUB_LINK)
            )
        )

        about = QAction(f"About {self.window.identity.APP_NAME}", self)
        about.setMenuRole(QAction.MenuRole.AboutRole)
        about.triggered.connect(self.about)

        menu.addAction(website)
        menu.addAction(github)
        menu.addAction(about)
