

import filetype, subprocess, av, logging, sys, os

from functools import cached_property
from hashlib import sha256
from tempfile import NamedTemporaryFile
from platformdirs import user_cache_path
from PIL import Image, ImageOps

from pathlib import Path
from dataclasses import dataclass, field

from root import ASSETS


@dataclass
class File:
    path: Path
    mime: str = field(init=False)

    def __post_init__(self):
        try:
            with self.path.open("rb") as file:
                self.mime = filetype.guess_mime(file.read(261)) or "application/octet-stream"
        except (OSError, ValueError, IndexError) as error:
            logging.warning(f"Cannot initialize the file ({self.path}): {error}")
            self.mime = "application/octet-stream"

        logging.debug(f"{self.name} initialized!")

    @property
    def thumbnail(self) -> Thumbnail:
        size = (86, 62)
        try:
            stat = self.path.stat()
            key = os.fsencode(self.path.absolute()) + f":{stat.st_mtime_ns}:{stat.st_size}:{size}".encode()
            path = user_cache_path("Huyo") / f"{sha256(key).hexdigest()}.webp"

            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                image = None

                if self.is_image:
                    with Image.open(self.path) as image:
                        image.thumbnail((max(size), max(size)), Image.Resampling.LANCZOS)
                        image = ImageOps.exif_transpose(image)

                if self.is_video:
                    with self.path.open("rb") as file:
                        with av.open(file) as container:
                            frame = next(container.decode(video=0), None)
                            if frame is not None:
                                image = frame.to_image()

                if image is None:
                    return Thumbnail(ASSETS / "blank.webp")

                with (
                    image,
                    ImageOps.contain(image, size, Image.Resampling.LANCZOS) as thumbnail,
                    NamedTemporaryFile(dir=path.parent, delete_on_close=False) as file
                ):
                    thumbnail.save(file, format="WEBP", quality=75, method=0)
                    file.close()
                    try:
                        Path(file.name).rename(path)
                    except (FileExistsError, PermissionError):
                        if not path.is_file():
                            raise
        except Exception as error:
            logging.warning(f"Cannot make a thumbnail from file ({self.path}): {error}")
            return Thumbnail(ASSETS / "blank.webp")
        return Thumbnail(path)


    @cached_property
    def name(self) -> str:
        return self.path.name

    @cached_property
    def is_media(self) -> bool:
        return self.mime.startswith(("image/", "video/"))

    @cached_property
    def is_image(self) -> bool:
        return self.mime.startswith("image/")

    @cached_property
    def is_video(self) -> bool:
        return self.mime.startswith("video/")


    def read(self) -> bytes:
        try:
            return self.path.read_bytes()
        except OSError as error:
            raise RuntimeError(f"Cannot read the file ({self.path}): {error}") from error


    def open(self) -> None:
        path = self.path.resolve(strict=True)

        if sys.platform == "win32":
            os.startfile(str(path))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        elif sys.platform.startswith("linux"):
            subprocess.Popen(["xdg-open", str(path)])
        else:
            raise NotImplementedError(f"Unsupported platform: {sys.platform}")

    def in_explorer(self) -> None:
        path = self.path.resolve(strict=True)

        if sys.platform == "win32":
            subprocess.Popen(["explorer.exe", "/select,", str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
        elif sys.platform.startswith("linux"):
            subprocess.Popen(["xdg-open", str(path.parent)])
        else:
            raise NotImplementedError(f"Unsupported platform: {sys.platform}")


@dataclass
class Thumbnail:
    path: Path

    def load(self) -> bytes:
        try:
            return self.path.read_bytes()
        except OSError as error:
            raise RuntimeError(f"Cannot read the file ({self.path}): {error}") from error
