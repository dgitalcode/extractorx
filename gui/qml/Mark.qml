import QtQuick

// The app's mark: a frame of film with one picture lifted out of it.
Item {
    id: root
    property real size: 34
    width: size; height: size
    Rectangle { width: root.size * 0.82; height: root.size; radius: root.size * 0.12; color: Theme.dark ? "#dfe5e5" : Theme.film }
    Repeater {
        model: 4
        Rectangle {
            required property int index
            x: root.size * 0.09; y: root.size * (0.12 + index * 0.21)
            width: root.size * 0.12; height: root.size * 0.11; radius: 1
            color: Theme.chrome
        }
    }
    Rectangle {
        x: root.size * 0.36; y: root.size * 0.2
        width: root.size * 0.62; height: root.size * 0.56; radius: root.size * 0.07
        color: Theme.edge; rotation: 9
    }
}
