import CoreGraphics
import Foundation

/// 页面左上角的标志：三根圆头竖条，画在 16 见方的格子里（web/app/icons.js 的 LOGO）。App 图标照它画，不另抄一份。
public enum Logo {
    /// 从 icons.js 里 LOGO 那段 SVG 读出每根竖条的位置和大小（格子里的 x、y、宽、高，y 朝下）。
    public static func bars(iconsJS: String) -> [CGRect] {
        guard let start = iconsJS.range(of: "export const LOGO"), let end = iconsJS.range(of: "</svg>", range: start.upperBound..<iconsJS.endIndex) else {
            return []
        }
        let svg = iconsJS[start.upperBound..<end.lowerBound]
        let number = { (rect: Substring, name: String) -> Double? in
            guard let key = rect.range(of: " \(name)=\"") else { return nil }
            return Double(rect[key.upperBound...].prefix { $0 != "\"" })
        }
        return svg.components(separatedBy: "<rect").dropFirst().compactMap { piece in
            let rect = Substring(piece)
            guard let x = number(rect, "x"), let y = number(rect, "y"), let w = number(rect, "width"), let h = number(rect, "height") else { return nil }
            return CGRect(x: x, y: y, width: w, height: h)
        }
    }
}
