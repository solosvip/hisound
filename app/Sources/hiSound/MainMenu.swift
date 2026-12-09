import AppKit

/// 菜单栏。「编辑」一栏不能少：没有它，网页里的输入框按 ⌘C、⌘V、⌘A 没反应。
/// ⌘F、/、数字键、空格这些快捷键是网页自己管的，菜单里不占。
enum MainMenu {
    static func build() -> NSMenu {
        let bar = NSMenu()
        bar.addItem(menu("hiSound", [
            item("关于 hiSound", #selector(NSApplication.orderFrontStandardAboutPanel(_:))),
            .separator(),
            item("换曲库文件夹…", #selector(AppDelegate.chooseLibrary(_:))),
            item("在访达中显示曲库", #selector(AppDelegate.revealLibrary(_:))),
            item("看服务日志", #selector(AppDelegate.openServerLog(_:))),
            .separator(),
            item("隐藏 hiSound", #selector(NSApplication.hide(_:)), "h"),
            item("隐藏其他", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            item("全部显示", #selector(NSApplication.unhideAllApplications(_:))),
            .separator(),
            item("退出 hiSound", #selector(NSApplication.terminate(_:)), "q"),
        ]))
        bar.addItem(menu("编辑", [
            item("撤销", Selector(("undo:")), "z"),
            item("重做", Selector(("redo:")), "z", [.command, .shift]),
            .separator(),
            item("剪切", #selector(NSText.cut(_:)), "x"),
            item("拷贝", #selector(NSText.copy(_:)), "c"),
            item("粘贴", #selector(NSText.paste(_:)), "v"),
            item("全选", #selector(NSText.selectAll(_:)), "a"),
        ]))
        bar.addItem(menu("显示", [
            item("重新载入", #selector(AppDelegate.reloadPage(_:)), "r"),
            item("进入全屏幕", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control]),
        ]))
        let window = menu("窗口", [
            item("最小化", #selector(NSWindow.performMiniaturize(_:)), "m"),
            item("缩放", #selector(NSWindow.performZoom(_:))),
            .separator(),
            item("关闭", #selector(NSWindow.performClose(_:)), "w"),
        ])
        NSApp.windowsMenu = window.submenu
        bar.addItem(window)
        return bar
    }

    private static func menu(_ title: String, _ items: [NSMenuItem]) -> NSMenuItem {
        let holder = NSMenuItem(title: title, action: nil, keyEquivalent: "")
        let menu = NSMenu(title: title)
        items.forEach(menu.addItem)
        holder.submenu = menu
        return holder
    }

    private static func item(_ title: String, _ action: Selector, _ key: String = "", _ modifiers: NSEvent.ModifierFlags = .command) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: action, keyEquivalent: key)
        item.keyEquivalentModifierMask = modifiers
        return item
    }
}
