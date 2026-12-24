import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts

Window {
    id: win
    width: 1320; height: 840
    minimumWidth: 1120; minimumHeight: 680
    visible: true
    title: "ExtractorX"
    color: Theme.chrome

    Binding { target: Theme; property: "dark"; value: studio.settings.theme === "dark" }
    Binding { target: Theme; property: "rtl"; value: studio.rtl }
    LayoutMirroring.enabled: studio.rtl
    LayoutMirroring.childrenInherit: true

    readonly property bool tight: width < 1260
    readonly property bool inspecting: table.grid.currentIndex >= 0

    Item {
        id: scene
        anchors.fill: parent
        LayoutMirroring.enabled: studio.rtl
        LayoutMirroring.childrenInherit: true

        Rail {
            id: rail
            anchors { left: parent.left; top: parent.top; bottom: parent.bottom }
            width: win.tight ? 270 : 284
            onAddFiles: filesDialog.open()
            onAddFolder: folderDialog.open()
            onOpenPanel: name => panel.name = name
        }

        Item {
            id: middle
            anchors { left: rail.right; right: side.left; top: parent.top; bottom: table.blank ? parent.bottom : tray.top; topMargin: 14; bottomMargin: table.blank ? 14 : 8; rightMargin: win.inspecting ? 0 : 14 }
            LightTable {
                id: table
                objectName: "table"
                anchors.fill: parent
                dropping: drop.containsDrag
                onAddFiles: filesDialog.open()
            }
        }

        Inspector {
            id: side
            anchors { right: parent.right; top: parent.top; bottom: tray.top }
            width: win.inspecting ? 300 : 0
            Behavior on width { NumberAnimation { duration: Theme.ms(200); easing.type: Easing.OutCubic } }
            clip: true
            row: table.grid.currentIndex
            onClosed: table.grid.currentIndex = -1
            onPickToggled: studio.togglePick(row)
            onCopyAsked: studio.copyImage(row)
        }

        DropArea {
            id: drop
            anchors.fill: parent
            keys: ["text/uri-list"]
            onDropped: event => { studio.addUrls(event.urls); event.accept() }
        }

        Tray {
            id: tray
            objectName: "tray"
            anchors { left: rail.right; right: parent.right; bottom: parent.bottom; rightMargin: 14; bottomMargin: 10 }
            visible: !table.blank
            tight: win.tight
            onExportAsked: (format, side, zip) => { exportDialog.args = [format, side, zip]; exportDialog.open() }
        }

        Notice {
            id: notice
            objectName: "notice"
            anchors { horizontalCenter: middle.horizontalCenter; bottom: tray.top; bottomMargin: 14 }
        }

        Panel { id: panel; objectName: "panel"; anchors.fill: parent }
    }

    Shortcut { sequences: [StandardKey.Open]; onActivated: filesDialog.open() }
    Shortcut { sequences: [StandardKey.SelectAll]; enabled: !table.blank; onActivated: studio.pickAll(true) }
    Shortcut { sequences: [StandardKey.Copy]; enabled: table.grid.activeFocus && win.inspecting; onActivated: studio.copyImage(table.grid.currentIndex) }
    Shortcut { sequence: "L"; enabled: table.grid.activeFocus; onActivated: table.loupeOn = !table.loupeOn }

    Connections { target: studio; function onRaised() { if (win.visibility === Window.Minimized) win.showNormal(); win.raise(); win.requestActivate() } }
    Connections { target: studio; function onNotice(text, kind, path) { notice.show(text, kind, path) } }

    FileDialog {
        id: filesDialog
        title: studio.t.add_files
        fileMode: FileDialog.OpenFiles
        nameFilters: [studio.t.drop_types + " (" + studio.fileFilter + ")"]
        onAccepted: studio.addUrls(selectedFiles)
    }
    FolderDialog { id: folderDialog; title: studio.t.add_folder; onAccepted: studio.addUrls([selectedFolder]) }
    FolderDialog {
        id: exportDialog
        property var args: []
        title: studio.t.export_folder
        currentFolder: studio.exportFolder
        onAccepted: studio.export(selectedFolder, args[0], args[1], args[2])
    }
}
