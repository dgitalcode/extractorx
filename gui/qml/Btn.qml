import QtQuick
import QtQuick.Templates as T

// kind: "main" (yellow, one per view), "plain", "quiet"
T.AbstractButton {
    id: root
    property string kind: "plain"
    property string glyph
    property bool danger: false
    implicitHeight: 38
    implicitWidth: row.implicitWidth + (!text ? 20 : kind === "quiet" ? 24 : 30)
    hoverEnabled: true
    opacity: enabled ? 1 : 0.45
    focusPolicy: Qt.TabFocus
    Accessible.name: text
    background: Rectangle {
        radius: 7
        color: root.kind === "main" ? (root.down ? Theme.edgePressed : Theme.edge)
             : root.checked ? Theme.ink
             : root.hovered || root.down ? Theme.hover
             : root.kind === "quiet" ? "transparent" : Theme.raised
        Behavior on color { ColorAnimation { duration: Theme.ms(110) } }
        Rectangle {
            anchors.fill: parent; anchors.margins: -3
            radius: 10; color: "transparent"
            border.width: 2; border.color: Theme.ink
            visible: root.visualFocus
        }
    }
    contentItem: Item {
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            readonly property color tint: root.kind === "main" ? Theme.edgeInk
                : root.checked ? Theme.chrome : root.danger ? Theme.wax : Theme.ink
            Icon { visible: root.glyph; name: root.glyph; color: row.tint; anchors.verticalCenter: parent.verticalCenter }
            Text {
                visible: text
                text: root.text; color: row.tint
                font { family: Theme.text; pixelSize: 15; weight: root.kind === "main" ? Font.Bold : Font.DemiBold }
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
