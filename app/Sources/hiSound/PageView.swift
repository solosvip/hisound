import AppKit
import HiSoundCore
import WebKit

/// 装网页的那块（规格-05）。和在浏览器里打开不一样的几处：
/// - 一打开就告诉网页「在 App 里」：<html> 加 is-app，写上标题栏那一条的高（--app-titlebar-height），网页据此让开。
/// - 悬停试听不用先点一下页面就能出声（浏览器要先有一次点击才让放声音）。
/// - 网页里「选文件」弹出系统的选文件框；点到别的网站的链接用默认浏览器打开，不在 App 里换页。
/// - 拖歌、拖音效出窗口时拖的是曲库里的原文件（见 beginDraggingSession）。
final class PageView: WKWebView, WKUIDelegate, WKNavigationDelegate {
    /// 服务的地址（http://127.0.0.1:端口/）。
    var server: URL?
    /// 网页第一次画好时调一次。
    var onShown: (() -> Void)?
    private var pendingDrag: PendingDrag?

    init(titlebarHeight: CGFloat, paper: NSColor) {
        let config = WKWebViewConfiguration()
        config.mediaTypesRequiringUserActionForPlayback = []
        let script = "document.documentElement.classList.add('is-app');" + Self.titlebarScript(titlebarHeight)
        config.userContentController.addUserScript(WKUserScript(source: script, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        super.init(frame: .zero, configuration: config)
        config.userContentController.add(MessageRelay(self), name: "hisound")
        uiDelegate = self
        navigationDelegate = self
        underPageBackgroundColor = paper
        allowsBackForwardNavigationGestures = false
        allowsMagnification = false
        if #available(macOS 13.3, *) { isInspectable = true }       // 右键「检查元素」，查网页的问题用
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) { fatalError("不从界面文件里建") }

    private static func titlebarScript(_ height: CGFloat) -> String {
        "document.documentElement.style.setProperty('--app-titlebar-height', '\(Int(height))px');"
    }

    func setTitlebarHeight(_ height: CGFloat) {
        evaluateJavaScript(Self.titlebarScript(height))
    }

    // ---------- 拖出原文件 ----------

    /// 网页开始拖歌时说一声要拖哪几首（web/app/native.js）：马上去问服务它们的原文件在哪。
    fileprivate func received(_ message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], body["type"] as? String == "drag",
              let ids = body["ids"] as? [String], !ids.isEmpty, let server, let url = Originals.request(base: server, ids: ids) else { return }
        pendingDrag = PendingDrag(url: url, ids: ids)
    }

    /// 网页里的拖动由 WebKit 交给系统时走到这里。网页刚说过要拖歌，就把要拖出去的东西换成这几首的原文件：
    /// 拖到剪映、访达里放下的是曲库里的那个文件（不是副本），选中几首拖就是几个文件。
    /// 在窗口里放到情绪、比较区上照旧（网页自己记着拖的是哪几首）。没问到路径就照 WebKit 原来的拖。
    override func beginDraggingSession(with items: [NSDraggingItem], event: NSEvent, source: NSDraggingSource) -> NSDraggingSession {
        let pending = pendingDrag
        pendingDrag = nil
        guard let pending, pending.isFresh, let first = items.first, let files = pending.files(waiting: 0.5), !files.isEmpty else {
            return super.beginDraggingSession(with: items, event: event, source: source)
        }
        let dragged = files.enumerated().map { index, file -> NSDraggingItem in
            let item = NSDraggingItem(pasteboardWriter: file as NSURL)
            if index == 0 {
                item.draggingFrame = first.draggingFrame
                item.imageComponentsProvider = first.imageComponentsProvider   // 跟着鼠标的还是网页画的那块（封面和歌名）
            } else {
                item.setDraggingFrame(first.draggingFrame, contents: nil)
            }
            return item
        }
        return super.beginDraggingSession(with: dragged, event: event, source: source)
    }

    // ---------- 网页要的系统功能 ----------

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = parameters.allowsDirectories
        panel.canChooseFiles = true
        guard let window else { return completionHandler(panel.runModal() == .OK ? panel.urls : nil) }
        panel.beginSheetModal(for: window) { completionHandler($0 == .OK ? panel.urls : nil) }
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if url.host == server?.host, url.port == server?.port { return decisionHandler(.allow) }
        if ["http", "https", "mailto"].contains(url.scheme ?? "") { NSWorkspace.shared.open(url) }
        decisionHandler(.cancel)                                    // 拖进来的文件、别的网站：不在 App 里换页
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction,
                 windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url { NSWorkspace.shared.open(url) }
        return nil
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        onShown?()
        onShown = nil
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        reload()                                                    // 网页那一边崩了：重新载入
    }
}

/// 网页发来的消息转给 PageView。WebKit 会一直拿着收消息的对象，直接给 PageView 会互相拿着、谁都放不掉，所以中间隔一层弱引用。
private final class MessageRelay: NSObject, WKScriptMessageHandler {
    private weak var page: PageView?

    init(_ page: PageView) { self.page = page }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        page?.received(message)
    }
}

/// 一次拖动要的原文件：一收到网页的消息就去问服务，系统开始拖的时候最多再等一小会儿。
private final class PendingDrag {
    private let created = Date()
    private let done = DispatchSemaphore(value: 0)
    private var found: [URL] = []

    init(url: URL, ids: [String]) {
        URLSession.shared.dataTask(with: URLRequest(url: url, timeoutInterval: 2)) { [self] data, _, _ in
            found = data.map { Originals.files(from: $0, order: ids) } ?? []
            done.signal()
        }.resume()
    }

    /// 网页说完到系统开始拖，正常只隔几十毫秒；太久的是没拖成的那次，不算。
    var isFresh: Bool { -created.timeIntervalSinceNow < 3 }

    func files(waiting seconds: TimeInterval) -> [URL]? {
        done.wait(timeout: .now() + seconds) == .success ? found : nil
    }
}
