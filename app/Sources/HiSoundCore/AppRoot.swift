import Foundation

/// hiSound 的程序文件夹（里面有 server/、web/、data/）。App 不把服务和网页装进自己肚子里，而是直接用这个文件夹里的：
/// 仓库更新以后，重开 App 就是新的（ADR-0001）。构建脚本把它的位置写进 App 的 Info.plist（HiSoundRoot）；
/// 用 swift run 直接跑时，从程序所在的位置往上找。
public enum AppRoot {
    public static let infoKey = "HiSoundRoot"

    public static func isRoot(_ folder: URL, exists: (String) -> Bool = { FileManager.default.fileExists(atPath: $0) }) -> Bool {
        exists(folder.appendingPathComponent("server/server.py").path) && exists(folder.appendingPathComponent("web/index.html").path)
    }

    /// 先看 Info.plist 写的，再从 executable 往上找最多八层。都不是回 nil。
    public static func find(info: String?, executable: URL, exists: (String) -> Bool = { FileManager.default.fileExists(atPath: $0) }) -> URL? {
        if let info, !info.isEmpty, isRoot(URL(fileURLWithPath: info), exists: exists) { return URL(fileURLWithPath: info) }
        var folder = executable.deletingLastPathComponent()
        for _ in 0..<8 {
            if isRoot(folder, exists: exists) { return folder }
            folder.deleteLastPathComponent()
        }
        return nil
    }
}
