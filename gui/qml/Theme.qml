pragma Singleton
import QtQuick

// Studio grey around a light table; film black, edge-print yellow, wax-pencil red.
QtObject {
    property bool dark: false
    property bool rtl: false
    property real tempo: 1      // 0 when motion is reduced

    readonly property color chrome: dark ? "#1c2123" : "#cfd5d7"
    readonly property color raised: dark ? "#2a3134" : "#e3e7e8"
    readonly property color hover: dark ? "#374044" : "#f1f4f4"
    readonly property color table: dark ? "#3c4549" : "#ffffff"
    readonly property color tableEdge: dark ? "#30383b" : "#e9eef0"
    readonly property color ink: dark ? "#f0f3f3" : "#141a1b"
    readonly property color soft: dark ? "#a9b4b7" : "#4d585b"
    readonly property color line: dark ? "#475256" : "#b4bdc0"
    readonly property color film: "#0f1314"
    readonly property color edge: "#ffc91f"
    readonly property color edgePressed: "#f0b800"
    readonly property color edgeInk: "#141a1b"
    readonly property color wax: "#e5352b"

    readonly property string text: rtl ? "IBM Plex Sans Arabic" : "Barlow"
    readonly property string filmPrint: "Barlow Condensed"

    function ms(value) { return value * tempo }
}
