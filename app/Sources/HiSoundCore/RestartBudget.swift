import Foundation

/// 服务中途停了，App 还要不要自己再启动一个（规格-05）：一分钟里停了三次以上就不再自己启动，
/// 多半是代码或曲库出了问题，反复启动也没用，告诉维护者去看服务日志。
public struct RestartBudget {
    public static let window: TimeInterval = 60
    public static let limit = 3
    private var stops: [Date] = []

    public init() {}

    /// 又停了一次（now 是停的时候）：回要不要自己再启动。
    public mutating func allow(at now: Date = Date()) -> Bool {
        stops = stops.filter { now.timeIntervalSince($0) < Self.window } + [now]
        return stops.count <= Self.limit
    }
}
