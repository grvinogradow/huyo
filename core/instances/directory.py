
import sys, subprocess, logging

from pathlib import Path
from dataclasses import dataclass
from functools import cached_property
from collections.abc import Callable, Iterator

from core.instances.file import File


@dataclass
class Directory:
    path: Path

    @cached_property
    def name(self):
        return self.path.name

    def files(
        self,
        only_media: bool = False,
        recursive: bool = False,
        interrupted: Callable[[], bool] | None = None,
    ) -> Iterator[File]:
        def on_error(error: OSError):
            if (
                isinstance(error, (PermissionError, FileNotFoundError, NotADirectoryError))
                and error.filename and Path(error.filename) != self.path
            ):
                logging.warning(f"Cannot access directory: {error}")
                return
            raise error

        if interrupted and interrupted():
            return

        for root, folders, paths in self.path.walk(on_error=on_error):
            if interrupted and interrupted():
                return
            if not recursive:
                folders.clear()

            for name in paths:
                if interrupted and interrupted():
                    return

                path = root / name
                if path.is_file():
                    file = File(path)
                    if not only_media or file.is_media:
                        yield file

    @property
    def is_valid(self) -> bool:
        return self.path.is_dir()

    def in_explorer(self, wait: bool = True) -> int | None:
        path = self.path.resolve(strict=True)

        match sys.platform:
            case "darwin":
                command = ["open", "-R", str(path)]
            case "win32":
                command = ["explorer", "/select,", str(path)]
            case _:
                command = ["xdg-open", str(path.parent)]

        if wait:
            return subprocess.run(command).returncode
        subprocess.Popen(command)
