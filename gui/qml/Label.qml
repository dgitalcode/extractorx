import QtQuick

Text {
    property bool quiet: false
    color: quiet ? Theme.soft : Theme.ink
    font { family: Theme.text; pixelSize: 15; weight: quiet ? Font.Medium : Font.DemiBold }
    horizontalAlignment: Text.AlignLeft
}
