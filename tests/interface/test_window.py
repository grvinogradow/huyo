
import pytest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from PyQt6.QtCore import QThread

from interface.main import Window
from interface.menu import Menu
from interface.status import StatusBar

from interface.preview.widget import Preview
from interface.filmstrip.widget import Filmstrip

from core.identity import Identity
from core.instances.directory import Directory
from core.instances.file import File
from core.workers.scanner import Scanner


@pytest.fixture
def identity():
    root = Path(__file__).resolve().parent
    return Identity("Huyo Testing", "huyo.testing", "0", "http://example.com", root / "assets" / "huyo", "http://example.com")


@pytest.fixture
def directory():
    return Directory(Path("tests", "samples"))


@pytest.fixture
def media(directory):
    return list(directory.files(True))


@pytest.fixture
def window(qtbot, identity):
    window = Window(identity)
    qtbot.addWidget(window)
    window.initialize()
    window.show()
    return window


def test_initialize(window, identity):
    assert window.identity == identity
    assert window.directory is None

    assert isinstance(window.menu, Menu)
    assert isinstance(window.status, StatusBar)
    assert isinstance(window.preview, Preview)
    assert isinstance(window.filmstrip, Filmstrip)

    assert window.menuBar() == window.menu
    assert window.statusBar() == window.status
    assert window.windowTitle() == identity.APP_NAME


def test_layout(window):
    layout = window.centralWidget().layout()

    widgets = [
        layout.itemAt(i).widget()
        for i in range(layout.count())
    ]

    assert widgets == [window.preview, window.filmstrip]


def test_open_directory(qtbot, window, directory, media):
    assert len(media)
    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None)
    assert window.directory == directory


def test_reload_directory(qtbot, window, directory):
    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None)

    with patch.object(window, "load_directory") as load_directory:
        window.reload_directory()
        load_directory.assert_called_once_with(directory)


@pytest.mark.parametrize(
    "photos, videos",
    [
        (True, True),
        (True, False),
        (False, True)
    ]
)
def test_filter_content(window, photos, videos):
    window.menu.filter_images.setChecked(True)
    window.menu.filter_videos.setChecked(True)

    window.menu.filter_images.setChecked(photos)
    window.menu.filter_videos.setChecked(videos)

    with patch.object(window.filmstrip, "filter") as filter_content:
        window.filter_content()

        filter_content.assert_called_once_with(
            photos=photos,
            videos=videos
        )


def test_filter_signal(window):
    with patch.object(window.filmstrip, "filter") as filter_content:
        window.menu.filter_images.setChecked(False)

        filter_content.assert_called_with(
            photos=False,
            videos=True
        )


def test_filter_at_least_one(window):
    window.menu.filter_images.setChecked(False)
    with patch.object(window.filmstrip, "filter") as filter_content:
        window.menu.filter_videos.setChecked(False)
        filter_content.assert_not_called()

    assert (
        window.menu.filter_images.isChecked()
        or window.menu.filter_videos.isChecked()
    )


def test_toggle_filmstrip(window):
    assert window.filmstrip.isVisible()

    window.toggle_filmstrip()
    assert not window.filmstrip.isVisible()

    window.toggle_filmstrip()
    assert window.filmstrip.isVisible()


def test_status(qtbot, window, directory, media):
    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None, timeout=10000)

    photos = len([item for item in media if item.is_image])
    videos = len([item for item in media if item.is_video])

    assert window.status.columns["path"].full_text == str(
        directory.path.absolute()
    )

    assert window.status.columns["photos"].text() == f"Photos: {photos}"
    assert window.status.columns["videos"].text() == f"Videos: {videos}"


@pytest.mark.parametrize("recursive", [False, True])
def test_cancel_scan(qtbot, window, directory, tmp_path, recursive):
    assert window.status.cancel.isHidden()
    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None)

    folder = tmp_path / "nested" if recursive else tmp_path
    folder.mkdir(exist_ok=True)
    for i in range(10):
        (folder / f"{i}.txt").touch()

    started = Event()
    resume = Event()

    def read_file(path):
        started.set()
        resume.wait(3)
        return File(path)

    window.recursive = recursive
    with patch("core.instances.directory.File", side_effect=read_file) as read:
        window.load_directory(Directory(tmp_path))
        qtbot.waitUntil(started.is_set)
        assert window.status.cancel.isVisible()
        assert not window.menu.open_directory.isEnabled()

        window.status.cancel.click()
        window.cancel_scan()
        window.on_scan_progress(10)
        assert window.status.currentMessage() == "Cancelling..."
        assert not window.status.cancel.isEnabled()
        resume.set()
        qtbot.waitUntil(lambda: window.scan_thread is None)
        assert read.call_count == 1

    assert window.scanner is None
    assert window.status.currentMessage() == "Cancelled"
    assert window.status.cancel.isHidden()
    assert window.status.columns["path"].full_text == str(tmp_path)
    assert window.status.columns["photos"].text() == "No photos"
    assert window.status.columns["videos"].text() == "No videos"
    assert window.filmstrip.w.isVisible()
    assert not window.filmstrip.content.count()
    assert window.menu.open_directory.isEnabled()
    assert window.menu.reload_directory.isEnabled()

    window.reload_directory()
    qtbot.waitUntil(lambda: window.scan_thread is None)
    assert window.status.currentMessage().startswith("Found 0 files")


def test_cancel_after_batch(qtbot, window, directory, media):
    resume = Event()

    def files(**kwargs):
        for i in range(Scanner.BATCH_SIZE):
            yield media[0]
        resume.wait(3)
        yield media[0]

    with patch.object(directory, "files", side_effect=files):
        window.load_directory(directory)
        try:
            qtbot.waitUntil(lambda: window.filmstrip.content.count() == Scanner.BATCH_SIZE)
            assert window.status.cancel.isVisible()
            window.status.cancel.hide()
            window.cancel_scan()
            assert window.scan_thread.isInterruptionRequested()
        finally:
            resume.set()
        qtbot.waitUntil(lambda: window.scan_thread is None)

    assert window.status.currentMessage() == "Cancelled"
    assert window.filmstrip.content.count() == 0
    assert window.filmstrip.content.isEnabled()
    qtbot.waitUntil(lambda: window.filmstrip.w.width() > 0)


def test_cancel_queued_result(qtbot, window, directory):
    window.load_directory(directory)
    assert window.scan_thread.wait(3000)
    window.cancel_scan()
    qtbot.waitUntil(lambda: window.scan_thread is None)

    assert window.status.currentMessage() == "Cancelled"
    assert not window.filmstrip.content.count()
    window.reload_directory()
    qtbot.waitUntil(lambda: window.scan_thread is None)
    assert window.filmstrip.content.count() == len(list(directory.files(True)))


def test_scan_failure_after_batch(qtbot, window, directory, media):
    def files(**kwargs):
        for i in range(Scanner.BATCH_SIZE):
            yield media[0]
        raise OSError("Drive disconnected")

    with (
        patch.object(directory, "files", side_effect=files),
        patch.object(window, "exception") as exception
    ):
        window.load_directory(directory)
        qtbot.waitUntil(lambda: window.scan_thread is None)
        exception.assert_called_once()

    assert window.filmstrip.content.count() == 0
    assert window.status.currentMessage() == "Scanning failed"


def test_invalid_reload(qtbot, window, directory, tmp_path):
    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None)
    count = window.filmstrip.content.count()

    with patch.object(window, "exception") as exception:
        window.load_directory(Directory(tmp_path / "missing"))
        qtbot.waitUntil(lambda: window.scan_thread is None)
        exception.assert_called_once()

    assert window.directory == directory
    assert window.filmstrip.content.count() == count
    assert window.menu.reload_directory.isEnabled()


def test_directory_validation_thread(qtbot, window, directory):
    threads = []

    def is_dir(directory):
        threads.append(QThread.currentThread())
        return True

    with patch.object(Directory, "is_valid", property(is_dir)):
        window.load_directory(directory)
        qtbot.waitUntil(lambda: window.scan_thread is None)

    assert threads
    assert all(thread is not window.thread() for thread in threads)


def test_close_during_scan(qtbot, window, directory):
    started = Event()
    resume = Event()

    def files(**kwargs):
        started.set()
        resume.wait(3)
        return []

    with patch.object(directory, "files", side_effect=files):
        window.load_directory(directory)
        qtbot.waitUntil(started.is_set)
        window.close()
        assert window.scan_thread.isInterruptionRequested()
        resume.set()
        qtbot.waitUntil(lambda: not window.isVisible())

    assert window.scan_thread is None
    assert window.scanner is None


def test_scan_failed(qtbot, window, directory):
    with (
        patch.object(directory, "files", side_effect=PermissionError),
        patch.object(window, "exception") as exception
    ):
        window.load_directory(directory)
        qtbot.waitUntil(lambda: window.scan_thread is None)
        exception.assert_called_once()

    assert window.status.currentMessage() == "Scanning failed"
    assert window.status.cancel.isHidden()
    assert window.menu.reload_directory.isEnabled()
    assert window.filmstrip.w.isVisible()


def test_preview_cleared(qtbot, window, directory, media):
    file = next(item for item in media if item.is_image)

    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None, timeout=10000)

    window.preview.set(file)

    assert window.preview.file == file

    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None, timeout=10000)

    assert window.preview.file is None


def test_file_selected(qtbot, window, directory, media):
    file = next(item for item in media if item.is_image)

    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None)
    window.filmstrip.selected.emit(file)

    assert window.preview.file == file


def test_select_directory(qtbot, window, directory):
    with patch(
        "interface.main.QFileDialog.getExistingDirectory",
        return_value=str(directory.path)
    ):
        window.select_directory()

    qtbot.waitUntil(lambda: window.scan_thread is None)
    assert window.directory.path == directory.path


def test_select_directory_cancelled(window):
    with patch(
        "interface.main.QFileDialog.getExistingDirectory",
        return_value=""
    ):
        window.select_directory()

    assert window.directory is None


def test_invalid_directory(qtbot, window, tmp_path):
    directory = Directory(tmp_path / "nonexistent")

    with patch.object(window, "exception") as exception:
        window.load_directory(directory)
        qtbot.waitUntil(lambda: window.scan_thread is None)

        exception.assert_called_once()
        assert isinstance(exception.call_args.kwargs["exc"], ValueError)
        assert not exception.call_args.kwargs["crash"]

    assert window.directory is None


def test_exception(window):
    error = RuntimeError("Test exception")

    with patch("interface.main.QMessageBox.critical") as popup:
        window.exception(error, "Test error")

        popup.assert_called_once()


def test_exception_crash(window):
    error = RuntimeError("Test exception")

    with patch("interface.main.QMessageBox.critical"):
        with pytest.raises(RuntimeError, match="Test exception"):
            window.exception(error, "Test error", crash=True)
