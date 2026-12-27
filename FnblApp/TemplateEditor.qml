import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Edits a copy of the templates of one mode; the settings dialog saves it.
ColumnLayout {
    id: root

    required property string placeholders
    required property string builtIn
    property var templates: []
    readonly property int current: combo.currentIndex

    spacing: 10

    function load(list, active) {
        templates = list.map(t => ({ name: t.name, value: t.value }))
        show(Math.max(0, templates.findIndex(t => t.name === active)))
    }

    function show(index) {
        combo.model = templates.map(t => t.name)
        combo.currentIndex = index
        field.text = templates[index].value
    }

    function add() {
        const name = nameField.text.trim()
        if (name === "" || templates.some(t => t.name === name))
            return
        templates.push({ name: name, value: field.text })
        nameField.clear()
        show(templates.length - 1)
    }

    RowLayout {
        ComboBox {
            id: combo
            objectName: "templateCombo"
            Layout.preferredWidth: 200
            onActivated: index => root.show(index)
        }

        Button {
            text: qsTr("Delete")
            enabled: root.current > 0 // "Default" always exists
            onClicked: {
                const index = root.current
                root.templates.splice(index, 1)
                root.show(index - 1)
            }
        }

        Button {
            text: qsTr("Reset")
            enabled: root.current === 0
            onClicked: {
                root.templates[0].value = root.builtIn
                root.show(0)
            }
            ToolTip.visible: hovered
            ToolTip.text: qsTr("Restore the original text of the default template")
        }

        Item {
            Layout.fillWidth: true
        }

        TextField {
            id: nameField
            objectName: "templateName"
            Layout.preferredWidth: 170
            placeholderText: qsTr("Name of a new template")
            maximumLength: 40
            selectByMouse: true
        }

        Button {
            objectName: "templateAdd"
            text: qsTr("Add Copy")
            enabled: nameField.text.trim() !== ""
            onClicked: root.add()
            ToolTip.visible: hovered
            ToolTip.text: qsTr("Add a new template, starting with the text below")
        }
    }

    ScrollView {
        id: scroll
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentWidth: availableWidth

        TextArea {
            id: field
            objectName: "templateText"
            width: scroll.availableWidth
            wrapMode: TextEdit.Wrap
            textFormat: TextEdit.PlainText
            font: settings.fixedFont
            selectByMouse: true
            onTextChanged: {
                if (root.current >= 0 && root.current < root.templates.length)
                    root.templates[root.current].value = text
            }
        }
    }

    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        opacity: 0.7
        text: qsTr("Placeholders: ") + root.placeholders
        textFormat: Text.PlainText
    }
}
