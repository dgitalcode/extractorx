import QtQuick
import QtQuick.Shapes

Item {
    id: root
    property string name
    property color color: Theme.ink
    property real size: 18
    width: size; height: size
    readonly property var paths: ({
        plus: "M12 5V19M5 12H19",
        folder: "M3.5 18.5V6.5H9.5L12 9H20.5V18.5Z",
        clock: "M12 3.5A8.5 8.5 0 1 1 11.99 3.5M12 7.5V12.3L15.2 14.2",
        sliders: "M4 7.5H13M18 7.5H20M4 16.5H6M11 16.5H20M13 7.5A2.5 2.5 0 1 1 18 7.5A2.5 2.5 0 1 1 13 7.5M6 16.5A2.5 2.5 0 1 1 11 16.5A2.5 2.5 0 1 1 6 16.5",
        search: "M10.5 4.5A6 6 0 1 1 10.49 4.5M15 15L20 20",
        close: "M6 6L18 18M18 6L6 18",
        check: "M5 12.5L10 17.5L19.5 7",
        down: "M6 9.5L12 15.5L18 9.5",
        loupe: "M12 3.5A6.5 6.5 0 1 1 11.99 3.5M7.5 14.8L6 20.5H18L16.5 14.8",
        sheet: "M6 3.5H18V20.5H6ZM9 8H15M9 12H15M9 16H12.5",
        warning: "M12 4.5L21 19.5H3ZM12 10V14.2M12 16.8V17"
    })
    Shape {
        width: 24; height: 24
        scale: root.size / 24
        transformOrigin: Item.TopLeft
        layer.enabled: true  // a bare Shape is drawn outside the clip of a scrolled list
        layer.smooth: true
        layer.samples: 4
        ShapePath {
            strokeColor: root.color; strokeWidth: 1.9; fillColor: "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
