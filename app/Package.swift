// swift-tools-version:5.9
// hiSound 的 Mac App（规格-05）：一个窗口装着同一个网页，打开 App 时启动本机小服务，退出时停掉。
// HiSoundCore 是不碰窗口的那部分（找 Python、挑端口、读令牌、读原文件路径），测试直接调它；
// hiSound 是 App 本身；make-icon 画 App 图标（构建脚本 scripts/app/build_app.py 调它）。
import PackageDescription

let package = Package(
    name: "hiSound",
    platforms: [.macOS(.v14)],
    targets: [
        .target(name: "HiSoundCore", path: "Sources/HiSoundCore"),
        .executableTarget(name: "hiSound", dependencies: ["HiSoundCore"], path: "Sources/hiSound"),
        .executableTarget(name: "make-icon", dependencies: ["HiSoundCore"], path: "Sources/make-icon"),
        .testTarget(name: "HiSoundCoreTests", dependencies: ["HiSoundCore"], path: "Tests/HiSoundCoreTests"),
    ]
)
