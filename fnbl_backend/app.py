import argparse
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickControls2 import QQuickStyle

from fnbl_backend import __version__
from fnbl_backend.about import About
from fnbl_backend.backend import Backend
from fnbl_backend.content import extract_content
from fnbl_backend.file_table import FileTableModel
from fnbl_backend.folder_mover import move_folder
from fnbl_backend.llm import create_client
from fnbl_backend.locator import Locator
from fnbl_backend.mover import kept_folder, move_file
from fnbl_backend.prompts import LOCATIONS
from fnbl_backend.settings import Settings
from fnbl_backend.structure_cache import StructureCache
from fnbl_backend.suggest import load_targets
from fnbl_backend.target_model import TargetModel
from fnbl_backend.tika_server import tika_server
from fnbl_backend.treemodel import TreeModel

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path.home() / ".fnbl-application"
STRUCTURES_DIR = DATA_DIR / "structures"
TITLE = f"FNBL - Files Need Better Locations {__version__}"

logger = logging.getLogger(__name__)


def setup_logging():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s:%(lineno)d %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(
                DATA_DIR / "app.log", maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
            ),
        ],
    )


def run_cli(settings: Settings, file: Path, move: bool, keep_folder: bool, hint: str) -> int:
    file = file.resolve()
    if not file.exists():
        print(f"File not found: {file}", file=sys.stderr)
        return 1
    if not settings.targets:
        print("No targets defined yet. Add them in the application first.", file=sys.stderr)
        return 1

    try:
        locator = Locator(
            create_client(settings.ollamaUrl),
            settings.modelName,
            settings.prompt_text(LOCATIONS),
            settings.targets,
            load_targets(StructureCache(STRUCTURES_DIR), settings.targets),
            budget=settings.folderLimit,
            max_context=settings.tokenLimit,
            grouped=True,
        )
        suggestion = locator.suggest(file, extract_content(file), hint)
        if suggestion.folder is None:
            print(f"No suitable folder. {suggestion.reason}")
            return 2
        folder = suggestion.folder.path
        subfolder = kept_folder(file, folder) if keep_folder and not file.is_dir() else ""
        print(f"{folder / subfolder}\n{suggestion.reason}")
        if move and folder / subfolder != file.parent:
            moved = move_folder(file, folder) if file.is_dir() else move_file(file, folder, subfolder)
            print(f"Moved to {moved}")
    except Exception as error:
        logger.exception("Processing %s failed", file)
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


def run_gui(settings: Settings) -> int:
    QQuickStyle.setStyle("Fusion")

    app = QGuiApplication(sys.argv[:1])
    app.setWindowIcon(QIcon(str(BASE_DIR / "FnblApp/app-icons/AppIcon.png")))
    app.setApplicationName("FNBL")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("Baddonkey")

    tree = TreeModel()
    table = FileTableModel(settings.mode)
    targets = TargetModel(settings, StructureCache(STRUCTURES_DIR))
    backend = Backend(tree, table, targets, settings)
    about = About()

    view = QQuickView()
    view.setTitle(TITLE)
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    view.engine().addImportPath(str(BASE_DIR))
    context = view.engine().rootContext()
    context.setContextProperty("treeModel", tree)
    context.setContextProperty("tableModel", table)
    context.setContextProperty("targetModel", targets)
    context.setContextProperty("settings", settings)
    context.setContextProperty("backend", backend)
    context.setContextProperty("about", about)
    view.loadFromModule("FnblApp", "Main")

    if view.status() != QQuickView.Status.Ready:
        for error in view.errors():
            logger.error(error.toString())
        return 1

    source = Path(settings.source_folder) if settings.source_folder else Path.home()
    backend.open_folder(source if source.is_dir() else Path.home())

    view.showMaximized()
    result = app.exec()

    stopped = backend.stop()
    del view  # before the objects its QML refers to
    if not stopped:
        # A pending LLM request cannot be aborted. It touches no files, so just leave.
        tika_server.stop()  # os._exit skips atexit
        logging.shutdown()
        os._exit(result)
    return result


def main() -> int:
    setup_logging()

    parser = argparse.ArgumentParser("fnbl-application", description="Files Need Better Locations")
    parser.add_argument("--version", action="version", version=f"FNBL {__version__}")
    parser.add_argument("-f", "--filename", type=Path, help="suggest a location for this file or folder, without GUI")
    parser.add_argument("--move", action="store_true", help="also move the file given by -f")
    parser.add_argument("--hint", default="", help="tell the LLM where the file belongs")
    parser.add_argument(
        "--keep-folder", action="store_true",
        help="recreate the folder of the file below the suggested one",
    )
    args = parser.parse_args()
    if (args.move or args.keep_folder) and not args.filename:
        parser.error("--move and --keep-folder require --filename")

    logger.info("FNBL %s", __version__)
    settings = Settings(
        DATA_DIR / "settings.json",
        fnbn_path=Path.home() / ".fnbn-application" / "settings.json",
    )
    if args.filename:
        return run_cli(settings, args.filename, args.move, args.keep_folder, args.hint)
    return run_gui(settings)
