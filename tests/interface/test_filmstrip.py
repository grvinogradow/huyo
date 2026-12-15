import pytest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from interface.filmstrip.widget import Filmstrip
from interface.filmstrip.item import Item

from core.instances.directory import Directory
from core.instances.file import File


@pytest.fixture
def media():
    directory = Directory(Path("tests", "samples"))
    files = list(directory.files(True))

    assert any(file.is_image for file in files)
    assert any(file.is_video for file in files)

    return files


@pytest.fixture
def filmstrip(qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)

    widget = Filmstrip(parent=parent)
    qtbot.addWidget(widget)

    return widget


@pytest.fixture
def populated(filmstrip, media):
    for file in media:
        filmstrip.add_item(file)

    return filmstrip


def test_initial_state(filmstrip):
    assert not filmstrip.findChildren(Item)


def test_adding(filmstrip, media):
    for file in media:
        filmstrip.add_item(file)

    children = filmstrip.findChildren(Item)

    assert len(children) == len(media)
    assert all(isinstance(item.file, File) for item in children)
    assert {item.file.path for item in children} == {
        file.path for file in media
    }


def test_missing_thumbnail(filmstrip, media):
    item = filmstrip.add_item(media[0])
    with patch("core.instances.file.Thumbnail.load", side_effect=RuntimeError) as load:
        item.load_thumbnail()
        item.load_thumbnail()
        load.assert_called_once()

    assert item.text() == item.file.name


def test_corrupt_thumbnail(filmstrip, media, tmp_path, monkeypatch):
    monkeypatch.setattr("core.instances.file.user_cache_path", lambda name: tmp_path)
    file = next(item for item in media if item.name == "sample.jpg")
    path = file.thumbnail.path
    assert path.parent == tmp_path
    path.write_bytes(b"broken")

    item = filmstrip.add_item(file)
    item.load_thumbnail()
    assert not item.pixmap().isNull()
    with Image.open(path) as image:
        image.load()


def test_clearing(populated, qtbot):
    populated.content.clear()

    qtbot.waitUntil(
        lambda: not populated.findChildren(Item)
    )


def test_repopulating(populated, media, qtbot):
    populated.content.clear()

    qtbot.waitUntil(
        lambda: not populated.findChildren(Item)
    )

    populated.add_item(media[0])
    children = populated.findChildren(Item)

    assert len(children) == 1
    assert children[0].file.path == media[0].path


@pytest.mark.parametrize(
    "photos,videos",
    [
        (True, False),
        (False, True),
        (False, False),
        (True, True)
    ]
)
def test_filtering(populated, photos, videos):
    populated.filter(photos=photos, videos=videos)

    for item in populated.findChildren(Item):
        if item.file.is_image:
            assert item.isHidden() == (not photos)
        elif item.file.is_video:
            assert item.isHidden() == (not videos)


def test_filtering_empty(filmstrip):
    filmstrip.filter(photos=True, videos=True)
    filmstrip.filter(photos=False, videos=False)

    assert not filmstrip.findChildren(Item)


def test_filtering_reversible(populated):
    children = populated.findChildren(Item)

    populated.filter(photos=False, videos=False)

    assert all(item.isHidden() for item in children)

    populated.filter(photos=True, videos=True)

    assert populated.findChildren(Item) == children
    assert all(not item.isHidden() for item in children)


def test_file_selection(populated, qtbot):
    for item in populated.findChildren(Item):
        with qtbot.waitSignal(
            populated.selected, timeout=1000
        ) as signal:
            qtbot.mouseClick(item, Qt.MouseButton.LeftButton)

        assert signal.args == [item.file]


def test_selection_switching(populated):
    children = populated.findChildren(Item)

    for selected in children:
        populated.on_item_click(selected)

        assert selected.property("highlighted") is True

        assert all(
            item.property("highlighted") is False
            for item in children
            if item is not selected
        )
