import QtQuick
import QtQuick.Layouts

// Right side: everything known about one frame.
Rectangle {
    id: root
    property int row: -1
    property var info: ({})
    signal closed()
    signal pickToggled()
    signal copyAsked()
    color: Theme.chrome
    function reload() { info = row >= 0 ? studio.details(row) : ({}) }
    onRowChanged: reload()
    Connections { target: studio; function onChanged() { root.reload() } }

    Flickable {
        anchors { fill: parent; margins: 16 }
        contentHeight: body.implicitHeight; clip: true
        boundsBehavior: Flickable.StopAtBounds
        ColumnLayout {
            id: body
            width: parent.width
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                Label { text: "" + (root.info.number || ""); font { family: Theme.filmPrint; pixelSize: 26 } Layout.fillWidth: true }
                Btn { kind: "quiet"; glyph: "close"; Accessible.name: studio.t.close; onClicked: root.closed() }
            }
            Rectangle {
                Layout.fillWidth: true; Layout.preferredHeight: width * 0.94
                color: Theme.film
                Image {
                    anchors { fill: parent; margins: 8 }
                    source: root.info.preview || ""; fillMode: Image.PreserveAspectFit; asynchronous: true; mipmap: true
                    Rectangle { anchors.centerIn: parent; z: -1; visible: root.info.seeThrough || false; width: parent.paintedWidth; height: parent.paintedHeight }
                }
            }
            Btn {
                Layout.fillWidth: true
                text: root.info.picked ? studio.t.unpick : studio.t.pick
                onClicked: root.pickToggled()
            }
            Column {
                Layout.fillWidth: true; spacing: 1
                Label { width: parent.width; quiet: true; font.pixelSize: 14; text: studio.t.found_in }
                Label { width: body.width; text: root.info.source || ""; wrapMode: Text.WrapAnywhere }
                Label { width: body.width; text: root.info.place || ""; visible: text }
            }
            Column {
                Layout.fillWidth: true; spacing: 1
                Label { width: parent.width; quiet: true; font.pixelSize: 14; text: studio.t.size }
                Label { width: body.width; text: [root.info.pixels, root.info.format, root.info.weight].filter(Boolean).join(studio.t.comma) }
            }
            Column {
                Layout.fillWidth: true; spacing: 6; visible: !!root.info.text
                Label { width: parent.width; quiet: true; font.pixelSize: 14; text: studio.t.text_inside }
                Label { objectName: "textInside"; width: body.width; wrapMode: Text.Wrap; maximumLineCount: 6; elide: Text.ElideRight; textFormat: Text.PlainText; text: root.info.text || "" }
                Btn { objectName: "copyText"; width: body.width; glyph: "sheet"; text: studio.t.copy_text; onClicked: studio.copyText(root.info.text) }
            }
            Column {
                Layout.fillWidth: true; spacing: 6; visible: colours.count > 0
                Label { width: parent.width; quiet: true; font.pixelSize: 14; text: studio.t.colours }
                Row {
                    Repeater {
                        id: colours
                        model: root.info.colours || []
                        Rectangle {
                            required property string modelData
                            width: body.width / Math.max(1, colours.count); height: 40; color: modelData
                            Accessible.role: Accessible.Button; Accessible.name: modelData
                            TapHandler { onTapped: studio.copyColour(modelData) }
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                        }
                    }
                }
            }
            Column {
                Layout.fillWidth: true; spacing: 4; visible: copies.count > 0
                Label { width: parent.width; quiet: true; font.pixelSize: 14; text: studio.t.same_picture }
                Repeater {
                    id: copies
                    model: root.info.copies || []
                    Label {
                        required property var modelData
                        width: body.width; wrapMode: Text.Wrap
                        text: modelData.number + "   " + modelData.source + (modelData.place ? studio.t.comma + modelData.place : "") + studio.t.comma + modelData.pixels
                    }
                }
                Label { width: body.width; wrapMode: Text.Wrap; text: root.info.version ? studio.t[root.info.version] : ""; quiet: true }
            }
            Btn { objectName: "copyImage"; Layout.fillWidth: true; glyph: "sheet"; text: studio.t.copy_image; onClicked: root.copyAsked() }
            Btn { Layout.fillWidth: true; glyph: "folder"; text: studio.t.show_file; onClicked: studio.openPath(root.info.path) }
        }
    }
}
