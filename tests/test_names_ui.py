"""Clicks through the switch between names and locations, and the template settings."""

from PySide6.QtCore import QObject, QPoint, QPointF, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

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
    assert combo.property("displayText") == "inv"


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
