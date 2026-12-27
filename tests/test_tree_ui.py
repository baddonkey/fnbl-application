"""Clicks through the real UI."""

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtQuick import QQuickItem, QQuickView
from PySide6.QtTest import QTest

from fnbl_backend.about import About
from fnbl_backend.backend import Backend
from fnbl_backend.file_table import FileTableModel
from fnbl_backend.locator import Suggestion
from fnbl_backend.settings import Settings
from fnbl_backend.structure import Folder
from fnbl_backend.structure_cache import StructureCache
from fnbl_backend.target_model import TargetModel
from fnbl_backend.treemodel import TreeModel

ROW_HEIGHT = 32
ROOT, ALPHA, INNER = range(3)


class Ui:
    def __init__(self, tmp_path: Path):
        settings = Settings(tmp_path / "settings.json")
        self.tree, self.table = TreeModel(), FileTableModel()
        self.targets = TargetModel(settings, StructureCache(tmp_path / "structures"))
        self.backend = Backend(self.tree, self.table, self.targets, settings)
        self.settings = settings
        self.about = About()
        self.view = QQuickView()
        self.view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.view.engine().addImportPath(str(Path(__file__).parent.parent))
        context = self.view.engine().rootContext()
        for name, value in {
            "treeModel": self.tree,
            "tableModel": self.table,
            "targetModel": self.targets,
            "settings": settings,
            "backend": self.backend,
            "about": self.about,
        }.items():
            context.setContextProperty(name, value)
        self.view.loadFromModule("FnblApp", "Main")
        assert self.view.status() == QQuickView.Status.Ready
        self.view.resize(1100, 700)
        self.view.show()
        self.tree_view = self.view.rootObject().findChild(QQuickItem, "treeView")

    def click(self, row: int, x: int, double=False):
        pos = self.tree_view.mapToScene(QPointF(x, row * ROW_HEIGHT + ROW_HEIGHT / 2))
        action = QTest.mouseDClick if double else QTest.mouseClick
        action(self.view, Qt.LeftButton, Qt.NoModifier, QPoint(int(pos.x()), int(pos.y())))
        QTest.qWait(600)  # longer than a double click, so clicks stay separate

    def click_arrow(self, row: int, depth: int):
        self.click(row, 4 + depth * 18 + 12)

    @property
    def rows(self) -> int:
        return self.tree_view.property("rows")

    @property
    def files(self) -> list[str]:
        return [self.table.filenameAt(row) for row in range(self.table.rowCount())]


@pytest.fixture
def ui(tmp_path, qt_app):
    source = tmp_path / "source"
    (source / "alpha" / "inner").mkdir(parents=True)
    (source / "beta").mkdir()
    for folder in ("alpha", "alpha/inner", "beta"):
        (source / folder / f"{Path(folder).name}.txt").touch()
    ui = Ui(tmp_path)
    ui.backend.open_folder(source)
    QTest.qWait(300)
    yield ui
    ui.view.close()
    ui.view.deleteLater()
    QTest.qWait(50)


def test_browse_into_nested_folder(ui):
    assert ui.rows == 3
    ui.click(ALPHA, 100)
    assert ui.files == ["inner", "alpha.txt"]

    ui.click_arrow(ALPHA, depth=1)
    assert ui.rows == 4
    ui.click(INNER, 100)
    assert ui.files == ["inner.txt"]

    ui.click_arrow(ALPHA, depth=1)
    assert ui.rows == 3


def test_double_click_expands(ui):
    ui.click(ALPHA, 100, double=True)
    assert ui.rows == 4


def find_items(item, name):
    found = [item] if item.objectName() == name else []
    for child in item.childItems():
        found += find_items(child, name)
    return found


def test_keep_folder_applies_to_the_selection(ui, tmp_path):
    source, target = tmp_path / "source" / "beta", tmp_path / "target"
    target.mkdir()
    for name in ("x.txt", "y.txt"):
        (source / name).touch()
    ui.click(2, 100)
    assert ui.files == ["beta.txt", "x.txt", "y.txt"]
    for name in ui.files:
        ui.backend._suggested(source / name, Suggestion(Folder("T", target), "r"))

    table_view = ui.view.rootObject().findChild(QQuickItem, "tableView")

    def click(item, x, y, modifiers=Qt.NoModifier):
        pos = item.mapToScene(QPointF(x, y))
        QTest.mouseClick(ui.view, Qt.LeftButton, modifiers, QPoint(int(pos.x()), int(pos.y())))
        QTest.qWait(600)

    def kept():
        return [ui.table.item_at(row).keep_folder for row in range(3)]

    def box(row):
        boxes = [b for b in find_items(table_view, "keepBox") if b.isVisible()]
        return sorted(boxes, key=lambda b: b.mapToScene(QPointF()).y())[row]

    click(table_view, 40, 20)
    click(table_view, 40, 20 + 53, Qt.ControlModifier)
    click(box(0), 10, 10)
    assert kept() == [True, True, False]
    click(box(2), 10, 10)  # not selected: only this row
    assert kept() == [True, True, True]
    click(box(1), 10, 10)  # the selection is still there
    assert kept() == [False, False, True]
    assert [b.property("checked") for b in (box(0), box(1), box(2))] == kept()
    ui.view.grabWindow().save(str(tmp_path / "keep.png"))


def test_typing_a_hint(ui, tmp_path):
    for name in ("x.txt", "y.txt"):
        (tmp_path / "source" / "beta" / name).touch()
    ui.click(2, 100)
    table_view = ui.view.rootObject().findChild(QQuickItem, "tableView")
    fields = [f for f in find_items(table_view, "hintField") if f.isVisible()]
    field = min(fields, key=lambda f: f.mapToScene(QPointF()).y())
    pos = field.mapToScene(QPointF(20, 15))
    QTest.mouseClick(ui.view, Qt.LeftButton, Qt.NoModifier, QPoint(int(pos.x()), int(pos.y())))
    for key in "acme":
        QTest.keyClick(ui.view, key)
    QTest.keyClick(ui.view, Qt.Key_Home)
    QTest.keyClick(ui.view, "x")
    QTest.keyClick(ui.view, "y")  # the cursor must not jump
    QTest.qWait(100)
    assert [ui.table.item_at(row).hint for row in range(3)] == ["xyacme", "", ""]

    ui.backend.refresh()  # keeps the hint and shows it again
    QTest.qWait(200)
    shown = [f.property("text") for f in find_items(table_view, "hintField") if f.isVisible()]
    assert sorted(shown) == ["", "", "xyacme"]


def test_double_click_on_a_listed_folder_opens_it(ui):
    ui.click(ALPHA, 100)
    assert ui.files == ["inner", "alpha.txt"]
    table_view = ui.view.rootObject().findChild(QQuickItem, "tableView")
    pos = table_view.mapToScene(QPointF(80, 20))
    QTest.mouseDClick(ui.view, Qt.LeftButton, Qt.NoModifier, QPoint(int(pos.x()), int(pos.y())))
    QTest.qWait(600)
    assert ui.files == ["inner.txt"] and ui.rows == 4
