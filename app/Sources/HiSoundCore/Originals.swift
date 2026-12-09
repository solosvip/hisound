import Foundation

/// 拖出窗口的原文件（规格-05）：网页说要拖哪几首（歌或音效的编号），App 问服务要它们在曲库里的完整路径。
public enum Originals {
    /// 问服务的地址：/api/originals?id=…&id=…。编号里的 + 也要转义，不然服务那边会读成空格。
    public static func request(base: URL, ids: [String]) -> URL? {
        guard var parts = URLComponents(url: base.appendingPathComponent("api/originals"), resolvingAgainstBaseURL: false) else { return nil }
        parts.queryItems = ids.map { URLQueryItem(name: "id", value: $0) }
        parts.percentEncodedQuery = parts.percentEncodedQuery?.replacingOccurrences(of: "+", with: "%2B")
        return parts.url
    }

    /// 服务回的 {"paths": {编号: 路径}} → 照网页给的顺序排好的文件；服务没给的、磁盘上已经没有的跳过。
    public static func files(from data: Data, order ids: [String], exists: (String) -> Bool = { FileManager.default.fileExists(atPath: $0) }) -> [URL] {
        guard let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let paths = object["paths"] as? [String: String] else { return [] }
        return ids.compactMap { paths[$0] }.filter(exists).map { URL(fileURLWithPath: $0) }
    }
}
