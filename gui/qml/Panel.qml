import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs

// Slides over the table: settings or history.
Item {
    id: root
    property string name       // "", "settings" or "history"
    property string shown
    readonly property bool open: name !== ""
    onNameChanged: if (name) { shown = name; sheet.forceActiveFocus() }
    visible: shade.opacity > 0

    Rectangle {
        id: shade
        anchors.fill: parent; color: "#101415"
        opacity: root.open ? 0.45 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms(200) } }
        TapHandler { onTapped: root.name = "" }
        HoverHandler {}
    }
    Rectangle {
        id: sheet
        width: 440; height: parent.height
        x: (root.open ? 0 : -width)
        Behavior on x { NumberAnimation { duration: Theme.ms(240); easing.type: Easing.OutCubic } }
        color: Theme.chrome
        Keys.onEscapePressed: root.name = ""
        TapHandler {}

        ColumnLayout {
            anchors { fill: parent; margins: 24 }
            spacing: 16
            RowLayout {
                Layout.fillWidth: true
                Label { Layout.fillWidth: true; text: studio.t[root.shown] || ""; font { pixelSize: 28; weight: Font.Bold } }
                Btn { kind: "quiet"; glyph: "close"; Accessible.name: studio.t.close; onClicked: root.name = "" }
            }

            Flickable {
                Layout.fillWidth: true; Layout.fillHeight: true
                visible: root.shown === "settings"
                contentHeight: form.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: form
                    width: parent.width; spacing: 22
                    Column {
                        width: parent.width; spacing: 7
                        Label { width: parent.width; text: studio.t.appearance }
                        Segments { anchors.left: parent.left; objectName: "themes"; value: studio.settings.theme; onChosen: k => studio.set("theme", k)
                            options: [{ key: "light", label: studio.t.light }, { key: "dark", label: studio.t.dark }] }
                    }
                    Column {
                        width: parent.width; spacing: 7
                        Label { width: parent.width; text: studio.t.language }
                        Flow {
                            width: parent.width; spacing: 6
                            Repeater {
                                model: studio.languages()
                                Btn {
                                    required property string modelData
                                    objectName: "language_" + modelData
                                    height: 32
                                    text: ({ EN: "English", FR: "Français", AR: "العربية", ES: "Español", PT: "Português", DE: "Deutsch", IT: "Italiano" })[modelData] || modelData
                                    checked: studio.settings.language === modelData
                                    onClicked: studio.set("language", modelData)
                                }
                            }
                        }
                    }
                    Column {
                        width: parent.width; spacing: 7
                        Label { width: parent.width; text: studio.t.output }
                        Row {
                            anchors.left: parent.left; spacing: 10
                            Btn { id: change; glyph: "folder"; text: studio.t.change; onClicked: outputDialog.open() }
                            Label { quiet: true; width: form.width - change.width - 10; elide: Text.ElideMiddle; text: studio.settings.output_dir; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                    Check {
                        objectName: "menu"
                        visible: studio.menuPossible
                        anchors.left: parent.left
                        text: studio.t.menu_setting
                        checked: studio.menuInstalled
                        onClicked: { studio.setMenu(checked); checked = Qt.binding(() => studio.menuInstalled) }
                    }
                    Column {
                        width: parent.width; spacing: 4
                        Label { width: parent.width; text: studio.t.repeats_mode; bottomPadding: 3 }
                        Repeater {
                            model: ["separate", "skip", "keep"]
                            Check {
                                anchors.left: parent.left
                                required property string modelData
                                text: studio.t[modelData]
                                checked: studio.settings.duplicate_mode === modelData
                                onClicked: { studio.set("duplicate_mode", modelData); checked = Qt.binding(() => studio.settings.duplicate_mode === modelData) }
                            }
                        }
                    }
                    Column {
                        width: parent.width; spacing: 4
                        Label { width: parent.width; text: studio.t.reports; bottomPadding: 3 }
                        Repeater {
                            model: ["pdf", "xlsx", "metadata", "txt"]
                            Check {
                                anchors.left: parent.left
                                required property string modelData
                                text: studio.t[modelData]
                                checked: studio.settings.report_formats.indexOf(modelData) >= 0
                                onClicked: studio.setReport(modelData, checked)
                            }
                        }
                    }
                    Column {
                        width: parent.width; spacing: 7
                        Label { width: parent.width; quiet: true; text: studio.t.made_by }
                        Row {
                            anchors.left: parent.left; spacing: 8
                            Btn { text: "dgitalcode.com"; onClicked: studio.openLink("site") }
                            Btn { text: "GitHub"; onClicked: studio.openLink("github") }
                        }
                        Label { width: parent.width; quiet: true; font.pixelSize: 14; text: "ExtractorX " + studio.version }
                    }
                }
            }

            ListView {
                Layout.fillWidth: true; Layout.fillHeight: true
                visible: root.shown === "history"
                clip: true; spacing: 6; boundsBehavior: Flickable.StopAtBounds
                model: studio.history
                Label { visible: !parent.count; quiet: true; text: studio.t.history_empty }
                delegate: Rectangle {
                    id: past
                    required property var modelData
                    width: ListView.view.width; height: lines.implicitHeight + 22; radius: 7
                    color: over.hovered ? Theme.hover : Theme.raised
                    Column {
                        id: lines
                        anchors { left: parent.left; right: parent.right; margins: 12; verticalCenter: parent.verticalCenter }
                        Label { width: parent.width; elide: Text.ElideRight; text: past.modelData.files.join(", ") }
                        Label { width: parent.width; quiet: true; font.pixelSize: 14; text: past.modelData.date + studio.t.comma + studio.count("image", past.modelData.images) }
                    }
                    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: studio.openPath(past.modelData.path) }
                }
            }
            Btn { visible: root.shown === "history" && studio.history.length > 0; text: studio.t.history_clear; onClicked: studio.clearHistory() }
        }
    }
    FolderDialog { id: outputDialog; title: studio.t.output; onAccepted: studio.set("output_dir", selectedFolder) }
}
