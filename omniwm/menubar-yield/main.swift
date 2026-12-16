// Hides the OmniWM workspace bar while the auto-hidden macOS menu bar is revealed,
// and shows it again when the menu bar slides away. Polls the window list 10x/s
// (WindowServer's "Menubar" window is on-screen at y = 0 only while revealed).
// Runs from launchd: com.tforne.omniwm-menubar-yield.
import CoreGraphics
import Foundation

let ctl = "/opt/homebrew/bin/omniwmctl"

func menuBarRevealed() -> Bool {
    guard let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] else { return false }
    for w in list where (w["kCGWindowOwnerName"] as? String) == "Window Server" && (w["kCGWindowName"] as? String) == "Menubar" {
        let b = w["kCGWindowBounds"] as? [String: Double] ?? [:]
        if (b["Y"] ?? -1) >= 0 { return true }
    }
    return false
}

@discardableResult
func run(_ args: [String]) -> String {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: ctl)
    p.arguments = args
    let out = Pipe()
    p.standardOutput = out
    p.standardError = FileHandle.nullDevice
    do { try p.run() } catch { return "" }
    p.waitUntilExit()
    return String(data: out.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
}

func barVisible() -> Bool {
    run(["query", "workspace-bar", "--format", "json"]).contains("\"isVisible\" : true")
}

var hiddenByUs = false
var last = false
while true {
    let revealed = menuBarRevealed()
    if revealed != last {
        last = revealed
        if revealed, barVisible() {
            run(["command", "toggle-workspace-bar"])
            hiddenByUs = true
        } else if !revealed, hiddenByUs {
            if !barVisible() { run(["command", "toggle-workspace-bar"]) }
            hiddenByUs = false
        }
    }
    Thread.sleep(forTimeInterval: 0.1)
}
