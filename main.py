
import asyncio, tomllib, argparse, sys
from pathlib import Path
from logging import log, INFO
from pillow_heif import register_heif_opener

from window import Interface
from core.identity import Identity
from core.instances.directory import Directory
from core.logs import Logging

from root import ROOT, BRAND


class Main:
    def __init__(self, identity: Identity):
        self.identity = identity
        self.interface = Interface(
            identity = self.identity
        )

    async def start(self, directory: str | None = None):
        if directory:
            self.interface.open_directory(
                Directory(Path(directory))
            )
        else:
            self.interface.select_directory()
        self.interface.show()


if __name__ == "__main__":
    argparser = argparse.ArgumentParser()
    register_heif_opener()
    if not BRAND.exists():
        sys.exit(1)

    with open(BRAND / "brand.toml", "rb") as branding:
        with open(ROOT / "VERSION", "r") as version:
            identity = Identity(
                PATH = BRAND,
                APP_VERSION = version.read().strip(),
                **tomllib.load(branding)['identity']
            )
    logging = Logging(identity = identity)
    log(INFO, f"Running {identity.APP_NAME} {identity.APP_VERSION}")

    argparser.add_argument("--folder", type=str, default=None)
    arguments = argparser.parse_args()

    main = Main(identity = identity)
    asyncio.run(main.start(directory = arguments.folder))
