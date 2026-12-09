import AppKit
import WebKit

/// 开发时看样子用（启动参数 --snapshot 图片路径）：网页画好以后，把整个窗口画成一张 PNG。网页那块是 WebKit 自己拍的；
/// 左上角三个圆钮系统不让画进图片，按它们的位置和大小画成红黄绿三个圆点。不用屏幕录制权限，也不用把窗口拿到前台；拍完 App 照常开着。
enum WindowSnapshot {
    static func take(_ window: NSWindow, page: WKWebView, to file: URL, after delay: TimeInterval = 1.5) {
        DispatchQueue.main.asyncAfter(deadline: .now() + delay) {
            page.takeSnapshot(with: nil) { image, _ in
                guard let image, let content = window.contentView else { return }
                let size = content.bounds.size, scale = window.backingScaleFactor
                guard let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(size.width * scale), pixelsHigh: Int(size.height * scale),
                                                 bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                                                 bytesPerRow: 0, bitsPerPixel: 0) else { return }
                rep.size = size
                NSGraphicsContext.saveGraphicsState()
                NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
                window.backgroundColor.setFill()
                NSRect(origin: .zero, size: size).fill()
                image.draw(in: page.convert(page.bounds, to: content))
                let lights: [(NSWindow.ButtonType, NSColor)] = [(.closeButton, .systemRed), (.miniaturizeButton, .systemYellow), (.zoomButton, .systemGreen)]
                for (kind, color) in lights {
                    guard let button = window.standardWindowButton(kind) else { continue }
                    let frame = button.convert(button.bounds, to: nil), side = min(frame.width, frame.height)
                    color.setFill()
                    NSBezierPath(ovalIn: NSRect(x: frame.midX - side / 2, y: frame.midY - side / 2, width: side, height: side)).fill()
                }
                NSGraphicsContext.restoreGraphicsState()
                try? rep.representation(using: .png, properties: [:])?.write(to: file)
            }
        }
    }
}
