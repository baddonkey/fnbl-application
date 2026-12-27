import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

Dialog {
    id: root

    title: qsTr("Targets")
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(820, parent ? parent.width - 40 : 820)
    height: Math.min(560, parent ? parent.height - 40 : 560)
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    standardButtons: Dialog.Close

    // commits a field which is still being edited
    onAboutToHide: list.forceActiveFocus()

    FolderDialog {
        id: addDialog
        title: qsTr("Select the main folder of a record management system")
        acceptLabel: qsTr("Add")
        onAccepted: targetModel.add(selectedFolder)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: qsTr("Each target is a main folder with its own record management structure. The LLM gets the names of its subfolders down to the chosen level, together with the description. The subfolders are read when adding a target; refresh them after changing folders.")
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 8
            model: targetModel
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}

            Label {
                anchors.centerIn: parent
                visible: list.count === 0
                opacity: 0.7
                text: qsTr("No targets yet. Add the first one below.")
            }

            delegate: Frame {
                id: entry

                required property int index
                required property string name
                required property string path
                required property string description
                required property bool available
                required property string structure
                required property string error
                required property int levels

                width: ListView.view.width - 14

                function commit() {
                    targetModel.edit(index, nameField.text, descriptionField.text)
                    // typing breaks the bindings, so take over what was accepted
                    nameField.text = Qt.binding(() => entry.name)
                    descriptionField.text = Qt.binding(() => entry.description)
                }

                RowLayout {
                    anchors.fill: parent
                    spacing: 10

                    ColumnLayout {
                        Layout.fillWidth: true

                        RowLayout {
                            TextField {
                                id: nameField
                                Layout.preferredWidth: 200
                                text: entry.name
                                placeholderText: qsTr("Name")
                                selectByMouse: true
                                onEditingFinished: entry.commit()
                            }

                            TextField {
                                id: descriptionField
                                Layout.fillWidth: true
                                text: entry.description
                                placeholderText: qsTr("What belongs here? e.g. private insurance and tax documents")
                                selectByMouse: true
                                onEditingFinished: entry.commit()
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            elide: Text.ElideMiddle
                            textFormat: Text.PlainText
                            text: entry.available ? entry.path : qsTr("%1 (not available)").arg(entry.path)
                            color: entry.available ? palette.text : "#e57373"
                            opacity: entry.available ? 0.7 : 1
                        }

                        Label {
                            Layout.fillWidth: true
                            elide: Text.ElideMiddle
                            textFormat: Text.PlainText
                            text: entry.error ? entry.structure + " - " + entry.error : entry.structure
                            color: entry.error ? "#e57373" : palette.text
                            opacity: entry.error ? 1 : 0.7
                        }
                    }

                    Label {
                        text: qsTr("Levels")
                    }

                    SpinBox {
                        objectName: "levelsBox"
                        readonly property int all: 11 // the step after 10
                        Layout.preferredWidth: 90
                        from: 1
                        to: all
                        value: entry.levels === 0 ? all : entry.levels
                        textFromValue: value => value === all ? qsTr("All") : String(value)
                        onValueModified: {
                            targetModel.setLevels(entry.index, value === all ? 0 : value)
                            value = Qt.binding(() => entry.levels === 0 ? all : entry.levels)
                        }
                        ToolTip.visible: hovered
                        ToolTip.text: qsTr("How many levels of subfolders the LLM can choose from. You can always choose deeper ones yourself.")
                    }

                    ToolButton {
                        icon.source: "icons/refresh.svg"
                        icon.color: palette.buttonText
                        onClicked: backend.refreshTarget(entry.index)
                        ToolTip.visible: hovered
                        ToolTip.text: qsTr("Read the subfolders again")
                    }

                    ToolButton {
                        icon.source: "icons/x.svg"
                        icon.color: palette.buttonText
                        onClicked: targetModel.remove(entry.index)
                        ToolTip.visible: hovered
                        ToolTip.text: qsTr("Remove from the list. The folder itself is not touched.")
                    }
                }
            }
        }

        RowLayout {
            Button {
                text: qsTr("Add Target ...")
                onClicked: addDialog.open()
            }

            Button {
                text: qsTr("Refresh All")
                enabled: list.count > 0
                onClicked: backend.refreshAllTargets()
            }
        }
    }
}
