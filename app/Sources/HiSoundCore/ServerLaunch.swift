import Foundation

/// 怎么启动本机小服务：用哪个 python3、带什么参数和环境变量、在哪个文件夹里跑、日志写到哪。只算，不启动（启动在 App 里）。
public struct ServerLaunch: Equatable {
    public let executable: String
    public let arguments: [String]
    public let environment: [String: String]
    public let directory: URL
    public let log: URL

    /// root 是 hiSound 的程序文件夹（里面有 server/、web/、data/），library 是曲库，options 是开发时从命令行给的（假曲库、别的端口）。
    public init(python: String, root: URL, library: URL, port: Int, options: LaunchOptions = LaunchOptions(),
                base: [String: String] = ProcessInfo.processInfo.environment) {
        executable = python
        // -I 不读别处的设置；-X utf8 让中文文件名、日志不受系统语言设置影响（-I 会忽略 PYTHONUTF8 这类环境变量，只能用参数）
        arguments = ["-I", "-X", "utf8", root.appendingPathComponent("server/server.py").path, library.path]
        var env = base
        env["HISOUND_PORT"] = String(port)
        // 从 App 打开时 PATH 只有系统的几个文件夹，找不到 Homebrew 装的 ffmpeg（画波形要用），补上
        let path = env["PATH"] ?? "/usr/bin:/bin:/usr/sbin:/sbin"
        env["PATH"] = (PythonFinder.homebrew.filter { !path.split(separator: ":").contains(Substring($0)) } + [path])
            .joined(separator: ":")
        if let data = options.data { env["HISOUND_DATA"] = data.path }
        if let fake = options.fakeShazam { env["HISOUND_FAKE_SHAZAM"] = fake.path }
        environment = env
        directory = root
        log = Self.log(root: root, options: options)
    }

    /// 服务日志在哪：运行记录文件夹（默认程序文件夹的 data/）里的 server.log。App 自己的话也记在这里。
    public static func log(root: URL, options: LaunchOptions) -> URL {
        (options.data ?? root.appendingPathComponent("data")).appendingPathComponent("server.log")
    }
}

/// 开发时给 App 的命令行参数：--library 假曲库、--port 端口、--data 运行记录放哪、--fake-shazam 认歌用的查表、
/// --snapshot 网页画好后把整个窗口（连同左上角三个圆钮）存成一张图（看样子用，不用屏幕录制权限）。平时双击打开一个都没有。
public struct LaunchOptions: Equatable {
    public var library: URL?
    public var port: Int?
    public var data: URL?
    public var fakeShazam: URL?
    public var snapshot: URL?

    public init(library: URL? = nil, port: Int? = nil, data: URL? = nil, fakeShazam: URL? = nil, snapshot: URL? = nil) {
        self.library = library
        self.port = port
        self.data = data
        self.fakeShazam = fakeShazam
        self.snapshot = snapshot
    }

    /// 认得的参数挨个读；macOS 自己塞的（比如 -NSDocumentRevisionsDebugMode YES）和不认得的都跳过。
    public init(arguments: [String]) {
        self.init()
        var rest = arguments.dropFirst()[...]
        while let key = rest.popFirst() {
            guard key.hasPrefix("--"), let value = rest.popFirst() else { continue }
            let url = URL(fileURLWithPath: (value as NSString).expandingTildeInPath).standardizedFileURL
            switch key {
            case "--library": library = url
            case "--port": port = Int(value)
            case "--data": data = url
            case "--fake-shazam": fakeShazam = url
            case "--snapshot": snapshot = url
            default: break
            }
        }
    }
}
