
import sys, traceback, platform
from platformdirs import user_log_path
from logging import *

from pathlib import Path
from datetime import datetime

from core.identity import Identity

class Logging:
    def __init__(
        self, identity: Identity,
        directory: Path | None = None, enable_logs: bool = True, handle_crashes: bool = True
    ):
        self.identity = identity
        self.directory = directory if directory is not None else user_log_path(
            appname=self.identity.APP_NAME,
            appauthor=False
        )

        if enable_logs:
            try:
                self.directory.mkdir(exist_ok=True, parents=True)

                basicConfig(
                    level=INFO,
                    filename=self.directory / "latest.log",
                    filemode="w",
                    encoding="utf-8",
                    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S",
                    force=True
                )
            except OSError as error:
                warning(f"Cannot open the log file: {error}")

        if handle_crashes:
            self.crashes = self.directory / "crashes" if enable_logs else Path('crashes')
            sys.excepthook = self.crash_handler

    def crash_handler(self, exc_type, exc_value, exc_traceback):
        now = datetime.now().astimezone()
        timestamp = now.strftime("%Y-%m-%d_%H-%M-%S_%f")
        path = self.crashes / f"{timestamp}.crash"

        report = (
            f"\n======  {self.identity.APP_NAME} Diagnostics  ======\n\nCrash Report\n"
            f"Happened on {self.identity.APP_NAME} {self.identity.APP_VERSION}\n\n"
            f"Timestamp: {datetime.now().isoformat()}\n"
            f"Platform: {platform.platform()}\n"
            f"Architecture: {platform.machine()}\n"
            f"Python: {sys.version}\n\n"
            + "".join(traceback.format_exception(
                exc_type, exc_value, exc_traceback
            ))
        )

        try:
            self.crashes.mkdir(exist_ok=True, parents=True)
            path.write_text(report, encoding="utf-8", errors="backslashreplace")
        except OSError as error:
            warning(f"Cannot write the crash report: {error}")

        try:
            critical(
                "Unhandled exception",
                exc_info=(exc_type, exc_value, exc_traceback)
            )
        finally:
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
