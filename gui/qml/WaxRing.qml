import QtQuick
import QtQuick.Shapes

// The circle a picture editor draws around a chosen frame. It is drawn, not faded in.
Item {
    id: root
    property bool shown: false
    property int seed: 0
    property real drawn: 0
    property bool animated: false
    visible: drawn > 0
    rotation: [-3, 2, -1, 4, -5][seed % 5]
    Component.onCompleted: { drawn = shown ? 1 : 0; animated = true }
    onShownChanged: if (animated) { pen.to = shown ? 1 : 0; pen.duration = Theme.ms(shown ? 420 : 130); pen.restart() }
    NumberAnimation { id: pen; target: root; property: "drawn"; easing.type: Easing.InOutSine }
    Shape {
        width: 200; height: 140
        transform: Scale { xScale: root.width / 200; yScale: root.height / 140 }
        preferredRendererType: Shape.CurveRenderer
        opacity: 0.94
        ShapePath {
            strokeColor: Theme.wax; strokeWidth: 6.5; fillColor: "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            trim.end: root.drawn
            PathSvg { path: "M128 9C84 -3 22 14 8 56C-7 104 48 134 106 133C160 132 196 104 193 64C190 26 140 4 84 13C70 15 58 20 48 27" }
        }
    }
}
