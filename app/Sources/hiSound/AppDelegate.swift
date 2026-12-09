import AppKit
import HiSoundCore

/// 打开 App 到退出的整个过程（规格-05）：
/// 找到程序文件夹 → 开窗口（先是纸色的空窗口）→ 确定曲库（第一次打开时让你选）→ 启动本机小服务（ServerRunner.swift）
/// → 服务好了把网页装进窗口（MainWindow.swift、PageView.swift）。关窗口或 ⌘Q 就退出，退出时停掉自己启动的服务。
/// 菜单在 MainMenu.swift；曲库放哪、记在哪在 LibraryFolder.swift。
final class AppDelegate: NSObject, NSApplicationDelegate {
    private var window: MainWindow?
    private var server: ServerRunner?
    private var root: URL?
    private let options = LaunchOptions(arguments: CommandLine.arguments)

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.mainMenu = MainMenu.build()
        let info = Bundle.main.object(forInfoDictionaryKey: AppRoot.infoKey) as? String
        guard let root = AppRoot.find(info: info, executable: Bundle.main.executableURL ?? URL(fileURLWithPath: CommandLine.arguments[0])) else {
            Alerts.fail("找不到 hiSound 的程序文件夹", detail: "App 记着的位置里没有 hiSound 的程序（可能挪走了）。在终端里到 hiSound 的文件夹，"
                        + "运行 python3 scripts/app/build_app.py 重新做一个 App。")
            return NSApp.terminate(nil)
        }
        self.root = root
        // 第一次读程序文件夹时，它在「文稿」这类受保护的文件夹里的话 macOS 会问你让不让读（读到你点了才往下走）；不让读就说清楚怎么开
        let css: String
        do {
            css = try String(contentsOf: root.appendingPathComponent("web/tokens.css"), encoding: .utf8)
        } catch let error as CocoaError where error.code == .fileReadNoPermission {
            Alerts.noPermission(root)
            return NSApp.terminate(nil)
        } catch {
            css = ""
        }
        let tokens = Tokens(css: css)
        let window = MainWindow(tokens: tokens)
        self.window = window
        window.show()
        guard let library = options.library ?? LibraryFolder.remembered() ?? LibraryFolder.choose(firstTime: true, window: window.window) else {
            return NSApp.terminate(nil)
        }
        start(library: library, root: root)
    }

    private func start(library: URL, root: URL) {
        let server = ServerRunner(root: root, library: library, options: options)
        self.server = server
        server.onReady = { [weak self] url in self?.loadPage(url) }
        server.onRestarted = { [weak self] url in self?.window?.load(url) }
        server.onFailure = { [weak self] message in self?.serverFailed(message) }
        server.start()
    }

    private func loadPage(_ url: URL) {
        guard let window else { return }
        window.load(url) { [options] in
            if let file = options.snapshot { WindowSnapshot.take(window.window, page: window.page, to: file) }
        }
    }

    private func serverFailed(_ message: String) {
        let answer = Alerts.ask("hiSound 的服务没启动起来", detail: message, buttons: ["再试一次", "看服务日志", "退出"])
        switch answer {
        case 0: server?.start()
        case 1:
            if let log = server?.launchLog { NSWorkspace.shared.open(log) }
            serverFailed(message)
        default: NSApp.terminate(nil)
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        server?.stop()
    }

    // ---------- 菜单 ----------

    @objc func chooseLibrary(_ sender: Any?) {
        guard let root, let server, let library = LibraryFolder.choose(firstTime: false, window: window?.window) else { return }
        guard server.owned else {
            return Alerts.tell("换曲库要先关掉终端里开的服务", detail: "现在用的服务是在终端里开的，App 换不了它的曲库。"
                               + "把终端里的服务停掉，再重开 hiSound。新的曲库已经记住了。")
        }
        server.stop()
        window?.showWaiting()
        start(library: library, root: root)
    }

    @objc func revealLibrary(_ sender: Any?) {
        guard let library = server?.library else { return }
        NSWorkspace.shared.activateFileViewerSelecting([library])
    }

    @objc func openServerLog(_ sender: Any?) {
        guard let log = server?.launchLog else { return }
        NSWorkspace.shared.open(log)
    }

    @objc func reloadPage(_ sender: Any?) {
        window?.page.reload()
    }
}
