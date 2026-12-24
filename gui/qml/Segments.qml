import QtQuick

// One choice out of a few. options: [{ key, label }]
Rectangle {
    id: root
    property var options: []
    property string value
    signal chosen(string key)
    implicitWidth: row.implicitWidth + 6
    implicitHeight: 38
    radius: 7
    color: Theme.raised
    Row {
        id: row
        x: 3; y: 3
        spacing: 2
        Repeater {
            model: root.options
            Btn {
                required property var modelData
                kind: "quiet"
                height: 32
                text: modelData.label
                checked: root.value === modelData.key
                onClicked: root.chosen(modelData.key)
            }
        }
    }
}
