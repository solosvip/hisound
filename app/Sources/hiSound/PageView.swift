import AppKit
import HiSoundCore
import WebKit

/// 装网页的那块（规格-05）。和在浏览器里打开不一样的几处：
/// - 一打开就告诉网页「在 App 里」：<html> 加 is-app，写上标题栏那一条的高（--app-titlebar-height），网页据此让开。
/// - 悬停试听不用先点一下页面就能出声（浏览器要先有一次点击才让放声音）。
/// - 网页里「选文件」弹出系统的选文件框；点到别的网站的链接用默认浏览器打开，不在 App 里换页。
/// - 拖歌、拖音效出窗口时拖的是曲库里的原文件（DragOut.swift）。
/// - 网页没打开（服务没回话）时说一声，不留一块空白。
/// - 网页里的设置框（web/app/settings.js）要 App 换曲库、在访达中显示曲库、选新的音效库；菜单「设置…」打开这个框。
final class PageView: WKWebView, WKUIDelegate, WKNavigationDelegate {
    /// 服务的地址（http://127.0.0.1:端口/）。
    var server: URL?
    /// 网页第一次画好时调一次。
    var onShown: (() -> Void)?
    /// 网页没打开时调（给的是原因）。
    var onLoadFailed: ((Error) -> Void)?
    /// 网页要 App 做一件事时调（给的是哪件：chooseLibrary 换曲库、revealLibrary 在访达中显示曲库、chooseSfxLibrary 选新的音效库）。
    var onRequest: ((String) -> Void)?
    private var dragOut: DragOut?

    init(titlebarHeight: CGFloat, paper: NSColor) {
        let config = WKWebViewConfiguration()
        config.mediaTypesRequiringUserActionForPlayback = []
        config.userContentController.addUserScript(Self.markScript(titlebarHeight))
        super.init(frame: .zero, configuration: config)
        Self.legacyDragHook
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

    /// 网页一打开（<html> 有了、别的还没开始）就跑：标上 is-app，写上标题栏那一条的高。
    private static func markScript(_ height: CGFloat) -> WKUserScript {
        let source = "document.documentElement.classList.add('is-app');"
            + "document.documentElement.style.setProperty('--app-titlebar-height', '\(Int(height))px');"
        return WKUserScript(source: source, injectionTime: .atDocumentStart, forMainFrameOnly: true)
    }

    /// 进出全屏时改那一条的高：眼前的网页马上改，以后重新载入也按新的高。
    func setTitlebarHeight(_ height: CGFloat) {
        let scripts = configuration.userContentController
        scripts.removeAllUserScripts()
        scripts.addUserScript(Self.markScript(height))
        evaluateJavaScript("document.documentElement.style.setProperty('--app-titlebar-height', '\(Int(height))px');")
    }

    /// 打开网页里的设置框（菜单「hiSound › 设置…」）。
    func openSettings() {
        evaluateJavaScript("window.dispatchEvent(new Event('hisound:settings'));")
    }

    /// 选好了新的音效库（工单-029）：把完整路径交给网页（web/app/main.js 接着交给服务）。
    func sfxLibraryChosen(_ folder: URL) {
        guard let data = try? JSONSerialization.data(withJSONObject: [folder.path]), let list = String(data: data, encoding: .utf8) else { return }
        evaluateJavaScript("window.dispatchEvent(new CustomEvent('hisound:sfx-library', { detail: \(list)[0] }));")
    }

    /// 网页说给 App 听的：开始拖歌时说要拖哪几首（马上去问服务原文件在哪）；设置框里点了按钮，交给 onRequest。
    fileprivate func received(_ message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], let type = body["type"] as? String else { return }
        guard type == "drag" else { return onRequest?(type) ?? () }
        guard let ids = body["ids"] as? [String], let server else { return }
        dragOut = DragOut(base: server, ids: ids)
    }

    // ---------- 拖出原文件（DragOut.swift） ----------

    /// 取走网页刚说的那次拖歌的原文件；没有就回 nil（照 WebKit 原来的拖）。
    private func takeOriginals() -> [URL]? {
        defer { dragOut = nil }
        return dragOut?.files()
    }

    override func beginDraggingSession(with items: [NSDraggingItem], event: NSEvent, source: NSDraggingSource) -> NSDraggingSession {
        guard let first = items.first, let files = takeOriginals() else { return super.beginDraggingSession(with: items, event: event, source: source) }
        return super.beginDraggingSession(with: DragOut.items(files, replacing: first), event: event, source: source)
    }

    /// 走法二：WebKit 平常拖东西用的是 NSView 的旧方法 dragImage(_:at:offset:event:pasteboard:source:slideBack:)。
    /// Swift 不让重写这个旧方法，这里用 Objective-C 的办法给 PageView 补上同名方法：先换掉拖动板上的东西，再照原样往下交。
    private static let legacyDragHook: Void = {
        let selector = NSSelectorFromString("dragImage:at:offset:event:pasteboard:source:slideBack:")
        guard let inherited = class_getInstanceMethod(WKWebView.self, selector) else { return }
        typealias Call = @convention(c) (AnyObject, Selector, NSImage, NSPoint, NSSize, NSEvent?, NSPasteboard, AnyObject, ObjCBool) -> Void
        let original = unsafeBitCast(method_getImplementation(inherited), to: Call.self)
        let hook: @convention(block) (PageView, NSImage, NSPoint, NSSize, NSEvent?, NSPasteboard, AnyObject, ObjCBool) -> Void = {
            view, image, point, offset, event, pasteboard, source, slideBack in
            if let files = view.takeOriginals() { DragOut.put(files, on: pasteboard) }
            original(view, selector, image, point, offset, event, pasteboard, source, slideBack)
        }
        class_addMethod(PageView.self, selector, imp_implementationWithBlock(hook), method_getTypeEncoding(inherited))
    }()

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

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        loadFailed(error)
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        loadFailed(error)
    }

    /// 自己取消的（拖进来的文件不让换页、换了地址）不算没打开。102 是 WebKit 的「换页被拦下了」。
    private func loadFailed(_ error: Error) {
        let failure = error as NSError
        let cancelled = (failure.domain == NSURLErrorDomain && failure.code == NSURLErrorCancelled)
            || (failure.domain == "WebKitErrorDomain" && failure.code == 102)
        if !cancelled { onLoadFailed?(error) }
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
