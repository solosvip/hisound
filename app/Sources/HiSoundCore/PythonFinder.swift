import Foundation

/// 找一个能跑本机小服务的 python3。服务用到 Python 3.10 才有的写法，系统自带的 3.9 不够。
/// 从 App 双击打开时拿不到终端里的 PATH，所以按常见的位置挨个找：先看本机设置里指定的，再看 Homebrew 装的，最后看系统自带的。
public enum PythonFinder {
    public static let minimum = (3, 10)
    /// Homebrew 装东西的地方（Apple 芯片的、Intel 的）：python3 和画波形用的 ffmpeg 都在这里。
    public static let homebrew = ["/opt/homebrew/bin", "/usr/local/bin"]
    public static let candidates = homebrew.map { $0 + "/python3" } + ["/usr/bin/python3"]

    /// 第一个存在、版本够的。override 是本机设置里写的（可以空着）；exists、versionOf 在测试里换成假的。
    public static func find(override: String? = nil, candidates: [String] = candidates,
                            exists: (String) -> Bool = { FileManager.default.isExecutableFile(atPath: $0) },
                            versionOf: (String) -> (Int, Int)? = version(of:)) -> String? {
        let all = [override].compactMap { $0?.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty } + candidates
        return all.first { exists($0) && (versionOf($0).map { $0 >= minimum } ?? false) }
    }

    /// 问这个 python3 自己是几点几版；跑不起来回 nil。
    public static func version(of python: String) -> (Int, Int)? {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: python)
        process.arguments = ["-I", "-c", "import sys; print(sys.version_info[0], sys.version_info[1])"]
        let out = Pipe()
        process.standardOutput = out
        process.standardError = FileHandle.nullDevice
        do {
            try process.run()
        } catch {
            return nil
        }
        process.waitUntilExit()
        let text = String(decoding: out.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
        return parseVersion(text)
    }

    /// 「3 14」这样的一行 → (3, 14)。
    public static func parseVersion(_ text: String) -> (Int, Int)? {
        let parts = text.split(whereSeparator: \.isWhitespace).compactMap { Int($0) }
        return parts.count == 2 ? (parts[0], parts[1]) : nil
    }
}
