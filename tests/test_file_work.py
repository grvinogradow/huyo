
import pytest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

from core.instances.directory import Directory
from core.instances.file import File


def test_directory():
    directory = Directory(Path("tests", "samples"))
    assert directory.name == "samples"

    files = [i for i in directory.files()]
    assert any(not file.is_media for file in files)

    media = [i for i in directory.files(True)]
    assert len(media) != 0
    assert len(media) == len([i for i in files if i.is_media])

    #assert files[-1].open() == 0
    #assert files[0].in_explorer() == 0


def test_removed_directory(tmp_path):
    path = tmp_path / "folder"
    directory = Directory(path)
    path.mkdir()
    assert directory.is_valid

    path.rmdir()
    assert not directory.is_valid


def test_thumbnail_cache(tmp_path, monkeypatch):
    monkeypatch.setattr("core.instances.file.user_cache_path", lambda name: tmp_path / "cache")
    first = tmp_path / "image.png"
    second = tmp_path / "folder" / first.name
    second.parent.mkdir()
    Image.new("RGB", (20, 10), "red").save(first)
    Image.new("RGB", (10, 20), "blue").save(second)

    file = File(first)
    thumbnail = file.thumbnail
    assert thumbnail.load() != File(second).thumbnail.load()

    Image.new("RGB", (100, 100), "green").save(first)
    assert thumbnail.load() != file.thumbnail.load()


def test_concurrent_thumbnail(tmp_path, monkeypatch):
    monkeypatch.setattr("core.instances.file.user_cache_path", lambda name: tmp_path)
    file = File(Path("tests", "samples", "sample.jpg"))

    with ThreadPoolExecutor(max_workers=4) as pool:
        thumbnails = list(pool.map(lambda i: file.thumbnail.path, range(12)))

    assert set(thumbnails) == set(tmp_path.iterdir())
    assert len(set(thumbnails)) == 1
    with Image.open(thumbnails[0]) as image:
        image.load()


@pytest.mark.parametrize("recursive", [False, True])
def test_missing_root(tmp_path, recursive):
    directory = Directory(tmp_path / "missing")
    with pytest.raises(FileNotFoundError):
        list(directory.files(recursive=recursive))
