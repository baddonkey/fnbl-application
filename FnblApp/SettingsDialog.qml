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
        nameEditor.load(settings.namePrompts, settings.namePrompt)
        locationEditor.load(settings.locationPrompts, settings.locationPrompt)
    }

    onAccepted: settings.save(ollamaUrlField.text, modelNameField.text,
                              nameEditor.templates, locationEditor.templates)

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
