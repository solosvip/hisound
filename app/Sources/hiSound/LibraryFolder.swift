import AppKit

/// 曲库文件夹：第一次打开 App 时让你选一次，记在本机设置里（不进仓库），以后直接用；菜单「换曲库文件夹…」可以换。
enum LibraryFolder {
    private static let key = "libraryPath"

    /// 记着的、而且还在的那个文件夹。
    static func remembered() -> URL? {
        guard let path = UserDefaults.standard.string(forKey: key) else { return nil }
        var folder: ObjCBool = false
        return FileManager.default.fileExists(atPath: path, isDirectory: &folder) && folder.boolValue ? URL(fileURLWithPath: path) : nil
    }

    /// 弹出选文件夹的框；选了就记住并返回，取消回 nil。
    static func choose(firstTime: Bool, window: NSWindow?) -> URL? {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        panel.prompt = "用这个曲库"
        panel.message = firstTime ? "第一次打开 hiSound：选你的曲库文件夹（里面每首歌一个文件夹）。以后会记住，菜单里可以换。"
            : "换一个曲库文件夹（里面每首歌一个文件夹）。"
        if let current = remembered() { panel.directoryURL = current.deletingLastPathComponent() }
        guard panel.runModal() == .OK, let folder = panel.url else { return nil }
        UserDefaults.standard.set(folder.path, forKey: key)
        return folder
    }
}
