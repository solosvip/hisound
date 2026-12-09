import AppKit
import HiSoundCore

/// 本机小服务（server/server.py）：App 打开时启动、退出时停掉（规格-05）。
/// - 4391 上已经有 hiSound 在跑（比如在终端里开的），就直接用它，退出时也不停它（不是 App 启动的）。
/// - 服务中途停了（有人把它停掉好换上新代码）：先等几秒，有人又开了一个就用那个；没有就用程序文件夹里现在的代码再启动一个。
///   网页跟着重新载入。一分钟里停了三次以上就不再自己启动，告诉你看服务日志。
/// 启动、等服务准备好都在后台做，结果回到主线程再记下来、通知窗口。
/// 已知不管的：App 被强制退出或崩了，它启动的服务会留着；下次打开 App 会接上它，但当成别人开的，退出时不停。
final class ServerRunner {
    let root: URL
    /// 要用的曲库（选的、记着的）。
    let library: URL
    /// 现在的服务真正用的曲库：接上终端里开的服务时，是它的曲库，不一定是上面那个。
    private(set) var served: URL
    var onReady: ((URL) -> Void)?
    var onRestarted: ((URL) -> Void)?
    var onFailure: ((String) -> Void)?
    /// 是不是 App 自己启动的（不是的退出时不停）。
    private(set) var owned = false
    private(set) var port = Ports.preferred
    private let options: LaunchOptions
    private var budget = RestartBudget()
    private var watchdog: Timer?
    private var checking = false
    // 后台、主线程都会碰的两样，用锁：App 自己启动的那个服务进程（一启动就记下，还在等它准备好时退出 App 也停得掉），停没停
    private let lock = NSLock()
    private var launched: Process?
    private var stopped = false

    var base: URL { URL(string: "http://127.0.0.1:\(port)/")! }
    var launchLog: URL { ServerLaunch.log(root: root, options: options) }
    private var stopping: Bool { lock.withLock { stopped } }

    init(root: URL, library: URL, options: LaunchOptions) {
        self.root = root
        self.library = library
        served = library
        self.options = options
    }

    func start() {
        lock.withLock { stopped = false }
        run({ try self.bringUp() }, then: { self.onReady?($0) })
    }

    /// 停掉自己启动的服务：先客气地请它停，三秒还没停就强行停。停了以后，后台还没做完的启动也不再接着做。
    /// 不给 then：等它停了才回来（退出 App 时）；给 then：在后台等，停了再回主线程调 then（换曲库时，窗口不卡）。
    func stop(then: (() -> Void)? = nil) {
        let process = lock.withLock { () -> Process? in
            stopped = true
            return launched
        }
        watchdog?.invalidate()
        let wait = {
            guard let process, process.isRunning else { return }
            process.terminate()
            for _ in 0..<30 where process.isRunning { usleep(100_000) }
            if process.isRunning { kill(process.processIdentifier, SIGKILL) }
        }
        guard let then else { return wait() }
        DispatchQueue.global(qos: .userInitiated).async {
            wait()
            DispatchQueue.main.async(execute: then)
        }
    }

    // ---------- 后台：找端口、启动、等它准备好 ----------

    private struct Started {
        let port: Int
        let process: Process?                                     // nil：用的是别人开的
        let library: URL
    }

    private struct Failure: Error {
        let message: String
    }

    private func bringUp() throws -> Started {
        let preferred = options.port ?? Ports.preferred, fallbacks = options.port == nil ? Ports.fallbacks : []
        guard let choice = Ports.choose(preferred: preferred, fallbacks: fallbacks) else {
            let range = fallbacks.last.map { "\(preferred) 到 \($0) 这几个端口都" } ?? "端口 \(preferred) "
            throw Failure(message: range + "被别的程序占着。")
        }
        return choice.running ? adopted(choice.port) : try launch(on: choice.port)
    }

    private func adopted(_ port: Int, library served: URL? = nil) -> Started {
        Started(port: port, process: nil, library: served ?? Ports.hiSoundLibrary(on: port) ?? library)
    }

    private func launch(on port: Int) throws -> Started {
        guard let python = PythonFinder.find(override: UserDefaults.standard.string(forKey: "python")) else {
            throw Failure(message: "这台 Mac 上找不到 3.10 以上的 python3。用 Homebrew 装一个（brew install python），再打开 hiSound。")
        }
        let plan = ServerLaunch(python: python, root: root, library: library, port: port, options: options)
        let log = try openLog()
        let process = Process()
        process.executableURL = URL(fileURLWithPath: plan.executable)
        process.arguments = plan.arguments
        process.environment = plan.environment
        process.currentDirectoryURL = plan.directory
        process.standardOutput = log
        process.standardError = log
        process.terminationHandler = { [weak self] ended in DispatchQueue.main.async { self?.exited(ended) } }
        try process.run()
        let keep = lock.withLock { () -> Bool in
            if !stopped { launched = process }
            return !stopped
        }
        guard keep else {
            process.terminate()
            throw Failure(message: "App 正在退出。")
        }
        for _ in 0..<150 {                                         // 最多等 30 秒：曲库大的话第一次要读一会儿
            guard !stopping else { throw Failure(message: "App 正在退出。") }   // 进程 stop() 已经停了
            guard process.isRunning else { throw Failure(message: "服务一启动就停了，原因写在服务日志里。") }
            if Ports.hasHiSound(port, timeout: 0.5) { return Started(port: port, process: process, library: library) }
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
                    guard !self.stopping else { return }            // 等的时候换了曲库或退出了：不再接这个服务
                    self.take(started)
                    done(self.base)
                }
            } catch {
                guard !self.stopping else { return }
                let message = (error as? Failure)?.message ?? "启动服务时出错：\(error.localizedDescription)"
                self.note("服务没启动起来：\(message)")
                DispatchQueue.main.async { self.onFailure?(message) }
            }
        }
    }

    /// App 自己的话也记进服务日志（菜单「看服务日志」打开的那个），出了事一个地方看全。
    func note(_ text: String) {
        guard let log = try? openLog() else { return }
        defer { try? log.close() }
        log.write(Data("\(Date().formatted(date: .numeric, time: .standard)) App：\(text)\n".utf8))
    }

    /// 服务日志：没有就建上，接着往后写。
    private func openLog() throws -> FileHandle {
        try? FileManager.default.createDirectory(at: launchLog.deletingLastPathComponent(), withIntermediateDirectories: true)
        if !FileManager.default.fileExists(atPath: launchLog.path) { FileManager.default.createFile(atPath: launchLog.path, contents: nil) }
        let log = try FileHandle(forWritingTo: launchLog)
        log.seekToEndOfFile()
        return log
    }

    // ---------- 主线程：记下现在用的是哪个服务，盯着它 ----------

    private func take(_ started: Started) {
        port = started.port
        served = started.library
        owned = started.process != nil
        if !owned { lock.withLock { launched = nil } }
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
        let ours = lock.withLock { () -> Bool in
            guard launched === ended else { return false }
            launched = nil
            return true
        }
        guard ours, !stopping else { return }
        owned = false
        restart()
    }

    private func restart() {
        watchdog?.invalidate()
        guard budget.allow() else {
            note("服务一分钟里停了好几次，不再自己启动")
            return onFailure?("服务一分钟里停了好几次，原因写在服务日志里。") ?? ()
        }
        note("服务停了，等三秒看有没有人重开，没有就自己启动")
        let port = port
        run({
            for _ in 0..<15 {                                       // 有人正在换上新代码：等它三秒
                if let served = Ports.hiSoundLibrary(on: port, timeout: 0.3) { return self.adopted(port, library: served) }
                usleep(200_000)
            }
            return Ports.isFree(port) ? try self.launch(on: port) : try self.bringUp()
        }, then: { self.onRestarted?($0) })
    }
}
