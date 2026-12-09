import Foundation

/// 端口：hiSound 默认用 4391。那里已经有 hiSound 在跑（比如在终端里开的），App 就直接用它；
/// 被别的程序占了，往后找一个空着的。
public enum Ports {
    public static let preferred = 4391
    public static let fallbacks = Array(4392...4399)

    /// 本机这个端口现在能不能用（试着占一下马上放开）。和服务一样允许「刚停的服务留下的连接」：
    /// 服务停了以后系统还会把它的旧连接留半分钟，服务自己照样能占上这个端口，这里不能因此说被占了。
    public static func isFree(_ port: Int) -> Bool {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { return false }
        defer { close(fd) }
        var on: Int32 = 1
        setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &on, socklen_t(MemoryLayout<Int32>.size))
        var address = sockaddr_in()
        address.sin_family = sa_family_t(AF_INET)
        address.sin_port = in_port_t(UInt16(port).bigEndian)
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        let bound = withUnsafePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(fd, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) }
        }
        return bound == 0
    }

    /// 认 hiSound 用的是 App 本来就要用的那个接口（/api/originals，拖出原文件时问路径）：
    /// 回话里有 paths 和 library 两样就是 hiSound，library 是它用的曲库文件夹。不是的回 nil。
    public static func hiSoundLibrary(in answer: Data) -> URL? {
        guard let object = try? JSONSerialization.jsonObject(with: answer) as? [String: Any], object["paths"] is [String: Any],
              let library = object["library"] as? String, !library.isEmpty else { return nil }
        return URL(fileURLWithPath: library)
    }

    /// 问一下这个端口上的是不是 hiSound，是就回它用的曲库；问不通、不是都回 nil。最多等 timeout 秒。
    public static func hiSoundLibrary(on port: Int, timeout: TimeInterval = 1) -> URL? {
        guard let url = URL(string: "http://127.0.0.1:\(port)/api/originals") else { return nil }
        var request = URLRequest(url: url, timeoutInterval: timeout)
        request.cachePolicy = .reloadIgnoringLocalCacheData
        let answer = Answer()
        URLSession.shared.dataTask(with: request) { data, response, _ in
            answer.set((response as? HTTPURLResponse)?.statusCode == 200 ? data.flatMap(hiSoundLibrary(in:)) : nil)
        }.resume()
        return answer.wait(timeout + 0.5)
    }

    public static func hasHiSound(_ port: Int, timeout: TimeInterval = 1) -> Bool {
        hiSoundLibrary(on: port, timeout: timeout) != nil
    }

    /// 用哪个端口、是不是已经有 hiSound 在上面跑。preferred 上有 hiSound 就用它；空着就用它；被别的占了往后找空的。都不行回 nil。
    public static func choose(preferred: Int = preferred, fallbacks: [Int] = fallbacks, hasHiSound: (Int) -> Bool = { hasHiSound($0) },
                              isFree: (Int) -> Bool = isFree) -> (port: Int, running: Bool)? {
        if hasHiSound(preferred) { return (preferred, true) }
        if isFree(preferred) { return (preferred, false) }
        return fallbacks.first(where: isFree).map { ($0, false) }
    }
}

/// 后台回来的答案：等它回来，等到时间到还没回就当没有（之后再回来也不改了）。
private final class Answer: @unchecked Sendable {
    private let lock = NSLock()
    private let done = DispatchSemaphore(value: 0)
    private var value: URL?

    func set(_ answer: URL?) {
        lock.withLock { value = answer }
        done.signal()
    }

    func wait(_ seconds: TimeInterval) -> URL? {
        done.wait(timeout: .now() + seconds) == .success ? lock.withLock { value } : nil
    }
}
