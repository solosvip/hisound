import AppKit

// hiSound 的 Mac App（规格-05）。怎么启动、窗口、网页、服务各在哪个文件，见 AppDelegate.swift 开头。
let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
