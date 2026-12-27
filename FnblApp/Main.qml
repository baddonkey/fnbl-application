import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQml.Models

Page {
    id: page
    width: 1100
    height: 700

    readonly property bool naming: tableModel.mode === "names"

    function selectedRows() {
        return tableView.selectionModel.selectedRows(0).map(index => index.row)
    }

    header: ToolBar {
        RowLayout {
            anchors.fill: parent

            ToolButton {
                icon.color: palette.buttonText
                icon.source: "icons/folder-open.svg"
                text: qsTr("Open Folder")
                onClicked: folderDialog.open()
                ToolTip.visible: hovered
                ToolTip.text: qsTr("Open the top folder to browse for files")
            }

            ToolSeparator {}

            // The two use cases. Folder and selection stay the same when switching.
            ModeButton {
                objectName: "namesButton"
                text: qsTr("Names")
                mode: "names"
                ToolTip.text: qsTr("Give files better names")
            }

            ModeButton {
                objectName: "locationsButton"
                text: qsTr("Locations")
                mode: "locations"
                ToolTip.text: qsTr("Move files and folders to better locations")
            }

            ComboBox {
                objectName: "activeTemplate"
                Layout.preferredWidth: 150
                readonly property var templates: page.naming ? settings.namePrompts : settings.locationPrompts
                readonly property string active: page.naming ? settings.namePrompt : settings.locationPrompt
                model: templates.map(t => t.name)
                function sync() { currentIndex = Math.max(0, templates.findIndex(t => t.name === active)) }
                onModelChanged: sync()
                onActiveChanged: sync()
                Component.onCompleted: sync()
                onActivated: index => settings.activatePrompt(tableModel.mode, templates[index].name)
                ToolTip.visible: hovered
                ToolTip.text: qsTr("Prompt template, edit it in the settings")
            }

            ToolButton {
                visible: !page.naming
                icon.color: palette.buttonText
                icon.source: "icons/library.svg"
                text: qsTr("Targets (%1)").arg(targetModel.count)
                onClicked: targetsDialog.open()
                ToolTip.visible: hovered
                ToolTip.text: qsTr("Choose the main folders the files are moved to")
            }

            ToolSeparator {}

            ToolButton {
                icon.color: palette.buttonText
                icon.source: "icons/cpu-ai.svg"
                text: qsTr("Suggest Selected")
                enabled: tableView.selectionModel.hasSelection
                onClicked: backend.suggest(page.selectedRows())
                ToolTip.visible: hovered
                ToolTip.text: page.naming ? qsTr("Suggest a name for all selected files") : qsTr("Suggest a location for all selected files and folders")
            }

            ToolButton {
                icon.color: palette.buttonText
                icon.source: page.naming ? "icons/rename.svg" : "icons/folder-input.svg"
                text: page.naming ? qsTr("Rename Selected") : qsTr("Move Selected")
                enabled: tableView.selectionModel.hasSelection
                onClicked: page.naming ? backend.rename(page.selectedRows()) : backend.move(page.selectedRows())
                ToolTip.visible: hovered
                ToolTip.text: page.naming ? qsTr("Give all selected files their new name") : qsTr("Move everything selected to its suggested location")
            }

            ToolButton {
                icon.color: palette.buttonText
                icon.source: "icons/undo.svg"
                text: backend.undoText
                enabled: backend.canUndo
                onClicked: backend.undo()
                ToolTip.visible: hovered
                ToolTip.text: qsTr("Undo the last step, no matter in which mode")
            }

            Item {
                Layout.fillWidth: true
            }

            ToolButton {
                icon.color: palette.buttonText
                icon.source: "icons/settings.svg"
                onClicked: settingsDialog.open()
                ToolTip.visible: hovered
                ToolTip.text: qsTr("Settings")
            }

            ToolButton {
                objectName: "helpButton"
                icon.color: palette.buttonText
                icon.source: "icons/help.svg"
                text: qsTr("Help")
                down: pressed || helpMenu.visible
                onClicked: helpMenu.open()

                Menu {
                    id: helpMenu
                    objectName: "helpMenu"
                    y: parent.height
                    x: parent.width - width
                    popupType: Popup.Item

                    MenuItem {
                        objectName: "manualItem"
                        text: qsTr("User Manual")
                        onTriggered: about.open(about.manual)
                    }

                    MenuItem {
                        objectName: "thirdPartyItem"
                        text: qsTr("Third-Party Licenses")
                        onTriggered: thirdPartyDialog.open()
                    }

                    MenuSeparator {}

                    MenuItem {
                        objectName: "aboutItem"
                        text: qsTr("About FNBL")
                        onTriggered: aboutDialog.open()
                    }
                }
            }
        }
    }

    footer: ToolBar {
        Label {
            anchors.fill: parent
            leftPadding: 10
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideMiddle
            text: backend.message
            textFormat: Text.PlainText
        }
    }

    Shortcut {
        sequences: [StandardKey.Refresh]
        onActivated: backend.refresh()
    }

    FolderDialog {
        id: folderDialog
        title: qsTr("Select a folder")
        acceptLabel: qsTr("Select")
        onAccepted: backend.openFolder(selectedFolder)
    }

    FolderDialog {
        id: locationDialog
        property int targetRow: -1
        title: qsTr("Select a folder inside of one of the targets")
        acceptLabel: qsTr("Select")
        onAccepted: backend.chooseLocation(targetRow, selectedFolder)
    }

    SettingsDialog {
        id: settingsDialog
    }

    TargetsDialog {
        id: targetsDialog
    }

    AboutDialog {
        id: aboutDialog
    }

    ThirdPartyDialog {
        id: thirdPartyDialog
    }

    Dialog {
        id: progressDialog
        title: qsTr("Please wait")
        width: 420
        anchors.centerIn: parent
        modal: true
        focus: true
        closePolicy: Popup.NoAutoClose
        visible: backend.running

        ColumnLayout {
            width: parent.width
            spacing: 20

            Label {
                Layout.fillWidth: true
                elide: Text.ElideMiddle
                text: backend.status
                textFormat: Text.PlainText
            }

            ProgressBar {
                Layout.fillWidth: true
                from: 0
                to: 100
                value: backend.progress
                indeterminate: backend.progress === 0
            }

            Button {
                Layout.alignment: Qt.AlignHCenter
                text: qsTr("Cancel")
                onClicked: backend.cancel()
            }
        }
    }

    Connections {
        target: backend

        function onFolderOpened(index) {
            treeView.expandToIndex(index)
            Qt.callLater(() => treeView.selectionModel.setCurrentIndex(
                index, ItemSelectionModel.ClearAndSelect))
        }

        function onTargetsMissing() {
            targetsDialog.open()
        }

        function onTreeReloaded() {
            Qt.callLater(function () {
                treeView.expand(0)
                treeView.selectionModel.setCurrentIndex(
                    treeView.index(0, 0), ItemSelectionModel.ClearAndSelect)
            })
        }
    }

    SplitView {
        anchors.fill: parent
        orientation: Qt.Horizontal

        handle: Rectangle {
            implicitWidth: 6
            color: SplitHandle.pressed ? "#5294d6" : SplitHandle.hovered ? "#a0a0a0" : palette.mid
        }

        Rectangle {
            SplitView.preferredWidth: 280
            SplitView.minimumWidth: 150
            SplitView.maximumWidth: 600
            color: palette.base

            TreeView {
                id: treeView
                objectName: "treeView"
                anchors.fill: parent
                anchors.margins: 10
                clip: true
                model: treeModel
                pointerNavigationEnabled: false // done by the delegate
                boundsBehavior: Flickable.StopAtBounds
                columnWidthProvider: () => treeView.width
                onWidthChanged: forceLayout()
                onExpanded: row => backend.treeNodeExpanded(treeView.index(row, 0))
                ScrollBar.vertical: ScrollBar {}

                selectionModel: ItemSelectionModel {
                    model: treeModel
                    onCurrentChanged: current => {
                        if (current.valid) {
                            tableView.selectionModel.clear()
                            tableView.selectionAnchorRow = -1
                            backend.treeNodeSelected(current)
                        }
                    }
                }

                delegate: Rectangle {
                    id: node

                    required property bool expanded
                    required property bool hasChildren
                    required property int depth
                    required property int row
                    required property bool current
                    required property var model

                    implicitWidth: 280
                    implicitHeight: 32
                    color: current ? palette.highlight : palette.base

                    // One handler for the arrow and the name: with a second one on the
                    // arrow, clicks on the arrow reach neither of them.
                    TapHandler {
                        function onArrow(eventPoint) {
                            return node.hasChildren && eventPoint.position.x < name.x
                        }

                        onTapped: eventPoint => {
                            if (onArrow(eventPoint))
                                treeView.toggleExpanded(node.row)
                            else
                                treeView.selectionModel.setCurrentIndex(
                                    treeView.index(node.row, 0), ItemSelectionModel.ClearAndSelect)
                        }
                        onDoubleTapped: eventPoint => {
                            if (!onArrow(eventPoint))
                                treeView.toggleExpanded(node.row)
                        }
                    }

                    Label {
                        x: 4 + node.depth * 18
                        width: 24
                        height: parent.height
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        visible: node.hasChildren
                        text: node.expanded ? "▼" : "▶"
                        font.pixelSize: 11
                        color: node.current ? palette.highlightedText : palette.text
                    }

                    Label {
                        id: name
                        x: 30 + node.depth * 18
                        width: parent.width - x - 4
                        height: parent.height
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                        text: node.model.display ?? ""
                        textFormat: Text.PlainText
                        font.pixelSize: 14
                        color: node.current ? palette.highlightedText : palette.text
                    }
                }
            }
        }

        Rectangle {
            SplitView.fillWidth: true
            color: palette.base

            ColumnLayout {
                id: tableLayout
                anchors.fill: parent
                anchors.margins: 12
                spacing: 0

                HorizontalHeaderView {
                    Layout.fillWidth: true
                    syncView: tableView
                    clip: true
                }

                TableView {
                    id: tableView
                    objectName: "tableView"

                    property int selectionAnchorRow: -1
                    readonly property int actionsWidth: 270
                    // The rows a hint is being dragged over
                    property int fillFrom: -1
                    property int fillTo: -1

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: tableModel
                    boundsBehavior: Flickable.StopAtBounds
                    acceptedButtons: Qt.NoButton
                    selectionBehavior: TableView.SelectRows
                    selectionMode: TableView.ExtendedSelection
                    pointerNavigationEnabled: false
                    selectionModel: ItemSelectionModel {
                        model: tableModel
                    }
                    ScrollBar.vertical: ScrollBar {}

                    columnWidthProvider: column => {
                        const available = Math.max(200, width - actionsWidth)
                        return [available * 0.28, available * 0.24, available * 0.48, actionsWidth][column]
                    }
                    onWidthChanged: forceLayout()

                    Keys.onPressed: event => {
                        if (event.matches(StandardKey.SelectAll)) {
                            for (let row = 0; row < rows; ++row)
                                selectionModel.select(index(row, 0),
                                    ItemSelectionModel.Select | ItemSelectionModel.Rows)
                            event.accepted = true
                        }
                    }

                    function selectRow(row, modifiers) {
                        const ctrl = modifiers & Qt.ControlModifier
                        const shift = modifiers & Qt.ShiftModifier
                        forceActiveFocus()

                        if (shift && selectionAnchorRow >= 0) {
                            if (!ctrl)
                                selectionModel.clearSelection()
                            const last = Math.max(selectionAnchorRow, row)
                            for (let r = Math.min(selectionAnchorRow, row); r <= last; ++r)
                                selectionModel.select(index(r, 0),
                                    ItemSelectionModel.Select | ItemSelectionModel.Rows)
                        } else {
                            selectionModel.select(index(row, 0),
                                (ctrl ? ItemSelectionModel.Toggle : ItemSelectionModel.ClearAndSelect)
                                | ItemSelectionModel.Rows)
                            selectionAnchorRow = row
                        }
                    }

                    delegate: Rectangle {
                        id: cell

                        required property int row
                        required property int column
                        required property bool selected
                        required property string filename
                        required property string location
                        required property string note
                        required property bool failed
                        required property bool movable
                        required property bool keepFolder
                        required property bool canKeepFolder
                        required property string hint
                        required property bool isFolder
                        required property string newName
                        required property string nameNote
                        required property bool nameFailed
                        required property bool renamable

                        readonly property color textColor: selected ? palette.highlightedText : palette.text

                        implicitWidth: 160
                        implicitHeight: 52
                        color: selected ? palette.highlight : palette.base

                        TapHandler {
                            id: rowTapHandler
                            enabled: cell.column === 0 || (cell.column === 2 && (!page.naming || cell.isFolder))

                            function onCheckBox(eventPoint) {
                                return keepBox.visible && eventPoint.position.x >= keepBox.x
                            }

                            onTapped: eventPoint => {
                                if (!onCheckBox(eventPoint))
                                    tableView.selectRow(cell.row, point.modifiers)
                            }
                            onDoubleTapped: eventPoint => {
                                if (!onCheckBox(eventPoint))
                                    backend.openFile(cell.row)
                            }
                        }

                        HoverHandler {
                            id: hover
                        }

                        ToolTip.delay: 600
                        ToolTip.visible: hover.hovered && (column === 0 || column === 2) && !keepBox.hovered
                        ToolTip.text: page.naming ? (column === 2 && nameNote ? newName + "\n" + nameNote : filename)
                            : column === 0 || !note ? filename : location + "\n" + note

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: 1
                            color: Qt.alpha(palette.text, 0.25)
                        }

                        // Column 0: filename, with an icon to open folders
                        ToolButton {
                            id: folderIcon
                            visible: cell.column === 0 && cell.isFolder
                            anchors.verticalCenter: parent.verticalCenter
                            x: 6
                            width: 28
                            icon.source: "icons/folder.svg"
                            icon.color: cell.textColor
                            icon.width: 18
                            icon.height: 18
                            onClicked: backend.openFile(cell.row)
                        }

                        Column {
                            visible: cell.column === 0
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: cell.isFolder ? 38 : 10
                            anchors.rightMargin: 10

                            Label {
                                width: parent.width
                                elide: Text.ElideMiddle
                                text: cell.filename
                                textFormat: Text.PlainText
                                color: cell.textColor
                            }

                            // Reminds of a name which was not accepted yet
                            Label {
                                objectName: "openName"
                                width: parent.width
                                visible: !page.naming && cell.renamable
                                elide: Text.ElideMiddle
                                text: qsTr("Open new name: %1").arg(cell.newName)
                                textFormat: Text.PlainText
                                font.pixelSize: 11
                                color: cell.selected ? cell.textColor : "#ffb74d"
                            }
                        }

                        // Column 1: hint for the LLM
                        TextField {
                            id: hintField
                            objectName: "hintField"
                            visible: cell.column === 1 && !(page.naming && cell.isFolder)
                            anchors.fill: parent
                            anchors.margins: 8
                            readonly property bool filling: tableView.fillFrom >= 0
                                && cell.row >= Math.min(tableView.fillFrom, tableView.fillTo)
                                && cell.row <= Math.max(tableView.fillFrom, tableView.fillTo)

                            Rectangle {
                                anchors.fill: parent
                                visible: hintField.filling
                                color: Qt.alpha(palette.highlight, 0.25)
                                border.color: palette.highlight
                                border.width: 2
                            }

                            // Only the look, FillArea does the work
                            Rectangle {
                                objectName: "fillHandle"
                                visible: cell.hint !== ""
                                x: parent.width - 6
                                y: parent.height - 6
                                width: 10
                                height: 10
                                color: palette.highlight
                                border.color: palette.base

                                HoverHandler {
                                    id: handleHover
                                    margin: 5
                                    cursorShape: Qt.SizeVerCursor
                                }
                                ToolTip.visible: handleHover.hovered && tableView.fillFrom < 0
                                ToolTip.text: qsTr("Drag up or down to copy the hint to other rows")
                            }

                            placeholderText: page.naming ? qsTr("optional, e.g. use the invoice number") : qsTr("optional, e.g. client Acme")
                            selectByMouse: true
                            maximumLength: 300
                            onTextEdited: tableModel.setHint(cell.row, text)

                            // No binding: typing would break it, and the cells get reused
                            Component.onCompleted: show()
                            function show() {
                                text = cell.hint
                                cursorPosition = 0
                            }
                            Connections {
                                target: cell
                                function onHintChanged() {
                                    if (hintField.text !== cell.hint)
                                        hintField.show()
                                }
                            }
                        }

                        // Column 2, names: the new name, also without a suggestion
                        ColumnLayout {
                            visible: cell.column === 2 && page.naming && !cell.isFolder
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            anchors.topMargin: 3
                            anchors.bottomMargin: 3
                            spacing: 0

                            TextField {
                                id: nameField
                                objectName: "nameField"
                                Layout.fillWidth: true
                                selectByMouse: true
                                font.bold: cell.renamable
                                onTextEdited: tableModel.setNewName(cell.row, text)

                                Component.onCompleted: show()
                                function show() {
                                    text = cell.newName
                                    cursorPosition = 0
                                }
                                Connections {
                                    target: cell
                                    function onNewNameChanged() {
                                        // an emptied field stays empty while typing
                                        if (nameField.text !== cell.newName
                                                && !(nameField.activeFocus && nameField.text === ""))
                                            nameField.show()
                                    }
                                }
                                onActiveFocusChanged: if (!activeFocus && text === "") show()
                            }

                            Label {
                                Layout.fillWidth: true
                                visible: text !== ""
                                elide: Text.ElideRight
                                text: cell.nameNote
                                textFormat: Text.PlainText
                                font.pixelSize: 11
                                opacity: cell.nameFailed ? 1 : 0.7
                                color: cell.nameFailed && !cell.selected ? "#e57373" : cell.textColor
                            }
                        }

                        // Column 2, locations: suggested location and the reason
                        ColumnLayout {
                            visible: cell.column === 2 && !page.naming
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: keepBox.visible ? keepBox.width + 16 : 10
                            anchors.topMargin: 6
                            anchors.bottomMargin: 6
                            spacing: 0

                            Label {
                                Layout.fillWidth: true
                                visible: text !== ""
                                elide: Text.ElideMiddle
                                text: cell.location.split("/").join(" › ")
                                textFormat: Text.PlainText
                                font.bold: cell.movable
                                color: cell.textColor
                            }

                            Label {
                                Layout.fillWidth: true
                                visible: text !== ""
                                elide: Text.ElideRight
                                text: cell.note
                                textFormat: Text.PlainText
                                font.pixelSize: 11
                                opacity: cell.failed ? 1 : 0.7
                                color: cell.failed && !cell.selected ? "#e57373" : cell.textColor
                            }
                        }

                        CheckBox {
                            id: keepBox
                            objectName: "keepBox"
                            visible: cell.column === 2 && !page.naming && cell.canKeepFolder
                            anchors.right: parent.right
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("Keep folder")
                            palette.windowText: cell.textColor
                            checked: cell.keepFolder

                            // The one of the style is filled even if it is not checked
                            indicator: Rectangle {
                                x: keepBox.leftPadding
                                anchors.verticalCenter: parent.verticalCenter
                                implicitWidth: 15
                                implicitHeight: 15
                                radius: 3
                                color: "transparent"
                                border.color: cell.textColor

                                Text {
                                    anchors.centerIn: parent
                                    visible: keepBox.checked
                                    text: "✓"
                                    font.pixelSize: 13
                                    font.bold: true
                                    color: cell.textColor
                                }
                            }

                            onToggled: {
                                // for a selected row it counts for the whole selection
                                backend.keepFolder(cell.selected ? page.selectedRows() : [cell.row], checked)
                                checked = Qt.binding(() => cell.keepFolder)
                            }
                            ToolTip.visible: hovered
                            ToolTip.text: qsTr("Move the file into a folder with the same name as its current one, below the suggested location")
                        }

                        // Column 3: actions
                        RowLayout {
                            visible: cell.column === 3 && !(page.naming && cell.isFolder)
                            anchors.fill: parent
                            anchors.margins: 8

                            ToolButton {
                                Layout.preferredWidth: 32
                                Layout.fillHeight: true
                                icon.source: "icons/x.svg"
                                icon.color: cell.textColor
                                icon.width: 18
                                icon.height: 18
                                enabled: page.naming ? cell.renamable || cell.nameNote !== "" : cell.location !== ""
                                opacity: enabled ? 1 : 0.4
                                onClicked: backend.discard(cell.row)
                                ToolTip.visible: hovered
                                ToolTip.text: qsTr("Discard the suggestion")
                            }

                            ActionButton {
                                text: qsTr("Suggest")
                                tint: "#1565c0"
                                light: "#e3f2fd"
                                onClicked: backend.suggest([cell.row])
                            }

                            ActionButton {
                                text: page.naming ? qsTr("Rename") : qsTr("Move")
                                tint: "#2e7d32"
                                light: "#e8f5e9"
                                enabled: page.naming ? cell.renamable : cell.movable
                                onClicked: page.naming ? backend.rename([cell.row]) : backend.move([cell.row])
                            }

                            ToolButton {
                                visible: !page.naming
                                Layout.preferredWidth: 32
                                Layout.fillHeight: true
                                icon.source: "icons/folder-open.svg"
                                icon.color: cell.textColor
                                icon.width: 18
                                icon.height: 18
                                enabled: targetModel.count > 0
                                opacity: enabled ? 1 : 0.4
                                onClicked: {
                                    locationDialog.targetRow = cell.row
                                    locationDialog.currentFolder = backend.locationUrl(cell.row)
                                    locationDialog.open()
                                }
                                ToolTip.visible: hovered
                                ToolTip.text: qsTr("Choose another folder")
                            }
                        }
                    }
                }
            }

            FillArea {
                table: tableView
                x: tableLayout.x + tableView.x
                y: tableLayout.y + tableView.y
                width: tableView.width
                height: tableView.height
            }
        }
    }

    // Drags a hint over other rows. It lies above the table, as a row which is
    // scrolled out of sight would take the running drag with it.
    component FillArea: MouseArea {
        id: fillArea
        required property TableView table

        preventStealing: true

        function cellAt(x, y) {
            return table.cellAtPosition(mapToItem(table.contentItem, x, y), true)
        }

        function update() {
            const y = Math.max(0, Math.min(height - 1, mouseY))
            const row = cellAt(5, y).y
            table.fillTo = row >= 0 ? row : table.rows - 1 // below the last row
        }

        onPressed: mouse => {
            // the handle reaches over the corner of its field, but not over its cell
            const cell = cellAt(mouse.x, mouse.y)
            const item = cell.x === 1 ? table.itemAtCell(cell) : null
            const p = item ? mapToItem(item, mouse.x, mouse.y) : null
            if (!item || item.hint === "" || (page.naming && item.isFolder)
                    || p.x < item.width - 20 || p.y < item.height - 20) {
                mouse.accepted = false // for the table below
                return
            }
            table.fillTo = cell.y
            table.fillFrom = cell.y
        }
        onPositionChanged: if (table.fillFrom >= 0) update()
        onReleased: {
            if (table.fillFrom >= 0 && table.fillTo !== table.fillFrom)
                tableModel.fillHint(table.fillFrom, table.fillTo)
            table.fillFrom = -1
        }
        onCanceled: table.fillFrom = -1

        Timer {
            readonly property int direction: fillArea.mouseY < 15 ? -1
                : fillArea.mouseY > fillArea.height - 15 ? 1 : 0
            interval: 30
            repeat: true
            running: fillArea.table.fillFrom >= 0 && direction !== 0
            onTriggered: {
                const end = Math.max(0, fillArea.table.contentHeight - fillArea.table.height)
                fillArea.table.contentY = Math.max(0, Math.min(end,
                    fillArea.table.contentY + direction * 14))
                fillArea.update()
            }
        }
    }

    component ModeButton: ToolButton {
        id: modeButton
        required property string mode
        readonly property bool active: tableModel.mode === mode

        font.bold: active
        onClicked: backend.setMode(mode)
        ToolTip.visible: hovered

        background: Rectangle {
            radius: 4
            color: modeButton.active ? modeButton.palette.highlight
                : modeButton.hovered ? Qt.alpha(modeButton.palette.highlight, 0.3) : "transparent"
            border.color: Qt.alpha(modeButton.palette.highlight, 0.6)
        }

        contentItem: Text {
            text: modeButton.text
            font: modeButton.font
            color: modeButton.active ? modeButton.palette.highlightedText : modeButton.palette.buttonText
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }

    component ActionButton: Button {
        id: action
        required property color tint
        required property color light

        Layout.fillWidth: true
        Layout.fillHeight: true
        hoverEnabled: true

        background: Rectangle {
            radius: 5
            visible: action.enabled
            color: action.down ? action.tint : action.hovered ? Qt.darker(action.light, 1.12) : action.light
            border.color: Qt.alpha(action.tint, 0.5)
        }

        contentItem: Text {
            text: action.text
            color: !action.enabled ? Qt.alpha(action.palette.text, 0.35) : action.down ? "#ffffff" : action.tint
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }
}
