
import pytest
from pathlib import Path
from PIL import Image
from unittest.mock import patch

from PyQt6.QtWidgets import QWidget

from interface.preview.widget import Preview
from interface.preview.section.content import Content
from interface.preview.section.header import Header
from interface.preview.section.tools import Tools

from core.instances.directory import Directory
from core.instances.file import File


@pytest.fixture
def media():
    directory = Directory(Path("tests", "samples"))
    return list(directory.files(True))

@pytest.fixture
def preview(qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    return Preview(parent = parent)

def test_preparing(preview, media):
    assert len(media)

    assert preview.content.text() == "No file to preview"
    assert isinstance(preview.header, Header)
    assert isinstance(preview.content, Content)
    assert isinstance(preview.tools, Tools)

    widgets = [
        preview.layout.itemAt(i).widget()
        for i in range(preview.layout.count())
    ]
    assert [type(widget) for widget in widgets] == [Header, Content, Tools]

def test_reload(preview, media):
    assert len(media)

    file = next(item for item in media if item.name == "sample.jpg")
    preview.set(file)

    assert not preview.content.pixmap().isNull()

def test_orientation(preview, tmp_path):
    path = tmp_path / "portrait.jpg"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (40, 20)).save(path, exif=exif)

    preview.set(File(path))
    pixmap = preview.content.pixmap()
    assert pixmap.height() > pixmap.width()


def test_resize_uses_current_image(qtbot, preview, media):
    qtbot.addWidget(preview)
    preview.show()
    file = next(item for item in media if item.name == "sample.jpg")

    with patch.object(Image, "open", wraps=Image.open) as opened:
        preview.set(file)
        preview.resize(780, 400)
        qtbot.waitUntil(lambda: not preview.resize_timer.isActive())
        assert not preview.content.pixmap().isNull()
        opened.assert_called_once()

        preview.resize(800, 450)
        preview.clear()
        assert not preview.resize_timer.isActive()
        assert preview.pixmap.isNull()
        assert preview.content.text() == "No file to preview"


def test_reload_broken(preview, media):
    file = next(item for item in media if item.name == "broken.jpg")

    preview.set(file)

    assert preview.content.pixmap().isNull()
    assert preview.header.text() == file.name

def test_reload_cleared(preview, media):
    assert len(media)

    file = next((item for item in media if item.is_image))
    preview.set(file)
    preview.clear()

    assert preview.content.pixmap().isNull()

def test_set_file(preview, media):
    assert len(media)

    file = next((item for item in media if item.is_image))
    preview.set(file)

    assert preview.file == file
    assert preview.file.path == file.path

    preview.clear()
    assert not preview.file

    preview.set(file)

    assert preview.file == file
    assert preview.file.path == file.path
