import QtQuick
import QtQuick.Layouts

// Left side: the documents, and the way to add more.
Item {
    id: root
    signal addFiles()
    signal addFolder()
    signal openPanel(string name)

    ColumnLayout {
        anchors { fill: parent; margins: 16 }
        spacing: 10

        RowLayout {
            Layout.fillWidth: true; Layout.bottomMargin: 6
            spacing: 11
            Mark { size: 34 }
            Text {
                text: "ExtractorX"
                color: Theme.ink
                font { family: "Barlow"; pixelSize: 24; weight: Font.Bold; letterSpacing: -0.4 }
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignLeft
            }
        }

        Btn { objectName: "addFiles"; Layout.fillWidth: true; implicitHeight: 44; kind: "main"; glyph: "plus"; text: studio.t.add_files; onClicked: root.addFiles() }
        Btn { Layout.fillWidth: true; glyph: "folder"; text: studio.t.add_folder; onClicked: root.addFolder() }

        RowLayout {
            Layout.fillWidth: true; Layout.topMargin: 10
            visible: list.count > 0
            Label { Layout.fillWidth: true; text: studio.t.documents; font { pixelSize: 17; weight: Font.Bold } }
            Btn { visible: studio.busy; implicitHeight: 32; danger: true; text: studio.t.stop; onClicked: studio.stop() }
            Btn { visible: !studio.busy; implicitHeight: 32; kind: "quiet"; text: studio.t.new_sheet; onClicked: studio.newSheet() }
        }

        ListView {
            id: list
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true; spacing: 6
            model: studio.documents
            boundsBehavior: Flickable.StopAtBounds
            add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.ms(200) } }
            onCountChanged: positionViewAtEnd()
            delegate: Rectangle {
                id: doc
                required property int index
                required property string name
                required property string kind
                required property string state
                required property int images
                required property int skipped
                required property string error
                width: ListView.view.width; height: info.implicitHeight + 20
                radius: 7
                color: doc.state === "reading" ? Theme.hover : area.hovered && doc.state === "done" ? Theme.hover : Theme.raised
                Behavior on color { ColorAnimation { duration: Theme.ms(180) } }
                Rectangle {
                    id: tag
                    anchors { left: parent.left; leftMargin: 10; top: parent.top; topMargin: 11 }
                    width: 44; height: 34; radius: 4
                    color: doc.state === "failed" || doc.state === "locked" ? Theme.wax : doc.state === "waiting" ? Theme.line : Theme.film
                    Text {
                        anchors.centerIn: parent; text: doc.kind
                        color: doc.state === "failed" || doc.state === "locked" ? "white" : doc.state === "waiting" ? Theme.ink : Theme.edge
                        font { family: Theme.filmPrint; pixelSize: 15; weight: Font.DemiBold }
                    }
                }
                Column {
                    id: info
                    anchors { left: tag.right; leftMargin: 10; right: parent.right; rightMargin: 10; top: parent.top; topMargin: 10 }
                    spacing: 1
                    Label { width: parent.width; text: doc.name; elide: Text.ElideMiddle }
                    Label {
                        width: parent.width; quiet: true; font.pixelSize: 14; wrapMode: Text.Wrap
                        color: doc.state === "failed" ? (Theme.dark ? "#ff8a80" : "#b3221a") : Theme.soft
                        text: doc.state === "failed" ? doc.error
                            : doc.state === "locked" ? studio.t.locked
                            : doc.state === "waiting" ? studio.t.waiting
                            : doc.state === "stopped" ? studio.t.stopped
                            : doc.state === "done" && !doc.images && !doc.skipped ? studio.t.no_images
                            : studio.t && studio.count("image", doc.images)  // t: follow the language
                              + (doc.skipped ? studio.t.comma + studio.t.unreadable.replace("%1", doc.skipped) : "")
                    }
                    Row {
                        visible: doc.state === "locked"
                        topPadding: 6; spacing: 6
                        Rectangle {
                            width: info.width - open.width - 6; height: 32; radius: 6; color: Theme.chrome
                            border { width: secret.activeFocus ? 2 : 1; color: secret.activeFocus ? Theme.ink : Theme.line }
                            TextInput {
                                id: secret
                                objectName: "password"
                                anchors { left: parent.left; right: parent.right; margins: 8; verticalCenter: parent.verticalCenter }
                                clip: true; color: Theme.ink; echoMode: TextInput.Password; activeFocusOnTab: true
                                Accessible.name: studio.t.password
                                font { family: Theme.text; pixelSize: 15 }
                                onAccepted: { studio.unlock(doc.index, text); clear() }
                                Label { anchors.fill: parent; quiet: true; elide: Text.ElideRight; text: studio.t.password; visible: !secret.text && !secret.activeFocus }
                            }
                        }
                        Btn { id: open; objectName: "unlock"; height: 32; glyph: "check"; Accessible.name: studio.t.unlock; enabled: secret.text !== ""; onClicked: secret.accepted() }
                    }
                }
                HoverHandler { id: area; cursorShape: doc.state === "done" ? Qt.PointingHandCursor : Qt.ArrowCursor }
                TapHandler { onTapped: studio.openDocumentFolder(doc.index) }
            }
        }

        Label { Layout.fillWidth: true; visible: !list.count; quiet: true; font.pixelSize: 14; wrapMode: Text.Wrap; text: studio.t.private }

        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            Btn { kind: "quiet"; glyph: "clock"; text: studio.t.history; onClicked: root.openPanel("history") }
            Item { Layout.fillWidth: true }
            Btn { objectName: "settings"; kind: "quiet"; glyph: "sliders"; text: studio.t.settings; onClicked: root.openPanel("settings") }
        }
    }
}
