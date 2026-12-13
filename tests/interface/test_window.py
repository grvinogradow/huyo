
import pytest
from pathlib import Path
from unittest.mock import patch

from interface.main import Window
from interface.menu import Menu
from interface.status import StatusBar

from interface.preview.widget import Preview
from interface.filmstrip.widget import Filmstrip

from core.identity import Identity
from core.instances.directory import Directory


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


def test_open_directory(window, directory, media):
    assert len(media)
    window.load_directory(directory)
    assert window.directory == directory


def test_reload_directory(window, directory):
    window.load_directory(directory)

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
    window.menu.filter_videos.setChecked(False)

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


def test_preview_cleared(qtbot, window, directory, media):
    file = next(item for item in media if item.is_image)

    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None, timeout=10000)

    window.preview.set(file)

    assert window.preview.file == file

    window.load_directory(directory)
    qtbot.waitUntil(lambda: window.scan_thread is None, timeout=10000)

    assert window.preview.file is None


def test_file_selected(window, directory, media):
    file = next(item for item in media if item.is_image)

    window.load_directory(directory)
    window.filmstrip.selected.emit(file)

    assert window.preview.file == file


def test_select_directory(window, directory):
    with patch(
        "interface.main.QFileDialog.getExistingDirectory",
        return_value=str(directory.path)
    ):
        window.select_directory()

    assert window.directory.path == directory.path


def test_select_directory_cancelled(window):
    with patch(
        "interface.main.QFileDialog.getExistingDirectory",
        return_value=""
    ):
        window.select_directory()

    assert window.directory is None


def test_invalid_directory(window, tmp_path):
    directory = Directory(tmp_path / "nonexistent")

    with patch.object(window, "exception") as exception:
        window.load_directory(directory)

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
