import AppKit
import HiSoundCore

/// 本机小服务（server/server.py）：App 打开时启动、退出时停掉（规格-05）。
/// - 4391 上已经有 hiSound 在跑（比如在终端里开的），就直接用它，退出时也不停它（不是 App 启动的）。
/// - 服务中途停了（有人把它停掉好换上新代码）：先等几秒，有人又开了一个就用那个；没有就用程序文件夹里现在的代码再启动一个。
///   网页跟着重新载入。一分钟里停了三次以上就不再自己启动，告诉你看服务日志。
/// 启动、等服务准备好都在后台做，结果回到主线程再记下来、通知窗口。
final class ServerRunner {
    let root: URL
    let library: URL
    var onReady: ((URL) -> Void)?
    var onRestarted: ((URL) -> Void)?
    var onFailure: ((String) -> Void)?
    /// 是不是 App 自己启动的（不是的退出时不停）。
    private(set) var owned = false
    private(set) var port = Ports.preferred
    private let options: LaunchOptions
    private var process: Process?
    private var stopping = false
    private var restarts: [Date] = []
    private var watchdog: Timer?
    private var checking = false

    var base: URL { URL(string: "http://127.0.0.1:\(port)/")! }
    var launchLog: URL { (options.data ?? root.appendingPathComponent("data")).appendingPathComponent("server.log") }

    init(root: URL, library: URL, options: LaunchOptions) {
        self.root = root
        self.library = library
        self.options = options
    }

    func start() {
        stopping = false
        run({ try self.bringUp() }, then: { self.onReady?($0) })
    }

    /// 停掉自己启动的服务：先客气地请它停，三秒还没停就强行停。
    func stop() {
        stopping = true
        watchdog?.invalidate()
        guard owned, let process, process.isRunning else { return }
        process.terminate()
        for _ in 0..<30 where process.isRunning { usleep(100_000) }
        if process.isRunning { kill(process.processIdentifier, SIGKILL) }
    }

    // ---------- 后台：找端口、启动、等它准备好 ----------

    private struct Started {
        let port: Int
        let process: Process?                                     // nil：用的是别人开的
    }

    private struct Failure: Error {
        let message: String
    }

    private func bringUp() throws -> Started {
        if let fixed = options.port {
            if Ports.hasHiSound(fixed) { return Started(port: fixed, process: nil) }
            guard Ports.isFree(fixed) else { throw Failure(message: "端口 \(fixed) 被别的程序占着。") }
            return try launch(on: fixed)
        }
        guard let choice = Ports.choose() else { throw Failure(message: "4391 到 4399 这几个端口都被别的程序占着。") }
        return choice.running ? Started(port: choice.port, process: nil) : try launch(on: choice.port)
    }

    private func launch(on port: Int) throws -> Started {
        guard let python = PythonFinder.find(override: UserDefaults.standard.string(forKey: "python")) else {
            throw Failure(message: "这台 Mac 上找不到 3.10 以上的 python3。用 Homebrew 装一个（brew install python），再打开 hiSound。")
        }
        let plan = ServerLaunch(python: python, root: root, library: library, port: port, options: options)
        try? FileManager.default.createDirectory(at: plan.log.deletingLastPathComponent(), withIntermediateDirectories: true)
        if !FileManager.default.fileExists(atPath: plan.log.path) { FileManager.default.createFile(atPath: plan.log.path, contents: nil) }
        let log = try FileHandle(forWritingTo: plan.log)
        log.seekToEndOfFile()
        let process = Process()
        process.executableURL = URL(fileURLWithPath: plan.executable)
        process.arguments = plan.arguments
        process.environment = plan.environment
        process.currentDirectoryURL = plan.directory
        process.standardOutput = log
        process.standardError = log
        process.terminationHandler = { [weak self] ended in DispatchQueue.main.async { self?.exited(ended) } }
        try process.run()
        for _ in 0..<150 {                                         // 最多等 30 秒：曲库大的话第一次要读一会儿
            guard process.isRunning else { throw Failure(message: "服务一启动就停了，原因写在服务日志里。") }
            if Ports.hasHiSound(port, timeout: 0.5) { return Started(port: port, process: process) }
            usleep(200_000)
        }
        process.terminate()
        throw Failure(message: "服务等了 30 秒还没准备好，原因可能写在服务日志里。")
    }

    private func run(_ job: @escaping () throws -> Started, then done: @escaping (URL) -> Void) {
        DispatchQueue.global(qos: .userInitiated).async {
            do {
                let started = try job()
                DispatchQueue.main.async {
                    self.take(started)
                    done(self.base)
                }
            } catch {
                let message = (error as? Failure)?.message ?? "启动服务时出错：\(error.localizedDescription)"
                self.note("服务没启动起来：\(message)")
                DispatchQueue.main.async { self.onFailure?(message) }
            }
        }
    }

    /// App 自己的话也记进服务日志（菜单「看服务日志」打开的那个），出了事一个地方看全。
    private func note(_ text: String) {
        guard let log = try? FileHandle(forWritingTo: launchLog) else { return }
        defer { try? log.close() }
        log.seekToEndOfFile()
        log.write(Data("\(Date().formatted(date: .numeric, time: .standard)) App：\(text)\n".utf8))
    }

    // ---------- 主线程：记下现在用的是哪个服务，盯着它 ----------

    private func take(_ started: Started) {
        port = started.port
        process = started.process
        owned = started.process != nil
        note(owned ? "启动了服务（端口 \(port)）" : "接上了已经在跑的服务（端口 \(port)），退出 App 时不停它")
        watchdog?.invalidate()
        guard !owned else { return }
        // 别人开的服务停了不会通知 App，隔两秒问一声
        watchdog = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in self?.checkAdopted() }
    }

    private func checkAdopted() {
        guard !checking, !stopping else { return }
        checking = true
        let port = port
        DispatchQueue.global().async {
            let alive = Ports.hasHiSound(port, timeout: 1)
            DispatchQueue.main.async {
                self.checking = false
                if !alive && !self.stopping { self.restart() }
            }
        }
    }

    private func exited(_ ended: Process) {
        guard ended === process, !stopping else { return }
        process = nil
        restart()
    }

    private func restart() {
        note("服务停了，等三秒看有没有人重开，没有就自己启动")
        watchdog?.invalidate()
        restarts = restarts.filter { -$0.timeIntervalSinceNow < 60 } + [Date()]
        guard restarts.count <= 3 else {
            return onFailure?("服务一分钟里停了好几次，原因写在服务日志里。") ?? ()
        }
        let port = port
        run({
            for _ in 0..<15 {                                       // 有人正在换上新代码：等它三秒
                if Ports.hasHiSound(port, timeout: 0.3) { return Started(port: port, process: nil) }
                usleep(200_000)
            }
            return Ports.isFree(port) ? try self.launch(on: port) : try self.bringUp()
        }, then: { self.onRestarted?($0) })
    }
}
