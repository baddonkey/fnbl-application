import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root
    objectName: "settingsDialog"

    title: qsTr("Settings")
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(860, parent ? parent.width - 40 : 860)
    height: Math.min(640, parent ? parent.height - 40 : 640)
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    standardButtons: Dialog.Ok | Dialog.Cancel

    onAboutToShow: {
        ollamaUrlField.text = settings.ollamaUrl
        modelNameField.text = settings.modelName
        folderLimitBox.value = settings.folderLimit
        tokenLimitBox.value = settings.tokenLimit
        blacklistField.text = settings.blacklist
        blacklistField.cursorPosition = 0
        const fileManager = backend.fileManager()
        commandBox.visible = fileManager !== ""
        commandBox.text = qsTr("Show \"FNBL: File Needs a Better Name\" in the menu of files (%1)").arg(fileManager)
        commandBox.checked = commandBox.before = backend.fileManagerCommand()
        nameEditor.load(settings.namePrompts, settings.namePrompt)
        locationEditor.load(settings.locationPrompts, settings.locationPrompt)
    }

    onAccepted: {
        settings.save(ollamaUrlField.text, modelNameField.text,
                      nameEditor.templates, locationEditor.templates)
        settings.saveLimits(folderLimitBox.typed(), tokenLimitBox.typed())
        settings.saveBlacklist(blacklistField.text)
        if (commandBox.checked !== commandBox.before)
            backend.setFileManagerCommand(commandBox.checked)
    }

    component LimitBox: SpinBox {
        editable: true
        Layout.preferredWidth: 160
        textFromValue: value => String(value)
        valueFromText: text => parseInt(text) || value
        ToolTip.visible: hovered

        // Also what was typed without leaving the field
        function typed() { return valueFromText(contentItem.text) }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        TabBar {
            id: tabs
            objectName: "settingsTabs"
            Layout.fillWidth: true

            TabButton { text: qsTr("General") }
            TabButton { text: qsTr("Names") }
            TabButton { text: qsTr("Locations") }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: tabs.currentIndex

            ColumnLayout {
                spacing: 10

                Label {
                    text: qsTr("Ollama URL")
                }

                TextField {
                    id: ollamaUrlField
                    Layout.fillWidth: true
                    placeholderText: "http://localhost:11434"
                    selectByMouse: true
                }

                Label {
                    text: qsTr("Model (needs vision support for scans and images)")
                }

                TextField {
                    id: modelNameField
                    Layout.fillWidth: true
                    placeholderText: "qwen3-vl:4b-instruct-q8_0"
                    selectByMouse: true
                }

                Label {
                    text: qsTr("Maximum number of folders per request")
                }

                LimitBox {
                    id: folderLimitBox
                    objectName: "folderLimitBox"
                    from: 50
                    to: 99999
                    stepSize: 50
                    ToolTip.text: qsTr("Larger structures take several requests. Small models choose less reliably from long lists.")
                }

                Label {
                    text: qsTr("Maximum number of tokens (context size)")
                }

                LimitBox {
                    id: tokenLimitBox
                    objectName: "tokenLimitBox"
                    from: 8192
                    to: 262144
                    stepSize: 4096
                    ToolTip.text: qsTr("More tokens need more memory on the computer running Ollama. Only as many as needed are used.")
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    wrapMode: Text.Wrap
                    text: qsTr("Folders to ignore in the targets (separated by commas, * stands for any characters)")
                }

                TextField {
                    id: blacklistField
                    objectName: "blacklistField"
                    Layout.fillWidth: true
                    placeholderText: qsTr("none, e.g. node_modules, cache, .*")
                    selectByMouse: true
                    ToolTip.visible: hovered
                    ToolTip.text: qsTr("The LLM never suggests these folders and their subfolders. You can still choose them yourself.")
                }

                CheckBox {
                    id: commandBox
                    objectName: "commandBox"
                    property bool before: false
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    indicator: CheckIndicator {
                        box: commandBox
                    }
                    ToolTip.visible: hovered
                    ToolTip.text: qsTr("Right-click one or many files there to get better names for them.")
                }

                Item {
                    Layout.fillHeight: true
                }
            }

            TemplateEditor {
                id: nameEditor
                objectName: "nameEditor"
                placeholders: "{creation_date}, {suffix}, {text}, {filename}, {hint}"
                builtIn: settings.builtInPrompt("names")
            }

            TemplateEditor {
                id: locationEditor
                objectName: "locationEditor"
                placeholders: "{structure}, {filename}, {text}, {hint}"
                builtIn: settings.builtInPrompt("locations")
            }
        }
    }
}
