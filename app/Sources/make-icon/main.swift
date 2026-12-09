import AppKit
import HiSoundCore

// 画 hiSound 的 App 图标（规格-05）。图案是页面左上角那个标志（三根圆头的竖条，像音量跳动），
// 放进 macOS 标准的图标外形里（1024 的画布，图标 824 见方，四周留白，带一点投影）。
// 颜色从 web/tokens.css 读，竖条照 web/app/icons.js 里的 LOGO 画（改了页面的标志，图标跟着变）。
// 用法：make-icon <款式 A|B|C> <hiSound 的程序文件夹> <输出：xxx.iconset 文件夹，或 xxx.png 预览图>
//   A 墨：黑底白条（和页面左上角的标志一样）；B 纸：纸色底黑条，中间那根朱红；C 朱：朱红底白条
let args = CommandLine.arguments
let root = args.count == 4 ? URL(fileURLWithPath: args[2]) : nil
guard let root, let style = Style(rawValue: args[1]),
      let css = try? String(contentsOf: root.appendingPathComponent("web/tokens.css"), encoding: .utf8),
      let icons = try? String(contentsOf: root.appendingPathComponent("web/app/icons.js"), encoding: .utf8) else {
    FileHandle.standardError.write(Data("用法：make-icon <A|B|C> <hiSound 的程序文件夹> <输出.iconset 或 输出.png>\n".utf8))
    exit(2)
}
let tokens = Tokens(css: css)
/// 页面标志的三根竖条（16 见方的格子里：x、y、宽、高，两头是半圆）。
let bars = Logo.bars(iconsJS: icons)
guard bars.count == 3 else {
    FileHandle.standardError.write(Data("web/app/icons.js 的 LOGO 里没读到三根竖条（读到 \(bars.count) 根），图标照它画，先看看它改成什么样了\n".utf8))
    exit(1)
}
let output = URL(fileURLWithPath: args[3])

enum Style: String {
    case A, B, C
}

/// 令牌里的颜色；给了 toward 就往那个颜色调 amount（0～1），渐变的两头用。
func color(_ name: String, toward other: String? = nil, _ amount: Double = 0) -> CGColor {
    guard let a = tokens.rgb(name), let b = tokens.rgb(other ?? name) else {
        FileHandle.standardError.write(Data("令牌文件里没有 \(name) 或 \(other ?? "")\n".utf8))
        exit(1)
    }
    let mix = { (x: Double, y: Double) in x + (y - x) * amount }
    return CGColor(srgbRed: mix(a.red, b.red), green: mix(a.green, b.green), blue: mix(a.blue, b.blue), alpha: 1)
}

/// macOS 图标的外形：四条边是直的，四个角不是普通的圆角，而是从直边慢慢弯过去（弯的那一段比普通圆角长，
/// 接上直边的地方不起棱）。每个角是一段超椭圆 |x|ⁿ + |y|ⁿ = 1：伸到边上 1.53 倍圆角那么远，
/// 指数取得让角尖正好落在半径 185 的普通圆角的角尖上，看上去一样圆，只是更顺。
func iconShape(in rect: CGRect, radius: CGFloat = 185, steps: Int = 180) -> CGPath {
    let reach = radius * 1.528665
    let n = -1 / log2(1 - (1 - 1 / 2.0.squareRoot()) / 1.528665)   // 约 3.26
    let corners: [(CGFloat, CGFloat)] = [(1, -1), (1, 1), (-1, 1), (-1, -1)]   // 右下、右上、左上、左下，绕一圈
    let path = CGMutablePath()
    for (index, (sx, sy)) in corners.enumerated() {
        let center = CGPoint(x: rect.midX + sx * (rect.width / 2 - reach), y: rect.midY + sy * (rect.height / 2 - reach))
        for step in 0...steps {
            // 每个角从靠竖边的一头走到靠横边的一头（右下角反过来走），首尾相接的地方自然连成直边
            var t = Double(step) / Double(steps) * .pi / 2
            if sx * sy < 0 { t = .pi / 2 - t }
            let x = center.x + sx * reach * CGFloat(pow(cos(t), 2 / n))
            let y = center.y + sy * reach * CGFloat(pow(sin(t), 2 / n))
            index == 0 && step == 0 ? path.move(to: CGPoint(x: x, y: y)) : path.addLine(to: CGPoint(x: x, y: y))
        }
    }
    path.closeSubpath()
    return path
}

func draw(size: Int) -> NSBitmapImageRep {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size, bitsPerSample: 8, samplesPerPixel: 4,
                               hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let context = NSGraphicsContext(bitmapImageRep: rep)!
    let g = context.cgContext
    let s = CGFloat(size) / 1024
    g.scaleBy(x: s, y: s)
    let body = CGRect(x: 100, y: 100, width: 824, height: 824)
    let shape = iconShape(in: body)
    let (top, bottom, ink, accent): (CGColor, CGColor, CGColor, CGColor) = switch style {
    case .A: (color("--color-inverse-surface", toward: "--color-on-surface-variant", 0.35), color("--color-inverse-surface"),
              color("--color-inverse-on-surface"), color("--color-inverse-on-surface"))
    case .B: (color("--color-surface-container"), color("--color-surface-container-low"), color("--color-inverse-surface"),
              color("--color-primary"))
    case .C: (color("--color-primary", toward: "--color-on-primary", 0.08), color("--color-primary", toward: "--color-on-primary-container", 0.6),
              color("--color-on-primary"), color("--color-on-primary"))
    }
    // 投影：方块下面一圈很淡的影子，像 Dock 里别的图标那样浮起来一点
    g.saveGState()
    g.setShadow(offset: CGSize(width: 0, height: -12), blur: 28, color: CGColor(gray: 0, alpha: 0.28))
    g.addPath(shape)
    g.setFillColor(bottom)
    g.fillPath()
    g.restoreGState()
    // 方块：从上往下一点点渐变，上面亮一些
    g.saveGState()
    g.addPath(shape)
    g.clip()
    let gradient = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB), colors: [top, bottom] as CFArray, locations: [0, 1])!
    g.drawLinearGradient(gradient, start: CGPoint(x: 512, y: 924), end: CGPoint(x: 512, y: 100), options: [])
    g.restoreGState()
    // 三根竖条：标志里 12×11 的那一块放大到 456 宽，摆在方块正中（格子的 y 朝下，画布的 y 朝上，翻一下）
    let unit: CGFloat = 38
    for (index, bar) in bars.enumerated() {
        let rect = CGRect(x: 512 + (bar.minX - 8) * unit, y: 512 - (bar.maxY - 8) * unit, width: bar.width * unit, height: bar.height * unit)
        g.addPath(CGPath(roundedRect: rect, cornerWidth: rect.width / 2, cornerHeight: rect.width / 2, transform: nil))
        g.setFillColor(index == 1 ? accent : ink)
        g.fillPath()
    }
    context.flushGraphics()
    return rep
}

func write(_ rep: NSBitmapImageRep, to file: URL) {
    guard let png = rep.representation(using: .png, properties: [:]), (try? png.write(to: file)) != nil else {
        FileHandle.standardError.write(Data("写不进 \(file.path)\n".utf8))
        exit(1)
    }
}

if output.pathExtension == "iconset" {
    try? FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
    for points in [16, 32, 128, 256, 512] {
        write(draw(size: points), to: output.appendingPathComponent("icon_\(points)x\(points).png"))
        write(draw(size: points * 2), to: output.appendingPathComponent("icon_\(points)x\(points)@2x.png"))
    }
} else {
    write(draw(size: 1024), to: output)
}
