import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

// Bottom of the table: what will be exported, and how.
Rectangle {
    id: root
    property bool tight: false
    signal exportAsked(string format, int side, bool zip)
    property string format: "original"
    property int side: 0
    property alias zip: zip.checked
    readonly property bool working: studio.exportTotal > 0
    readonly property int amount: studio.pickedCount || studio.shownCount
    height: 58
    color: "transparent"
    RowLayout {
        anchors { fill: parent; leftMargin: 6; rightMargin: 0 }
        spacing: root.tight ? 7 : 10
        Label {
            text: studio.pickedCount ? studio.t.picked.replace("%1", studio.pickedCount) : ""
            visible: text && !root.tight; font { pixelSize: 17; weight: Font.Bold }
        }
        Btn { kind: "quiet"; text: studio.pickedCount ? studio.t.clear_picks : studio.t.pick_all; onClicked: studio.pickAll(!studio.pickedCount) }
        Item { Layout.fillWidth: true }
        Segments {
            objectName: "formats"
            value: root.format
            options: [{ key: "original", label: studio.t.fmt_original }, { key: "webp", label: "WebP" }, { key: "jpg", label: "JPG" }, { key: "png", label: "PNG" }]
            onChosen: key => root.format = key
        }
        Btn {
            id: sizes
            objectName: "sizes"
            glyph: "down"
            text: root.side ? studio.t.size_px.replace("%1", root.side) : studio.t.size_full
            onClicked: menu.open()
            T.Popup {
                id: menu
                y: -height - 6; width: 170; height: choices.implicitHeight + 12; padding: 6
                focus: true
                background: Rectangle { radius: 9; color: Theme.raised; border { width: 1; color: Theme.line } }
                contentItem: Column {
                    id: choices
                    Repeater {
                        model: [0, 2560, 2048, 1600, 1080]
                        Btn {
                            required property int modelData
                            kind: "quiet"; width: 158; height: 34; checked: root.side === modelData
                            text: modelData ? studio.t.size_px.replace("%1", modelData) : studio.t.size_full
                            onClicked: { root.side = modelData; menu.close() }
                        }
                    }
                }
            }
        }
        Check { id: zip; text: studio.t.as_zip }
        Btn {
            objectName: "export"
            kind: "main"; enabled: root.amount > 0 && !root.working
            text: root.working ? studio.t.exporting.replace("%1", studio.exportDone + "/" + studio.exportTotal)
                               : studio.t.export.replace("%1", studio.count("image", root.amount))
            onClicked: root.exportAsked(root.format, root.side, root.zip)
        }
    }
}
