import QtQuick
import QtQuick.Controls

// The one of the style is filled even if it is not checked, and barely visible in dark mode
Item {
    id: root
    required property CheckBox box

    x: box.leftPadding
    anchors.verticalCenter: parent ? parent.verticalCenter : undefined
    implicitWidth: 15
    implicitHeight: 15

    Rectangle {
        anchors.fill: parent
        radius: 3
        color: "transparent"
        border.color: root.box.visualFocus ? root.box.palette.highlight : root.box.palette.text
        border.width: root.box.visualFocus ? 2 : 1
    }

    Text {
        anchors.centerIn: parent
        visible: root.box.checked
        text: "✓"
        font.pixelSize: 13
        font.bold: true
        color: root.box.palette.text
    }
}
