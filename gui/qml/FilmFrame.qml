import QtQuick
import QtQuick.Shapes

// One frame of film: sprocket holes, picture, edge print and wax-pencil marks.
Item {
    id: root
    required property int index
    required property int number
    required property url preview
    required property bool picked
    required property int copyOf
    required property bool fresh
    required property string place
    required property string format
    required property bool seeThrough
    property bool current: false
    signal activated()

    readonly property real hole: width / 7
    readonly property real band: hole * 0.62
    Accessible.role: Accessible.Button
    Accessible.name: number + " " + place

    Rectangle { anchors.fill: parent; color: Theme.film }

    Repeater {
        model: 14
        Rectangle {
            required property int index
            width: root.hole * 0.46; height: root.hole * 0.34; radius: 2
            x: (index % 7 + 0.5) * root.hole - width / 2
            y: index < 7 ? (root.band - height) / 2 : root.height - (root.band + height) / 2
            color: Theme.table
        }
    }

    Item {
        id: gate
        anchors { fill: parent; topMargin: root.band; bottomMargin: root.band + 17; leftMargin: 6; rightMargin: 6 }
        Image {
            id: photo
            anchors.fill: parent
            source: root.preview
            sourceSize: Qt.size(640, 640)
            asynchronous: true
            fillMode: Image.PreserveAspectFit
            mipmap: true
            opacity: status !== Image.Ready ? 0 : root.copyOf ? 0.34 : 1
            Behavior on opacity { NumberAnimation { duration: Theme.ms(root.fresh ? 520 : 0); easing.type: Easing.OutCubic } }
            // transparent pictures sit on white, as they would on paper
            Rectangle {
                anchors.centerIn: parent; z: -1
                width: photo.paintedWidth; height: photo.paintedHeight
                visible: root.seeThrough && photo.status === Image.Ready && !root.copyOf
            }
        }
    }

    Text {
        anchors { left: parent.left; right: mark.left; bottom: parent.bottom; leftMargin: 9; rightMargin: 6; bottomMargin: root.band - 3 }
        text: root.number + "    " + studio.place(root.place)
        color: Theme.edge; elide: Text.ElideRight
        horizontalAlignment: Text.AlignLeft
        font { family: Theme.filmPrint; pixelSize: 14; weight: Font.DemiBold }
    }
    Text {
        id: mark
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 9; bottomMargin: root.band - 3 }
        text: root.copyOf ? "= " + root.copyOf : root.format
        color: Theme.edge
        font { family: Theme.filmPrint; pixelSize: 14; weight: Font.DemiBold }
    }

    Item {      // the pencil marks; without a layer they are drawn over the rest of the window
        anchors.fill: parent
        layer.enabled: root.copyOf > 0 || ring.visible
        layer.samples: 4
        Shape {     // crossed out: another frame already holds this picture
            x: gate.x + (gate.width - width) / 2; y: gate.y + (gate.height - height) / 2
            width: gate.width * 0.66; height: gate.height * 0.7
            visible: root.copyOf > 0
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                id: cross
                property real w: root.width * 0.62; property real h: root.height * 0.42
                strokeColor: Theme.wax; strokeWidth: 5; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                PathSvg { path: `M4 6Q${cross.w * 0.55} ${cross.h * 0.42} ${cross.w} ${cross.h}M${cross.w - 4} 2Q${cross.w * 0.45} ${cross.h * 0.55} 2 ${cross.h - 4}` }
            }
        }

        WaxRing {
            id: ring
            x: gate.x + 2; y: gate.y + 2; width: gate.width - 4; height: gate.height - 4
            shown: root.picked; seed: root.number
        }
    }

    Rectangle {
        anchors.fill: parent; color: "transparent"
        border { width: 3; color: Theme.edge }
        visible: root.current
    }

    TapHandler { onTapped: root.activated() }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
