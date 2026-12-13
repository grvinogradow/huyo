
from dataclasses import dataclass
from time import perf_counter

from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from core.instances.directory import Directory


@dataclass
class ScanResult:
    directory: Directory
    recursive: bool
    images: int = 0
    videos: int = 0
    elapsed: float = 0

    @property
    def total(self) -> int:
        return self.images + self.videos


class Scanner(QObject):
    found = pyqtSignal(list)
    progress = pyqtSignal(int)
    completed = pyqtSignal(object)
    failed = pyqtSignal(object)
    cancelled = pyqtSignal()
    finished = pyqtSignal()

    def __init__(self, directory: Directory, recursive: bool = False):
        super().__init__()

        self.directory = directory
        self.recursive = recursive

    @pyqtSlot()
    def scan(self):
        start = last_update = perf_counter()
        result = ScanResult(self.directory, self.recursive)
        files = []

        try:
            for file in self.directory.files(
                only_media=True,
                recursive=self.recursive
            ):
                if QThread.currentThread().isInterruptionRequested():
                    self.cancelled.emit()
                    return

                files.append(file)
                result.images += file.is_image
                result.videos += file.is_video

                if perf_counter() - last_update >= 0.1:
                    self.progress.emit(result.total)
                    last_update = perf_counter()

            result.elapsed = perf_counter() - start
            self.found.emit(files)
            self.completed.emit(result)

        except Exception as error:
            self.failed.emit(error)

        finally:
            self.finished.emit()
