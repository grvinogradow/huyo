
import logging
from pathlib import Path
from time import perf_counter

from PyQt6.QtCore import QStandardPaths, QThread, pyqtSlot
from PyQt6.QtWidgets import (
    QMainWindow, QVBoxLayout, QWidget, QMessageBox, QFileDialog
)

from interface.menu import Menu
from interface.status import StatusBar
from interface.filmstrip.widget import Filmstrip

from interface.preview.widget import Preview

from core.identity import Identity
from core.instances.directory import Directory
from core.workers.scanner import Scanner, ScanResult


class Window(QMainWindow):
    def __init__(self, identity: Identity):
        super().__init__()

        self.directory = None
        self.recursive: bool = False

        self.scan_thread: QThread | None = None
        self.scanner: Scanner | None = None

        self.identity = identity
        self.menu = Menu(self)
        self.status = StatusBar(self)

        self.setMenuBar(self.menu)


    def initialize(self) -> None:
        self.setWindowTitle(self.identity.APP_NAME)

        self.resize(1100, 700)
        self.setMinimumSize(640, 480)
        self.setContentsMargins(10, 5, 10, 5)

        central = QWidget()
        main_layout = QVBoxLayout(central)

        #  Instances

        # preview
        self.preview = Preview(self)

        # filmstrip
        self.filmstrip = Filmstrip(self)
        self.filmstrip.selected.connect(self.preview.set)

        #  Getting Ready

        self.menu.filter_content.connect(self.filter_content)

        main_layout.addWidget(self.preview)
        main_layout.addWidget(self.filmstrip)
        self.setCentralWidget(central)


    def filter_content(self):
        self.filmstrip.filter(
            photos = self.menu.filter_images.isChecked(),
            videos = self.menu.filter_videos.isChecked()
        )

    def toggle_filmstrip(self):
        self.filmstrip.setVisible(not self.filmstrip.isVisible())

    def exception(
        self, exc: Exception, message: str, popup_exc_show: bool = False, crash: bool = False
    ):
        logging.exception(f"{message} > {exc}")
        QMessageBox.critical(
            None, f"{self.identity.APP_NAME} Diagnostics",
            f"{message}" + (f"\n\nException: {exc}" if popup_exc_show else "")
        )

        if crash:
            raise exc

    def select_directory(self):
        directory = QFileDialog.getExistingDirectory(
            self, "Open Folder", directory = QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.PicturesLocation
            ),
            options=QFileDialog.Option(0)
        )

        if directory:
            self.load_directory(Directory(Path(directory)))

    def reload_directory(self):
        self.load_directory(self.directory)

    #
    #  Load direcory
    #

    def load_directory(self, directory: Directory):
        if self.scan_thread is not None:
            return

        if not directory.is_valid:
            self.exception(
                exc=ValueError(f"Invalid directory: {directory.path}"),
                message=f'«{directory.path}» is not a valid directory and cannot be opened',
                popup_exc_show=False,
                crash=False
            )
            return

        logging.info(f"Loading folder {directory.path}")

        self.directory = directory
        self.preview.clear()
        self.filmstrip.content.clear()
        self.filmstrip.setUpdatesEnabled(False)

        self.set_loading(True)
        self.status.showMessage("Loading...")

        self.scan_thread = QThread(self)
        self.scanner = Scanner(directory, self.recursive)

        self.scanner.moveToThread(self.scan_thread)

        self.scan_thread.started.connect(self.scanner.scan)

        self.scanner.found.connect(self.on_files_found)
        self.scanner.progress.connect(self.on_scan_progress)
        self.scanner.completed.connect(self.on_scan_completed)
        self.scanner.failed.connect(self.on_scan_failed)
        self.scanner.cancelled.connect(self.on_scan_cancelled)
        self.scanner.finished.connect(self.scan_thread.quit)

        self.scan_thread.finished.connect(self.scanner.deleteLater)
        self.scan_thread.finished.connect(self.on_scan_finished)
        self.scan_thread.finished.connect(self.scan_thread.deleteLater)

        self.scan_thread.start()


    def set_loading(self, loading: bool):
        self.menu.reload_directory.setDisabled(loading)
        self.menu.load_recursive.setDisabled(loading)
        self.menu.show_in_explorer.setDisabled(loading)

    @pyqtSlot(list)
    def on_files_found(self, files: list):
        for file in files:
            self.filmstrip.add_item(file)

    @pyqtSlot(int)
    def on_scan_progress(self, count: int):
        self.status.showMessage(f"Loading... {count} files")

    @pyqtSlot(object)
    def on_scan_completed(self, result: ScanResult):
        self.filter_content()

        self.status.set("path", str(result.directory.path.absolute()))
        self.status.set("photos", f"Photos: {result.images}")
        self.status.set("videos", f"Videos: {result.videos}")

        self.status.showMessage(
            f"Found {result.total} files ({result.elapsed:.3f}s)",
            msecs=10000
        )

        logging.info(
            f"{result.directory.path}: Ready in {result.elapsed:.3f}s "
            f"{'(recursive)' if result.recursive else ''}"
        )

    @pyqtSlot(object)
    def on_scan_failed(self, error: Exception):
        self.status.showMessage("Scanning failed", msecs=5000)

        self.exception(
            exc=error,
            message=f'Cannot open the «{self.directory.path}»',
            popup_exc_show=True,
            crash=False
        )

    @pyqtSlot()
    def on_scan_cancelled(self):
        self.status.showMessage("Cancelled", msecs=5000)

    @pyqtSlot()
    def on_scan_finished(self):
        self.scanner = None
        self.scan_thread = None

        self.filmstrip.setUpdatesEnabled(True)
        self.set_loading(False)


    def closeEvent(self, event):
        if self.scan_thread is not None:
            self.scan_thread.requestInterruption()
            self.scan_thread.quit()
            self.scan_thread.wait()

        super().closeEvent(event)
