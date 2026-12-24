import QtQuick
import QtQuick.Templates as T

T.CheckBox {
    id: root
    implicitHeight: 32
    implicitWidth: label.implicitWidth + 30
    focusPolicy: Qt.TabFocus
    indicator: Rectangle {
        x: root.mirrored ? root.width - width : 0
        anchors.verticalCenter: parent.verticalCenter
        width: 20; height: 20; radius: 5
        color: root.checked ? Theme.ink : "transparent"
        border { width: root.visualFocus ? 3 : 2; color: root.visualFocus ? Theme.edge : root.checked ? Theme.ink : Theme.soft }
        Icon { anchors.centerIn: parent; size: 14; name: "check"; color: Theme.chrome; visible: root.checked }
    }
    contentItem: Item {
        Label {
            id: label
            text: root.text
            anchors { left: parent.left; leftMargin: 30; verticalCenter: parent.verticalCenter }
        }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
