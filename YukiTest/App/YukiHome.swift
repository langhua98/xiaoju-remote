import Foundation

/// 家里电脑上的由纪（她自己的声音）：地址和配对码。配对码只存这台手机的钥匙串
@MainActor
final class YukiHome: ObservableObject {
    static let shared = YukiHome()
    static let defaultBase = "https://node.tail823dbd.ts.net:10000/yuki"
    @Published var base: String { didSet { UserDefaults.standard.set(base, forKey: "yuki.home.base") } }
    @Published var code: String { didSet { Keychain.set("yukiHomeCode", code.trimmingCharacters(in: .whitespacesAndNewlines)) } }

    private init() {
        base = UserDefaults.standard.string(forKey: "yuki.home.base")?.nonEmpty ?? Self.defaultBase
        code = Keychain.get("yukiHomeCode") ?? ""
    }

    /// https://电脑/yuki → wss://电脑/yuki/ws
    private var url: URL? {
        var s = base.trimmingCharacters(in: .whitespacesAndNewlines)
        if s.isEmpty { s = Self.defaultBase }
        if !s.contains("://") { s = "https://" + s }
        while s.hasSuffix("/") { s.removeLast() }
        guard var c = URLComponents(string: s), let scheme = c.scheme?.lowercased(), c.host?.isEmpty == false else { return nil }
        c.scheme = ["http", "ws"].contains(scheme) ? "ws" : "wss"
        if !c.path.hasSuffix("/ws") { c.path += "/ws" }
        return c.url
    }

    /// 打电话用的请求；没填配对码就是 nil
    var request: URLRequest? {
        let k = code.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !k.isEmpty, let u = url else { return nil }
        var r = URLRequest(url: u, timeoutInterval: 3600)      // 没连上由 LiveTalk 自己数秒，这里放长，免得安静时被断开
        r.setValue("Bearer " + k, forHTTPHeaderField: "Authorization")
        return r
    }

    private var woke = Date.distantPast
    /// 刚打开 App、回到 App、换回她时叫一声家里电脑：先把模型装进内存，等点通话时就不用等那二十多秒。没接上也没关系，打电话时会再装
    func wake() {
        guard !Store.isAni, Date().timeIntervalSince(woke) > 60, var r = request, let u = r.url,
              var c = URLComponents(url: u, resolvingAgainstBaseURL: false) else { return }
        c.scheme = c.scheme == "ws" ? "http" : "https"
        c.path = String(c.path.dropLast(2)) + "wake"      // …/ws → …/wake
        guard let w = c.url else { return }
        woke = Date()
        r.url = w
        r.httpMethod = "POST"
        r.timeoutInterval = 15
        URLSession.shared.dataTask(with: r).resume()
    }
}
