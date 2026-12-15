
import logging
from pathlib import Path

from PyQt6.QtCore import QStandardPaths, QThread, Qt, pyqtSlot
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QWidget, QMessageBox, QFileDialog
)

from interface.menu import Menu
from interface.status import StatusBar
from interface.filmstrip.widget import Filmstrip

from interface.preview.widget import Preview

from core.identity import Identity
from core.instances.directory import Directory
from core.instances.file import File
from core.workers.scanner import Scanner, ScanResult


class Window(QMainWindow):
    def __init__(self, identity: Identity):
        super().__init__()

        self.directory: Directory | None = None
        self.pending_directory: Directory | None = None
        self.recursive: bool = False

        self.scan_thread: QThread | None = None
        self.scanner: Scanner | None = None
        self.scan_result: ScanResult | None = None
        self.scan_error: Exception | None = None
        self.cancelling = False
        self.closing = False

        self.identity = identity
        self.menu = Menu(self)
        self.status = StatusBar(self)
        self.status.cancel.clicked.connect(self.cancel_scan)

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
        logging.error(f"{message} > {exc}", exc_info=exc)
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
        if self.directory is not None:
            self.load_directory(self.directory)

    #
    #  Load direcory
    #

    def load_directory(self, directory: Directory):
        if self.scan_thread is not None:
            return

        logging.info(f"Loading folder {directory.path}")

        self.pending_directory = directory

        self.scan_thread = QThread(QApplication.instance())
        self.scanner = Scanner(directory, self.recursive)

        self.scanner.moveToThread(self.scan_thread)

        self.scan_thread.started.connect(self.scanner.scan)

        self.scanner.opened.connect(self.on_scan_opened)
        self.scanner.found.connect(self.on_files_found)
        self.scanner.progress.connect(self.on_scan_progress)
        self.scanner.completed.connect(self.on_scan_completed)
        self.scanner.failed.connect(self.on_scan_failed)
        self.scanner.cancelled.connect(self.on_scan_cancelled)
        self.scanner.finished.connect(self.scan_thread.quit, Qt.ConnectionType.DirectConnection)

        self.scan_thread.finished.connect(self.scanner.deleteLater)
        self.scan_thread.finished.connect(self.on_scan_finished)
        self.scan_thread.finished.connect(self.scan_thread.deleteLater)

        self.destroyed.connect(self.scan_thread.requestInterruption)
        self.destroyed.connect(self.scan_thread.quit)

        self.scan_thread.start()
        self.set_loading(True)
        self.status.showMessage("Loading...")


    def set_loading(self, loading: bool):
        self.status.cancel.setVisible(loading)
        self.status.cancel.setEnabled(loading)
        self.filmstrip.set_loading(loading)
        self.menu.open_directory.setDisabled(loading)

        disabled = loading or self.directory is None
        self.menu.reload_directory.setDisabled(disabled)
        self.menu.load_recursive.setDisabled(disabled)
        self.menu.show_in_explorer.setDisabled(disabled)

    def cancel_scan(self):
        if self.scan_thread is None or self.cancelling:
            return

        self.cancelling = True
        self.status.cancel.setDisabled(True)
        self.scan_thread.requestInterruption()
        self.status.showMessage("Cancelling...")

    @pyqtSlot()
    def on_scan_opened(self):
        if self.pending_directory is None:
            return

        self.directory = self.pending_directory
        self.pending_directory = None
        self.preview.clear()
        self.filmstrip.content.clear()
        self.status.set("path", str(self.directory.path.absolute()))
        self.status.set("photos", "No photos")
        self.status.set("videos", "No videos")

    @pyqtSlot(list)
    def on_files_found(self, files: list[File]):
        if self.scan_thread is None or self.cancelling or self.scan_error is not None:
            return

        photos = self.menu.filter_images.isChecked()
        videos = self.menu.filter_videos.isChecked()
        try:
            for file in files:
                item = self.filmstrip.add_item(file)
                item.setVisible(photos if file.is_image else videos)
        except (RuntimeError, ValueError, TypeError, OSError) as error:
            self.scan_error = error
            self.scan_thread.requestInterruption()

    @pyqtSlot(int)
    def on_scan_progress(self, count: int):
        if self.scan_thread is not None and not self.cancelling and self.scan_error is None:
            self.status.showMessage(f"Loading... {count} files")

    @pyqtSlot(object)
    def on_scan_completed(self, result: ScanResult):
        if not self.cancelling and self.scan_error is None:
            self.scan_result = result

    @pyqtSlot(object)
    def on_scan_failed(self, error: Exception):
        if self.scan_error is None:
            self.scan_error = error

    @pyqtSlot()
    def on_scan_cancelled(self):
        if self.scan_error is None:
            self.cancelling = True

    @pyqtSlot()
    def on_scan_finished(self):
        self.destroyed.disconnect(self.scan_thread.requestInterruption)
        self.destroyed.disconnect(self.scan_thread.quit)

        result = self.scan_result
        error = self.scan_error
        directory = self.pending_directory or self.directory
        cancelled = self.cancelling
        if cancelled or error is not None or result is None:
            if self.pending_directory is None:
                self.filmstrip.content.clear()
            elif cancelled:
                self.on_scan_opened()
            if cancelled:
                self.status.showMessage("Cancelled", msecs=5000)
            else:
                self.status.showMessage("Scanning failed", msecs=5000)
        else:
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

        self.scanner = None
        self.scan_thread = None
        self.scan_result = None
        self.scan_error = None
        self.pending_directory = None
        self.cancelling = False
        self.set_loading(False)

        if self.closing:
            self.closing = False
            self.close()
        elif error is not None and not cancelled and directory is not None:
            self.exception(
                exc=error,
                message=f'Cannot open the «{directory.path}»',
                popup_exc_show=True,
                crash=False
            )


    def closeEvent(self, event):
        if self.scan_thread is not None:
            self.closing = True
            self.cancel_scan()
            event.ignore()
            return

        super().closeEvent(event)
