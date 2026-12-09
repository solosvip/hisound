import Foundation

/// 读网页的令牌文件（web/tokens.css，由 DESIGN.md 生成）：App 窗口的底色、图标的颜色都从这里来，不在 Swift 里另写一份。
public struct Tokens {
    private let values: [String: String]

    public init(css: String) {
        var found: [String: String] = [:]
        for line in css.split(separator: "\n") {
            let text = line.trimmingCharacters(in: .whitespaces)
            guard text.hasPrefix("--"), let colon = text.firstIndex(of: ":") else { continue }
            let name = String(text[..<colon])
            let value = text[text.index(after: colon)...].trimmingCharacters(in: CharacterSet(charactersIn: " ;"))
            found[name] = value
        }
        values = found
    }

    /// 这个变量最后的值：写的是 var(--别的) 就顺着找下去（最多十层，防止绕圈）。
    public func value(_ name: String) -> String? {
        var current = values[name]
        for _ in 0..<10 {
            guard let text = current, text.hasPrefix("var("), text.hasSuffix(")") else { return current }
            current = values[String(text.dropFirst(4).dropLast())]
        }
        return nil
    }

    /// 颜色变量 → 0～1 的红绿蓝（只认 #rrggbb 和 #rgb）。
    public func rgb(_ name: String) -> (red: Double, green: Double, blue: Double)? {
        guard var hex = value(name), hex.hasPrefix("#") else { return nil }
        hex.removeFirst()
        if hex.count == 3 { hex = hex.map { "\($0)\($0)" }.joined() }
        guard hex.count == 6, let number = UInt32(hex, radix: 16) else { return nil }
        return (Double((number >> 16) & 0xff) / 255, Double((number >> 8) & 0xff) / 255, Double(number & 0xff) / 255)
    }
}
