import Foundation
import XCTest
@testable import HiSoundCore

/// App 里不碰窗口的那部分：找 Python、挑端口、启动服务的参数、读令牌、读原文件路径、找程序文件夹。
final class PythonFinderTests: XCTestCase {
    func testPicksTheFirstPythonThatIsNewEnough() {
        let versions = ["/opt/homebrew/bin/python3": (3, 9), "/usr/local/bin/python3": (3, 12), "/usr/bin/python3": (3, 9)]
        let found = PythonFinder.find(exists: { versions[$0] != nil }, versionOf: { versions[$0] })
        XCTAssertEqual(found, "/usr/local/bin/python3", "3.9 跑不了服务，跳过")
    }

    func testTheOneInLocalSettingsComesFirst() {
        let found = PythonFinder.find(override: " /my/python3 ", exists: { _ in true }, versionOf: { _ in (3, 14) })
        XCTAssertEqual(found, "/my/python3")
    }

    func testNothingUsableGivesNil() {
        XCTAssertNil(PythonFinder.find(exists: { _ in true }, versionOf: { _ in (3, 9) }))
        XCTAssertNil(PythonFinder.find(exists: { _ in false }, versionOf: { _ in (3, 14) }))
    }

    func testReadsTheVersionLine() {
        XCTAssertTrue(PythonFinder.parseVersion("3 14\n")! == (3, 14))
        XCTAssertNil(PythonFinder.parseVersion("Python 3.14"))
    }
}

final class ServerLaunchTests: XCTestCase {
    let root = URL(fileURLWithPath: "/repo"), library = URL(fileURLWithPath: "/music/曲库")

    func testRunsTheServerFromTheProgramFolderWithTheLibrary() {
        let launch = ServerLaunch(python: "/py", root: root, library: library, port: 4391, base: ["PATH": "/usr/bin:/bin"])
        XCTAssertEqual(launch.arguments, ["-I", "-X", "utf8", "/repo/server/server.py", "/music/曲库"])
        XCTAssertEqual(launch.directory, root)
        XCTAssertEqual(launch.environment["HISOUND_PORT"], "4391")
        XCTAssertEqual(launch.log.path, "/repo/data/server.log")
        XCTAssertNil(launch.environment["HISOUND_DATA"])
    }

    func testAddsHomebrewToPathSoFfmpegIsFound() {
        let launch = ServerLaunch(python: "/py", root: root, library: library, port: 4391, base: ["PATH": "/usr/bin:/bin"])
        XCTAssertEqual(launch.environment["PATH"], "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin")
        let again = ServerLaunch(python: "/py", root: root, library: library, port: 4391, base: ["PATH": "/opt/homebrew/bin:/usr/bin"])
        XCTAssertEqual(again.environment["PATH"], "/usr/local/bin:/opt/homebrew/bin:/usr/bin", "已经有的不重复加")
    }

    func testDevelopmentOptionsGoIntoTheEnvironment() {
        let options = LaunchOptions(arguments: ["hiSound", "-NSDocumentRevisionsDebugMode", "YES", "--library", "/fake/x/../lib", "--port", "4394",
                                                "--data", "/fake/data", "--fake-shazam", "/fake/table.json", "--snapshot", "/shots/a.png", "--port"])
        XCTAssertEqual(options, LaunchOptions(library: URL(fileURLWithPath: "/fake/lib"), port: 4394, data: URL(fileURLWithPath: "/fake/data"),
                                              fakeShazam: URL(fileURLWithPath: "/fake/table.json"), snapshot: URL(fileURLWithPath: "/shots/a.png")))
        let launch = ServerLaunch(python: "/py", root: root, library: library, port: 4394, options: options, base: [:])
        XCTAssertEqual(launch.environment["HISOUND_DATA"], "/fake/data")
        XCTAssertEqual(launch.environment["HISOUND_FAKE_SHAZAM"], "/fake/table.json")
        XCTAssertEqual(launch.log.path, "/fake/data/server.log")
    }

    func testOptionsItDoesNotKnowAreSkippedWithTheirValue() {
        XCTAssertEqual(LaunchOptions(arguments: ["hiSound", "--weird", "/x", "--port", "4395"]), LaunchOptions(port: 4395), "不认得的不会被当成别的")
    }
}

final class PortsTests: XCTestCase {
    func testUsesAHiSoundAlreadyRunningOnTheUsualPort() {
        XCTAssertTrue(Ports.choose(hasHiSound: { $0 == 4391 }, isFree: { _ in false })! == (4391, true))
    }

    func testTakesTheUsualPortWhenFreeOtherwiseTheNextFreeOne() {
        XCTAssertTrue(Ports.choose(hasHiSound: { _ in false }, isFree: { _ in true })! == (4391, false))
        XCTAssertTrue(Ports.choose(hasHiSound: { _ in false }, isFree: { $0 == 4393 })! == (4393, false))
        XCTAssertNil(Ports.choose(hasHiSound: { _ in false }, isFree: { _ in false }))
    }

    /// 在本机开一个在听的端口（系统挑号），回 (编号, 端口)。
    private func listening() -> (fd: Int32, port: Int) {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        var address = sockaddr_in()
        address.sin_family = sa_family_t(AF_INET)
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        var size = socklen_t(MemoryLayout<sockaddr_in>.size)
        let ok = withUnsafeMutablePointer(to: &address) { pointer in
            pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { Darwin.bind(fd, $0, size) == 0 && getsockname(fd, $0, &size) == 0 }
        }
        XCTAssertTrue(ok && Darwin.listen(fd, 1) == 0)
        return (fd, Int(UInt16(bigEndian: address.sin_port)))
    }

    func testAPortAnotherProgramListensOnIsNotFree() {
        let (fd, port) = listening()
        defer { close(fd) }
        XCTAssertFalse(Ports.isFree(port))
    }

    func testAPortWhoseServerJustStoppedIsFree() {
        // 服务那边先挂断一个连接、对面也挂断（服务这头的连接系统会留半分钟），再停掉服务：服务马上重开能占上，这里也要说能用
        let (server, port) = listening()
        let client = socket(AF_INET, SOCK_STREAM, 0)
        var address = sockaddr_in()
        address.sin_family = sa_family_t(AF_INET)
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        address.sin_port = in_port_t(UInt16(port).bigEndian)
        let connected = withUnsafePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { Darwin.connect(client, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) == 0 }
        }
        XCTAssertTrue(connected)
        let accepted = Darwin.accept(server, nil, nil)
        close(accepted)
        usleep(50_000)
        close(client)
        usleep(50_000)
        close(server)
        XCTAssertTrue(Ports.isFree(port))
    }

    func testRecognisesHiSoundAndTheLibraryItServes() {
        let answer = Data(#"{"library": "/Music/曲库", "paths": {}}"#.utf8)
        XCTAssertEqual(Ports.hiSoundLibrary(in: answer), URL(fileURLWithPath: "/Music/曲库"))
        XCTAssertNil(Ports.hiSoundLibrary(in: Data(#"{"paths": {}}"#.utf8)), "旧版服务没说曲库：当成不是（App 要用的它答不全）")
        XCTAssertNil(Ports.hiSoundLibrary(in: Data("<title>hiSound</title>".utf8)), "别的程序、网页")
        XCTAssertNil(Ports.hiSoundLibrary(in: Data(#"{"library": "/Music", "paths": []}"#.utf8)))
    }
}

final class RestartBudgetTests: XCTestCase {
    func testRestartsUpToThreeTimesAMinuteThenGivesUp() {
        var budget = RestartBudget()
        let start = Date(timeIntervalSinceReferenceDate: 0)
        XCTAssertEqual((0..<4).map { budget.allow(at: start.addingTimeInterval(Double($0) * 10)) }, [true, true, true, false])
    }

    func testStopsLongerAgoThanAMinuteNoLongerCount() {
        var budget = RestartBudget()
        let start = Date(timeIntervalSinceReferenceDate: 0)
        for second in [0.0, 10, 20] { XCTAssertTrue(budget.allow(at: start.addingTimeInterval(second))) }
        XCTAssertTrue(budget.allow(at: start.addingTimeInterval(61)), "0 秒那次已经过了一分钟")
        XCTAssertFalse(budget.allow(at: start.addingTimeInterval(62)))
    }
}

final class LogoTests: XCTestCase {
    func testReadsTheBarsOutOfThePageLogo() throws {
        let file = URL(fileURLWithPath: #filePath).deletingLastPathComponent().appendingPathComponent("../../../web/app/icons.js").standardized
        let bars = Logo.bars(iconsJS: try String(contentsOf: file, encoding: .utf8))
        XCTAssertEqual(bars.count, 3, "App 图标照页面标志的三根竖条画")
        XCTAssertTrue(bars.allSatisfy { CGRect(x: 0, y: 0, width: 16, height: 16).contains($0) }, "都在 16 见方的格子里")
    }

    func testOnlyTheLogoCounts() {
        let js = #"export const OTHER = '<svg><rect x="0" y="0" width="1" height="1"/></svg>';"#
            + #"export const LOGO = '<svg viewBox="0 0 16 16"><rect x="2" y="6" width="2.5" height="6" rx="1.25"/></svg>';"#
        XCTAssertEqual(Logo.bars(iconsJS: js), [CGRect(x: 2, y: 6, width: 2.5, height: 6)])
        XCTAssertEqual(Logo.bars(iconsJS: "export const LOGO = '';"), [])
    }
}

final class TokensTests: XCTestCase {
    let css = """
    :root {
      --color-surface: #fbfaf7;
      --color-ink: #000;
      --app-sidebar-background: var(--color-surface);
      --loop-a: var(--loop-b);
      --loop-b: var(--loop-a);
    }
    """

    func testFollowsVariablesToTheColour() {
        let tokens = Tokens(css: css)
        XCTAssertEqual(tokens.value("--app-sidebar-background"), "#fbfaf7")
        let surface = tokens.rgb("--app-sidebar-background")!
        XCTAssertEqual(surface.red, 0xfb / 255.0, accuracy: 0.0001)
        XCTAssertEqual(surface.blue, 0xf7 / 255.0, accuracy: 0.0001)
        XCTAssertEqual(tokens.rgb("--color-ink")!.green, 0)
    }

    func testMissingOrLoopingGivesNil() {
        let tokens = Tokens(css: css)
        XCTAssertNil(tokens.value("--nope"))
        XCTAssertNil(tokens.value("--loop-a"))
    }

    func testTheRealTokenFileHasTheWindowColour() throws {
        let file = URL(fileURLWithPath: #filePath).deletingLastPathComponent().appendingPathComponent("../../../web/tokens.css").standardized
        let tokens = Tokens(css: try String(contentsOf: file, encoding: .utf8))
        XCTAssertNotNil(tokens.rgb("--color-surface"), "App 窗口的底色从这里读")
        XCTAssertNotNil(tokens.rgb("--color-inverse-surface"), "图标的黑底从这里读")
    }
}

final class OriginalsTests: XCTestCase {
    func testAsksForEveryIdAndEscapesPlus() {
        let url = Originals.request(base: URL(string: "http://127.0.0.1:4391/")!, ids: ["晚安，小镇", "A+B", "fx-1"])!
        XCTAssertEqual(url.path, "/api/originals")
        XCTAssertTrue(url.absoluteString.contains("id=A%2BB"))
        XCTAssertEqual(URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.map(\.value), ["晚安，小镇", "A+B", "fx-1"])
    }

    func testKeepsThePageOrderAndSkipsMissingFiles() {
        let data = Data(#"{"paths": {"b": "/lib/b/b.mp3", "a": "/lib/a/a.m4a", "gone": "/lib/gone.mp3"}}"#.utf8)
        let files = Originals.files(from: data, order: ["a", "unknown", "b", "gone"], exists: { $0 != "/lib/gone.mp3" })
        XCTAssertEqual(files.map(\.path), ["/lib/a/a.m4a", "/lib/b/b.mp3"])
        XCTAssertEqual(Originals.files(from: Data("坏的".utf8), order: ["a"]), [])
    }
}

final class AppRootTests: XCTestCase {
    let real: Set<String> = ["/repo/server/server.py", "/repo/web/index.html"]

    func testUsesTheFolderWrittenInTheApp() {
        XCTAssertEqual(AppRoot.find(info: "/repo", executable: URL(fileURLWithPath: "/elsewhere/hiSound"), exists: real.contains)?.path, "/repo")
    }

    func testOtherwiseWalksUpFromTheProgram() {
        let found = AppRoot.find(info: "/moved", executable: URL(fileURLWithPath: "/repo/app/.build/release/hiSound"), exists: real.contains)
        XCTAssertEqual(found?.path, "/repo")
        XCTAssertNil(AppRoot.find(info: nil, executable: URL(fileURLWithPath: "/tmp/hiSound"), exists: real.contains))
    }
}
