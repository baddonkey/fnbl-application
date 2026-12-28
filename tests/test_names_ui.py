"""Clicks through the switch between names and locations, and the template settings."""

from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QUrl
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from fnbl_backend import __version__
from fnbl_backend.about import WEBSITE
from fnbl_backend.locator import Suggestion
from fnbl_backend.structure import Folder
from tests.test_tree_ui import find_items, ui  # noqa: F401


def click(ui, item, x=None, y=None):
    x = item.width() / 2 if x is None else x
    y = item.height() / 2 if y is None else y
    pos = item.mapToScene(QPointF(x, y))
    QTest.mouseClick(ui.view, Qt.LeftButton, Qt.NoModifier, QPoint(int(pos.x()), int(pos.y())))
    QTest.qWait(500)


def visible(ui, name):
    items = [i for i in find_items(ui.view.contentItem(), name) if i.isVisible()]
    return sorted(items, key=lambda item: item.mapToScene(QPointF()).y())


def type_text(ui, text):
    for key in text:
        QTest.keyClick(ui.view, key)
    QTest.qWait(100)


def test_switch_type_a_name_and_switch_back(ui, tmp_path):  # noqa: F811
    source = tmp_path / "source" / "alpha"
    ui.click(1, 100)
    assert ui.files == ["inner", "alpha.txt"]
    target = tmp_path / "t"
    target.mkdir()
    ui.backend._suggested(source / "alpha.txt", Suggestion(Folder("T", target), "r"))
    table = ui.view.rootObject().findChild(QQuickItem, "tableView")
    click(ui, table, 40, 75)  # select the file
    selection = table.property("selectionModel")
    assert selection.hasSelection()

    click(ui, visible(ui, "namesButton")[0])
    assert ui.table.mode == "names" and selection.hasSelection()
    assert not visible(ui, "keepBox")
    fields = visible(ui, "nameField")
    assert len(fields) == 1 and fields[0].property("text") == "alpha.txt"  # not for the folder

    click(ui, fields[0])
    fields[0].setProperty("cursorPosition", 0)
    type_text(ui, "my-")
    assert ui.table.item_at(1).new_name == "my-alpha.txt"

    click(ui, visible(ui, "locationsButton")[0])
    assert [i.property("text") for i in visible(ui, "openName")] == ["Open new name: my-alpha.txt"]
    assert ui.table.item_at(1).location == "T" and selection.hasSelection()
    assert ui.settings.mode == "locations"


def test_help_menu(ui, monkeypatch):  # noqa: F811
    ui.view.resize(1500, 700)  # the font of the tests is wide
    QTest.qWait(200)
    opened = []
    monkeypatch.setattr("fnbl_backend.about.QDesktopServices.openUrl", lambda url: opened.append(url.toString()))

    def choose(item):
        click(ui, visible(ui, "helpButton")[0])
        click(ui, visible(ui, item)[0])

    choose("manualItem")
    assert opened == [f"{WEBSITE}/blob/v{__version__}/docs/UserManual.md"]

    root = ui.view.rootObject()
    for item, name in (("thirdPartyItem", "thirdPartyDialog"), ("aboutItem", "aboutDialog")):
        choose(item)
        dialog = root.findChild(QObject, name)
        assert dialog.property("opened")
        if name == "thirdPartyDialog":
            assert "Lucide" in visible(ui, "thirdPartyText")[0].property("text")
        dialog.metaObject().invokeMethod(dialog, "close")
        QTest.qWait(300)

    ui.about.openLicenses()
    assert opened[1].startswith("file:") and Path(QUrl(opened[1]).toLocalFile(), "LGPL-3.0.txt").exists()


def test_add_a_name_template_in_the_settings(ui):  # noqa: F811
    dialog = ui.view.rootObject().findChild(QObject, "settingsDialog")
    dialog.metaObject().invokeMethod(dialog, "open")
    QTest.qWait(500)
    tabs = visible(ui, "settingsTabs")[0]
    click(ui, tabs, tabs.width() / 2)
    click(ui, visible(ui, "templateName")[0])
    type_text(ui, "inv")
    click(ui, visible(ui, "templateAdd")[0])
    field = visible(ui, "templateText")[0]
    field.setProperty("text", "invoice prompt")
    dialog.metaObject().invokeMethod(dialog, "accept")
    QTest.qWait(500)

    assert [t["name"] for t in ui.settings.namePrompts] == ["Default", "inv"]
    assert ui.settings.namePrompts[1]["value"] == "invoice prompt"
    assert ui.settings.namePrompts[0]["value"] != "invoice prompt"
    assert [t["name"] for t in ui.settings.locationPrompts] == ["Default"]

    ui.settings.activatePrompt("names", "inv")
    combo = visible(ui, "activeTemplate")[0]
    assert combo.property("displayText") == "Default"  # still locations
    ui.backend.setMode("names")
    QTest.qWait(100)
    boxes = visible(ui, "activeTemplate")  # each mode has its own
    assert [box.property("displayText") for box in boxes] == ["inv"]


def test_change_the_limits_in_the_settings(ui):  # noqa: F811
    dialog = ui.view.rootObject().findChild(QObject, "settingsDialog")
    dialog.metaObject().invokeMethod(dialog, "open")
    QTest.qWait(500)
    assert visible(ui, "tokenLimitBox")[0].property("value") == 65536
    box = visible(ui, "folderLimitBox")[0]
    # typed, but the field was not left
    box.property("contentItem").setProperty("text", "3000")
    dialog.metaObject().invokeMethod(dialog, "accept")
    QTest.qWait(500)
    assert (ui.settings.folderLimit, ui.settings.tokenLimit) == (3000, 65536)


def test_change_the_levels_of_a_target(ui, tmp_path):  # noqa: F811
    from PySide6.QtCore import QUrl

    (tmp_path / "t").mkdir()
    ui.targets.add(QUrl.fromLocalFile(str(tmp_path / "t")))
    ui.backend.targetsMissing.emit()  # opens the dialog
    QTest.qWait(1000)
    box = visible(ui, "levelsBox")[0]
    assert box.property("displayText") == "5"

    def step(x):
        click(ui, box, x)
        return ui.targets.targets[0].levels, box.property("displayText")

    up, down = box.width() - 8, 8
    if step(up)[0] != 6:  # Fusion has both buttons on the right side
        ui.targets.setLevels(0, 5)
        for _ in range(6):
            click(ui, box, box.width() - 8, 6)
    else:
        for _ in range(5):
            step(up)
    assert ui.targets.targets[0].levels == 0 and box.property("displayText") == "All"
    ui.targets.setLevels(0, 3)
    QTest.qWait(100)
    assert box.property("displayText") == "3"


def drag_hint(ui, row, target_y):
    """Drag the handle of the hint in `row` to a height within the table."""
    table = ui.view.rootObject().findChild(QQuickItem, "tableView")
    handle = min(
        visible(ui, "fillHandle"),
        key=lambda h: abs(h.mapToItem(table, QPointF()).y() + table.property("contentY") - row * 52 - 40),
    )
    start = handle.mapToScene(QPointF(5, 5)).toPoint()
    end = QPoint(start.x() - 15, int(table.mapToScene(QPointF(0, target_y)).y()))
    QTest.mousePress(ui.view, Qt.LeftButton, Qt.NoModifier, start)
    for step in range(1, 6):
        QTest.mouseMove(ui.view, start + (end - start) * (step / 5))
        QTest.qWait(30)
    return table, end


def release(ui, position):
    QTest.mouseRelease(ui.view, Qt.LeftButton, Qt.NoModifier, position)
    QTest.qWait(100)


def hints(ui):
    return [ui.table.data(ui.table.index(row, 2)) for row in range(ui.table.rowCount())]


def test_drag_a_hint_down_and_up(ui, tmp_path):  # noqa: F811
    for number in range(5):
        (tmp_path / "source" / "alpha" / f"f{number}.txt").touch()
    ui.click(1, 100)  # inner (folder), alpha.txt, f0 ... f4
    ui.table.setHint(3, "acme")
    QTest.qWait(100)

    _, end = drag_hint(ui, 3, 5 * 52 + 20)
    assert hints(ui) == ["", "", "", "acme", "", "", ""]  # not before the release
    release(ui, end)
    assert hints(ui) == ["", "", "", "acme", "acme", "acme", ""]

    release(ui, drag_hint(ui, 3, 10)[1])
    assert hints(ui) == ["acme"] * 6 + [""]

    # names have their own hints, and folders none
    ui.backend.setMode("names")
    ui.table.setHint(2, "number")
    QTest.qWait(100)
    release(ui, drag_hint(ui, 2, 10)[1])
    assert hints(ui) == ["", "number", "number", "", "", "", ""]


def test_dragging_a_hint_scrolls_long_lists(ui, tmp_path):  # noqa: F811
    for number in range(40):
        (tmp_path / "source" / "beta" / f"f{number:02}.txt").touch()
    ui.click(2, 100)
    ui.table.setHint(1, "acme")
    QTest.qWait(100)
    table, end = drag_hint(ui, 1, ui.view.rootObject().findChild(QQuickItem, "tableView").height() - 3)
    for _ in range(100):
        QTest.qWait(50)
        if table.property("fillTo") == 40:
            break
    release(ui, end)
    assert hints(ui) == [""] + ["acme"] * 40
