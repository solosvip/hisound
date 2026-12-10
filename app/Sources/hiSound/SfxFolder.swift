import AppKit

/// 音效库文件夹（工单-029）：设置框里点音效库的「更换…」时弹出选文件夹的框。
/// 选好的位置交回网页，由服务记在本机设置里、马上换过去（App 自己不另记，也不用重开服务）。
enum SfxFolder {
    /// 弹出选文件夹的框，从 near（曲库）旁边开始找；选了回那个文件夹，取消回 nil。
    static func choose(near library: URL?) -> URL? {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        panel.prompt = "用这个音效库"
        panel.message = "换一个音效库文件夹（里面大类、小类各是一层文件夹）。"
        if let library { panel.directoryURL = library.deletingLastPathComponent() }
        guard panel.runModal() == .OK else { return nil }
        return panel.url
    }
}
