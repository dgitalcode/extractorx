import QtQuick
import QtQuick.Effects
import QtQuick.Layouts
import QtQuick.Controls.Basic as C

// The lit surface where the film strips lie.
Item {
    id: root
    property alias grid: grid
    property bool loupeOn: false
    property bool dropping: false
    property alias loupeX: glass.cx
    property alias loupeY: glass.cy
    property alias loupePower: glass.power
    property bool loupeHeld: false
    signal addFiles()
    signal addFolder()
    readonly property bool tight: width < 640
    readonly property bool blank: studio.imageCount === 0

    Rectangle {
        id: surface
        anchors.fill: parent; radius: 12
        color: Theme.table
        border { width: root.dropping ? 4 : 0; color: Theme.edge }
        // brighter in the middle, like a lit pane
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.tableEdge }
            GradientStop { position: 0.16; color: Theme.table }
            GradientStop { position: 0.84; color: Theme.table }
            GradientStop { position: 1; color: Theme.tableEdge }
        }
    }

    ColumnLayout {
        anchors { fill: parent; margins: 18; bottomMargin: 0 }
        spacing: 12
        visible: !root.blank

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Column {
                Layout.fillWidth: true; Layout.minimumWidth: 190
                Label { width: parent.width; text: studio.count("image", studio.imageCount); font { pixelSize: 26; weight: Font.Bold; letterSpacing: Theme.rtl ? 0 : -0.4 } }
                Label {
                    width: parent.width; quiet: true; elide: Text.ElideRight
                    text: studio.t.from.replace("%1", studio.count("document", studio.documents.rowCount()))
                          + (studio.copyCount ? studio.t.comma + studio.count("repeat", studio.copyCount) : "")
                          + (studio.unread ? studio.t.comma + studio.t.reading_text.replace("%1", studio.unread) : "")
                    // rowCount() has no signal of its own; imageCount moves with it
                    property int follow: studio.imageCount
                }
            }
            Rectangle {
                Layout.fillWidth: true; Layout.preferredWidth: 300; Layout.maximumWidth: 300; Layout.minimumWidth: 140
                implicitHeight: 38; radius: 7; color: Theme.raised
                border { width: field.activeFocus ? 2 : 0; color: Theme.ink }
                Icon { id: magnifier; name: "search"; color: Theme.soft; anchors { left: parent.left; leftMargin: 11; verticalCenter: parent.verticalCenter } }
                TextInput {
                    id: field
                    objectName: "search"
                    anchors { left: magnifier.right; right: parent.right; margins: 9; verticalCenter: parent.verticalCenter }
                    clip: true; color: Theme.ink; selectByMouse: true
                    selectionColor: Theme.edge; selectedTextColor: Theme.edgeInk
                    horizontalAlignment: Theme.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                    font { family: Theme.text; pixelSize: 15; weight: Font.Medium }
                    onTextEdited: studio.search(text)
                    Connections { target: studio; function onChanged() { if (field.text !== studio.query) field.text = studio.query } }
                    Label { anchors.fill: parent; quiet: true; elide: Text.ElideRight; text: studio.canRead ? studio.t.search_text : studio.t.search; visible: !field.text && !field.activeFocus }
                }
            }
            Btn { objectName: "loupe"; glyph: "loupe"; text: root.tight ? "" : studio.t.loupe; Accessible.name: studio.t.loupe; checked: root.loupeOn; onClicked: root.loupeOn = !root.loupeOn }
        }

        GridLayout {
            Layout.fillWidth: true
            // one line only when both groups fit next to each other
            columns: colours.implicitWidth + filters.implicitWidth + columnSpacing > width ? 1 : 2
            Row {
                id: colours
                objectName: "colours"
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: studio.families
                    Rectangle {
                        id: chip
                        required property var modelData
                        readonly property bool on: studio.family === modelData.name
                        readonly property var swatches: ({ red: "#d8332a", orange: "#ef8a1f", yellow: "#f4cf2d", green: "#3f9a4f", teal: "#23a3a0", blue: "#2f5fc4", purple: "#7d48b5", pink: "#ec8fb4", brown: "#7a4a28", white: "#ffffff", grey: "#98a1a3", black: "#17191a" })
                        objectName: "colour_" + modelData.name
                        width: on ? word.implicitWidth + 56 : 34; height: 34; radius: 17
                        color: on ? Theme.ink : "transparent"
                        Behavior on width { NumberAnimation { duration: Theme.ms(180); easing.type: Easing.OutCubic } }
                        clip: true
                        Accessible.role: Accessible.Button; Accessible.name: word.text
                        activeFocusOnTab: true
                        Keys.onSpacePressed: studio.showFamily(modelData.name)
                        border { width: activeFocus ? 2 : 0; color: Theme.ink }
                        Rectangle {
                            x: Theme.rtl ? chip.width - width - 5 : 5; y: 5; width: 24; height: 24; radius: 12
                            color: chip.swatches[chip.modelData.name]
                            border { width: 1; color: Theme.dark ? "#66ffffff" : "#33000000" }
                        }
                        Text {
                            id: word
                            x: Theme.rtl ? 16 : 37; anchors.verticalCenter: parent.verticalCenter
                            text: studio.t[chip.modelData.name] + "  " + chip.modelData.count
                            color: Theme.chrome; visible: chip.on
                            font { family: Theme.text; pixelSize: 15; weight: Font.DemiBold }
                        }
                        TapHandler { onTapped: studio.showFamily(chip.modelData.name) }
                        HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                        C.ToolTip.visible: over.hovered && !on; C.ToolTip.delay: 400
                        C.ToolTip.text: studio.t[modelData.name] + "  " + modelData.count
                    }
                }
            }

            RowLayout {
              id: filters
              objectName: "filters"
              spacing: 8
              Btn {
                objectName: "small"
                visible: studio.smallCount > 0
                checked: studio.hideSmall
                text: (studio.hideSmall ? studio.t.small_hidden : studio.t.small_hide).replace("%1", studio.smallCount)
                onClicked: studio.showSmall(studio.hideSmall)
              }
              Segments {
                objectName: "views"
                visible: studio.copyCount > 0
                value: studio.view
                options: [{ key: "all", label: studio.t.all }, { key: "unique", label: studio.t.unique }, { key: "copies", label: studio.t.copies }]
                onChosen: key => studio.showView(key)
              }
            }
        }

        GridView {
            id: grid
            objectName: "grid"
            Layout.fillWidth: true; Layout.fillHeight: true
            readonly property int columns: Math.max(2, Math.round(width / 208))
            cellWidth: Math.floor(width / columns)
            cellHeight: Math.round(cellWidth * 0.9) + 16
            clip: true
            model: studio.sheet
            focus: true; activeFocusOnTab: true
            keyNavigationEnabled: true
            currentIndex: -1
            cacheBuffer: 600
            boundsBehavior: Flickable.StopAtBounds
            bottomMargin: 14
            C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }
            Keys.onSpacePressed: studio.togglePick(currentIndex)
            onCurrentIndexChanged: reveal()
            onCellWidthChanged: Qt.callLater(reveal)  // the side panel changes the columns
            function reveal() { if (currentIndex >= 0) positionViewAtIndex(currentIndex, GridView.Contain) }
            delegate: FilmFrame {
                width: grid.cellWidth; height: grid.cellHeight - 16
                current: GridView.isCurrentItem && grid.activeFocus
                onActivated: { grid.forceActiveFocus(); grid.currentIndex = index; studio.togglePick(index) }
            }
            Connections { target: studio.sheet; function onModelReset() { grid.currentIndex = -1 } }
        }
    }

    Column {
        anchors.centerIn: parent
        visible: !root.blank && studio.shownCount === 0
        spacing: 14
        Label { text: studio.t.nothing_matches; font.pixelSize: 18 }
        Btn { text: studio.t.clear_filters; anchors.horizontalCenter: parent.horizontalCenter; onClicked: studio.clearFilters() }
    }

    // ------------------------------------------------------ empty table
    Column {
        anchors.centerIn: parent
        visible: root.blank
        spacing: 26
        Rectangle {
            id: blankStrip
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(root.width - 80, 690); height: 178
            color: Theme.film
            scale: root.dropping ? 1.03 : 1
            Behavior on scale { NumberAnimation { duration: Theme.ms(200); easing.type: Easing.OutBack } }
            Repeater {
                model: 42
                Rectangle {
                    required property int index
                    width: 13; height: 10; radius: 2; color: Theme.table
                    x: (index % 21 + 0.5) * blankStrip.width / 21 - 6
                    y: index < 21 ? 8 : blankStrip.height - 18
                }
            }
            Row {
                x: 8; y: 28; spacing: 8
                Repeater {
                    model: 3
                    Rectangle { width: (blankStrip.width - 32) / 3; height: 122; color: root.dropping ? Theme.edge : "#2a3032"; Behavior on color { ColorAnimation { duration: Theme.ms(160) } } }
                }
            }
        }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 6
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.dropping ? studio.t.drop_release : studio.t.drop_title
                color: Theme.ink; font { family: Theme.text; pixelSize: 38; weight: Font.Bold; letterSpacing: Theme.rtl ? 0 : -0.8 }
            }
            Label { anchors.horizontalCenter: parent.horizontalCenter; font.pixelSize: 17; text: studio.t.drop_hint; font.weight: Font.Medium }
            Label { anchors.horizontalCenter: parent.horizontalCenter; quiet: true; text: studio.t.drop_types }
        }
    }

    // ------------------------------------------------------------ loupe
    HoverHandler {
        id: pointer
        enabled: root.loupeOn && !root.blank && !root.loupeHeld
        onPointChanged: { glass.cx = point.position.x; glass.cy = point.position.y }
    }
    Item {
        id: glass
        objectName: "glass"
        property real cx: 0
        property real cy: 0
        property real power: 2.6
        readonly property point origin: grid.mapToItem(root, 0, 0)
        width: 250; height: 250
        x: cx - width / 2; y: cy - height / 2
        visible: opacity > 0
        opacity: root.loupeOn && (root.loupeHeld || pointer.hovered && cy > grid.y + 18) ? 1 : 0
        scale: opacity > 0 ? 1 : 0.8
        Behavior on opacity { NumberAnimation { duration: Theme.ms(140) } }
        ShaderEffectSource {
            id: view
            anchors.fill: parent
            sourceItem: glass.visible ? grid : null
            readonly property real side: glass.width / glass.power
            sourceRect: Qt.rect(glass.cx - grid.mapToItem(root, 0, 0).x - side / 2, glass.cy - grid.mapToItem(root, 0, 0).y - side / 2, side, side)
            textureSize: Qt.size(glass.width * 2, glass.height * 2)
            visible: false
        }
        Rectangle { id: disc; anchors.fill: parent; radius: width / 2; visible: false; layer.enabled: true; layer.smooth: true }
        Rectangle {
            anchors { fill: parent; margins: -10 }
            radius: width / 2; color: "#15191a"
            layer.enabled: true
            layer.effect: MultiEffect { shadowEnabled: true; shadowBlur: 1; shadowOpacity: 0.45; shadowVerticalOffset: 14; blurMax: 48; autoPaddingEnabled: true }
        }
        Rectangle { anchors.fill: parent; radius: width / 2; color: Theme.table }
        MultiEffect { anchors.fill: parent; source: view; maskEnabled: true; maskSource: disc; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
        Rectangle { anchors { fill: parent; margins: -1 }
            radius: width / 2; color: "transparent"; border { width: 3; color: "#4a5457" } }
    }
}
