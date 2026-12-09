import AppKit
import HiSoundCore

/// hiSound 的窗口（规格-05）：没有单独的标题栏，网页一直铺到窗口顶上；最上面一条（左上角红黄绿三个圆钮那一条）
/// 网页自己让开（App 把这条的高写进网页的 --app-titlebar-height），按住这一条能拖窗口、双击照系统设置缩放。
/// 窗口底色和网页一样是纸色（从 web/tokens.css 读），服务没准备好、网页没画出来之前也不会白一下。
/// 大小和位置记住，下次打开还在原处。
final class MainWindow: NSObject, NSWindowDelegate {
    let window: NSWindow
    let page: PageView
    private let titlebarHeight: CGFloat
    private let strip = TitleStrip()

    init(tokens: Tokens) {
        let paper = tokens.rgb("--color-surface").map { NSColor(srgbRed: $0.red, green: $0.green, blue: $0.blue, alpha: 1) }
            ?? .windowBackgroundColor
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 800),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        window.title = "hiSound"
        window.titleVisibility = .hidden
        window.titlebarAppearsTransparent = true
        window.backgroundColor = paper
        window.minSize = NSSize(width: 880, height: 600)
        window.isReleasedWhenClosed = false
        window.tabbingMode = .disallowed
        if !window.setFrameUsingName("hiSoundMain") { window.center() }
        window.setFrameAutosaveName("hiSoundMain")
        titlebarHeight = (window.frame.height - window.contentLayoutRect.height).rounded()
        page = PageView(titlebarHeight: titlebarHeight, paper: paper)
        super.init()
        window.delegate = self

        let content = NSView()
        window.contentView = content
        for view in [page, strip] as [NSView] {
            view.translatesAutoresizingMaskIntoConstraints = false
            content.addSubview(view)
        }
        NSLayoutConstraint.activate([
            page.leadingAnchor.constraint(equalTo: content.leadingAnchor), page.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            page.topAnchor.constraint(equalTo: content.topAnchor), page.bottomAnchor.constraint(equalTo: content.bottomAnchor),
            strip.leadingAnchor.constraint(equalTo: content.leadingAnchor), strip.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            strip.topAnchor.constraint(equalTo: content.topAnchor), strip.heightAnchor.constraint(equalToConstant: titlebarHeight),
        ])
        showWaiting()
    }

    func show() {
        window.makeKeyAndOrderFront(nil)
    }

    /// 服务还没好：只露纸色的底，网页藏着。
    func showWaiting() {
        page.isHidden = true
    }

    /// 服务好了：装上网页，画出来再露面（不闪），键盘交给网页（空格、数字键这些快捷键是网页管的）。then 在露面后调一次。
    func load(_ url: URL, then: (() -> Void)? = nil) {
        page.server = url
        page.onShown = { [weak self] in
            guard let self else { return }
            page.isHidden = false
            window.makeFirstResponder(page)
            then?()
        }
        page.load(URLRequest(url: url))
    }

    // 全屏时没有标题栏那一条：网页不用再让开，拖窗口的那一条也收起来（不然挡着网页顶上那一截，点不到）
    func windowDidEnterFullScreen(_ notification: Notification) {
        strip.isHidden = true
        page.setTitlebarHeight(0)
    }

    func windowDidExitFullScreen(_ notification: Notification) {
        strip.isHidden = false
        page.setTitlebarHeight(titlebarHeight)
    }
}

/// 窗口最上面那一条：透明的，按住拖窗口；双击照系统设置（缩放、最小化或什么都不做）。
final class TitleStrip: NSView {
    override var mouseDownCanMoveWindow: Bool { true }

    override func mouseDown(with event: NSEvent) {
        guard event.clickCount == 2 else { return window?.performDrag(with: event) ?? () }
        switch UserDefaults.standard.string(forKey: "AppleActionOnDoubleClick") ?? "Maximize" {
        case "Minimize": window?.performMiniaturize(nil)
        case "None": break
        default: window?.performZoom(nil)
        }
    }
}
