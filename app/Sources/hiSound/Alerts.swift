import AppKit

/// 几种系统提示框，字都是给人看的大白话。
enum Alerts {
    static func fail(_ title: String, detail: String) {
        _ = ask(title, detail: detail, buttons: ["退出"], style: .critical)
    }

    /// macOS 没让读程序文件夹（问的时候点了「不允许」）：告诉你去哪里打开。
    static func noPermission(_ folder: URL) {
        let answer = ask("hiSound 读不了自己的程序文件夹", detail: "程序文件夹（\(folder.path)）在 macOS 保护的文件夹里，"
                         + "要你同意才让 hiSound 读。到「系统设置 › 隐私与安全性 › 文件和文件夹」里，给 hiSound 打开对应的文件夹，再打开 hiSound。",
                         buttons: ["打开系统设置", "退出"], style: .critical)
        guard answer == 0, let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_FilesAndFolders") else { return }
        NSWorkspace.shared.open(url)
    }

    static func tell(_ title: String, detail: String) {
        _ = ask(title, detail: detail, buttons: ["好"])
    }

    /// 回点了第几个按钮（从 0 数）。
    static func ask(_ title: String, detail: String, buttons: [String], style: NSAlert.Style = .warning) -> Int {
        let alert = NSAlert()
        alert.alertStyle = style
        alert.messageText = title
        alert.informativeText = detail
        buttons.forEach { alert.addButton(withTitle: $0) }
        NSApp.activate(ignoringOtherApps: true)
        return alert.runModal().rawValue - NSApplication.ModalResponse.alertFirstButtonReturn.rawValue
    }
}
