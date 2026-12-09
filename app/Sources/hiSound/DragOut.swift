import AppKit
import HiSoundCore

/// 拖歌、拖音效出窗口时拖的是曲库里的原文件（规格-05、工单-023）。
/// 网页开始拖时说一声拖的是哪几首（web/app/native.js），这里马上去问服务它们的原文件在哪；
/// 等 WebKit 把拖动交给系统时，把要拖的东西换成这几个文件。WebKit 交给系统有两种走法（看系统里 WebKit 的版本），PageView 两种都接。
final class DragOut {
    private let created = Date()
    private let done = DispatchSemaphore(value: 0)
    private let lock = NSLock()
    private var found: [URL] = []

    /// 网页说完马上问服务（base 是服务的地址）。
    init?(base: URL, ids: [String]) {
        guard !ids.isEmpty, let url = Originals.request(base: base, ids: ids) else { return nil }
        URLSession.shared.dataTask(with: URLRequest(url: url, timeoutInterval: 2)) { [self] data, _, _ in
            let files = data.map { Originals.files(from: $0, order: ids) } ?? []
            lock.withLock { found = files }
            done.signal()
        }.resume()
    }

    /// 要拖的原文件。网页说完到系统开始拖，正常只隔几十毫秒：隔了一秒以上的是没拖成的那次，不算。
    /// 服务就在本机，平时几毫秒就回话；这时鼠标刚按下拖动，最多等一秒，问不到回 nil（照 WebKit 原来的拖，只带歌名）。
    func files() -> [URL]? {
        guard -created.timeIntervalSinceNow < 1, done.wait(timeout: .now() + 1) == .success else { return nil }
        let files = lock.withLock { found }
        return files.isEmpty ? nil : files
    }

    /// 走法一（新）：WebKit 给的是一组要拖的东西。换成一个文件一项，跟着鼠标的图还用 WebKit 画的那块（封面和歌名）。
    static func items(_ files: [URL], replacing original: NSDraggingItem) -> [NSDraggingItem] {
        files.enumerated().map { index, file in
            let item = NSDraggingItem(pasteboardWriter: file as NSURL)
            if index == 0 {
                item.draggingFrame = original.draggingFrame
                item.imageComponentsProvider = original.imageComponentsProvider
            } else {
                item.setDraggingFrame(original.draggingFrame, contents: nil)
            }
            return item
        }
    }

    /// 走法二（旧）：WebKit 先把东西写上拖动用的那块板再开始拖。换成这几个文件（一个文件一项），
    /// WebKit 自己认的几样（名字里带 WebKit 的）放回第一项；歌名那段字不放回，免得接的软件当成文字。
    static func put(_ files: [URL], on pasteboard: NSPasteboard) {
        let kept = (pasteboard.types ?? []).filter { $0.rawValue.localizedCaseInsensitiveContains("webkit") }
            .compactMap { type in pasteboard.data(forType: type).map { (type, $0) } }
        pasteboard.clearContents()
        pasteboard.writeObjects(files as [NSURL])
        pasteboard.addTypes(kept.map(\.0), owner: nil)
        kept.forEach { pasteboard.setData($0.1, forType: $0.0) }
    }
}
