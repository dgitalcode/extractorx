import QtQuick

// Short message with, when it helps, a button to open the result.
Rectangle {
    id: root
    property string message
    property string kind
    property string path
    function show(text, what, target) { message = text; kind = what; path = target; opacity = 1; timer.restart() }
    width: Math.min(row.implicitWidth + 36, parent.width - 60); height: 54; radius: 10
    color: Theme.film; opacity: 0; visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: Theme.ms(180) } }
    Row {
        id: row
        anchors.centerIn: parent; spacing: 14
        Icon { name: root.kind === "problem" ? "warning" : "check"; color: Theme.edge; size: 20; anchors.verticalCenter: parent.verticalCenter }
        Text {
            text: root.message; color: "white"; anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, root.parent.width - 280); elide: Text.ElideRight
            font { family: Theme.text; pixelSize: 16; weight: Font.DemiBold }
        }
        Btn { visible: root.path; height: 34; text: studio.t.open_folder; anchors.verticalCenter: parent.verticalCenter; onClicked: { studio.openPath(root.path); root.opacity = 0 } }
    }
    HoverHandler { id: over }
    Timer { id: timer; interval: (root.kind === "problem" ? 9000 : 6000) * Math.max(1, Theme.tempo); running: root.opacity === 1 && !over.hovered; onTriggered: root.opacity = 0 }
}
