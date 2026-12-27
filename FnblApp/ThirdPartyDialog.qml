import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    objectName: "thirdPartyDialog"

    title: qsTr("Third-Party Licenses")
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(860, parent ? parent.width - 40 : 860)
    height: Math.min(640, parent ? parent.height - 40 : 640)
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape

    footer: DialogButtonBox {
        Button {
            text: qsTr("Open License Texts")
            DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
            onClicked: about.openLicenses()
        }
        Button {
            text: qsTr("Close")
            DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
        }
    }

    ScrollView {
        id: scroll
        anchors.fill: parent
        contentWidth: availableWidth

        Label {
            objectName: "thirdPartyText"
            width: scroll.availableWidth
            rightPadding: 16
            wrapMode: Text.Wrap
            textFormat: Text.MarkdownText
            linkColor: palette.link
            text: about.thirdParty
            onLinkActivated: link => about.open(link)
        }
    }
}
