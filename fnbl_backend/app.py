import argparse
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickControls2 import QQuickStyle

from fnbl_backend import __version__
from fnbl_backend.about import About
from fnbl_backend.backend import Backend
from fnbl_backend.content import extract_content
from fnbl_backend.file_manager import file_manager
from fnbl_backend.file_table import FileTableModel
from fnbl_backend.folder_mover import move_folder
from fnbl_backend.llm import create_client
from fnbl_backend.locator import Locator
from fnbl_backend.mover import move_file
from fnbl_backend.prompts import LOCATIONS, NAMES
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
            *([logging.StreamHandler()] if sys.stderr else []),  # none without a console
            RotatingFileHandler(
                DATA_DIR / "app.log", maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
            ),
        ],
    )


def read_list(name: str) -> list[Path]:
    data = sys.stdin.buffer.read() if name == "-" else Path(name).read_bytes()
    return [Path(line) for line in os.fsdecode(data).splitlines() if line]


def run_cli(settings: Settings, file: Path, move: bool, hint: str) -> int:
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
        print(f"{folder}\n{suggestion.reason}")
        if move and folder != file.parent:
            moved = move_folder(file, folder) if file.is_dir() else move_file(file, folder)
            print(f"Moved to {moved}")
    except Exception as error:
        logger.exception("Processing %s failed", file)
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


def run_registration(register: bool) -> int:
    manager = file_manager()
    if manager is None:
        print("No supported file manager found.", file=sys.stderr)
        return 1
    try:
        manager.register() if register else manager.unregister()
    except OSError as error:
        logger.exception("Changing the command of %s failed", manager.name)
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"{'Added to' if register else 'Removed from'} {manager.name}")
    return 0


def run_gui(settings: Settings, files: list[Path] | None = None) -> int:
    """With files, for better names of exactly these ones."""
    QQuickStyle.setStyle("Fusion")

    app = QGuiApplication(sys.argv[:1])
    app.setWindowIcon(QIcon(str(BASE_DIR / "FnblApp/app-icons/AppIcon.png")))
    app.setApplicationName("FNBL")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("Baddonkey")

    tree = TreeModel()
    table = FileTableModel(NAMES if files else settings.mode)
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

    if files:
        backend.open_files(files)
    else:
        source = Path(settings.source_folder) if settings.source_folder else Path.home()
        backend.open_folder(source if source.is_dir() else Path.home())

    view.showMaximized()
    if files:
        view.raise_()  # started by the file manager, which is in front
        view.requestActivate()
        QTimer.singleShot(0, backend.suggest_all)
    result = app.exec()

    stopped = backend.stop()
    del view  # before the objects its QML refers to
    if not stopped:
        # A pending LLM request cannot be aborted. It touches no files, so just leave.
        tika_server.stop()  # os._exit skips atexit
        logging.shutdown()
        os._exit(result)
    return result


def main(files: list[Path] | None = None) -> int:
    """The files are those received from Explorer."""
    setup_logging()

    parser = argparse.ArgumentParser("fnbl-application", description="Files Need Better Locations")
    parser.add_argument("files", nargs="*", type=Path, help="open these files, and suggest better names for them")
    parser.add_argument("--files-from", metavar="LIST", help="like files, one per line in this file, - for standard input")
    parser.add_argument("--register", action="store_true", help="add the command for better names to the menu of the file manager")
    parser.add_argument("--unregister", action="store_true", help="remove it again")
    parser.add_argument("--version", action="version", version=f"FNBL {__version__}")
    parser.add_argument("-f", "--filename", type=Path, help="suggest a location for this file or folder, without GUI")
    parser.add_argument("--move", action="store_true", help="also move the file given by -f")
    parser.add_argument("--hint", default="", help="tell the LLM where the file belongs")
    args = parser.parse_args([] if files else None)
    if args.move and not args.filename:
        parser.error("--move requires --filename")
    if args.register or args.unregister:
        return run_registration(args.register)
    if args.files_from:
        try:
            args.files += read_list(args.files_from)
        except OSError as error:
            parser.error(f"Cannot read {args.files_from}: {error}")
    if args.files and args.filename:
        parser.error("--filename cannot be used together with other files")
    files = files or args.files
    if files:
        # neither folders nor what is gone meanwhile
        files = [file for file in map(Path.absolute, files) if file.is_file()]
        if not files:
            parser.error("None of the files exists")
    elif args.files_from:
        return 0

    logger.info("FNBL %s", __version__)
    settings = Settings(
        DATA_DIR / "settings.json",
        fnbn_path=Path.home() / ".fnbn-application" / "settings.json",
    )
    if args.filename:
        return run_cli(settings, args.filename, args.move, args.hint)
    return run_gui(settings, files)
