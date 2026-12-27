import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    objectName: "aboutDialog"

    title: qsTr("About FNBL")
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: 460
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    standardButtons: Dialog.Close

    RowLayout {
        width: parent.width
        spacing: 20

        Image {
            Layout.alignment: Qt.AlignTop
            source: "app-icons/AppIcon.png"
            sourceSize: Qt.size(96, 96)
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 10

            Label {
                font.pixelSize: 20
                font.bold: true
                text: "FNBL " + about.version
            }

            Label {
                text: qsTr("Files Need Better Locations")
            }

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: qsTr("Suggests better names and better locations for your files with the help of a LLM. This is a very early alpha version.")
            }

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: qsTr("Copyright © 2026 baddonkey. MIT License, without any warranty.")
            }

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                textFormat: Text.StyledText
                linkColor: palette.link
                text: "<a href='" + about.website + "'>" + about.website + "</a>"
                onLinkActivated: link => about.open(link)
                HoverHandler { cursorShape: Qt.PointingHandCursor }
            }
        }
    }
}
