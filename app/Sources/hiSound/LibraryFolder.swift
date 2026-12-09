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

    /// 为什么要选：第一次打开、记着的那个找不到了、从菜单换。
    enum Reason {
        case firstTime, missing, change
    }

    /// 打开 App 时要选的原因：记过但现在找不到了，还是从没选过。
    static var openingReason: Reason {
        UserDefaults.standard.string(forKey: key) == nil ? .firstTime : .missing
    }

    /// 弹出选文件夹的框；选了就记住并返回，取消回 nil。
    static func choose(_ reason: Reason, window: NSWindow?) -> URL? {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        panel.prompt = "用这个曲库"
        switch reason {
        case .firstTime: panel.message = "第一次打开 hiSound：选你的曲库文件夹（里面每首歌一个文件夹）。以后会记住，菜单里可以换。"
        case .missing: panel.message = "上次用的曲库文件夹找不到了（挪走了，或者在没接上的外接盘里）。再选一次曲库文件夹（里面每首歌一个文件夹）。"
        case .change: panel.message = "换一个曲库文件夹（里面每首歌一个文件夹）。"
        }
        if let current = remembered() { panel.directoryURL = current.deletingLastPathComponent() }
        guard panel.runModal() == .OK, let folder = panel.url else { return nil }
        UserDefaults.standard.set(folder.path, forKey: key)
        return folder
    }
}
