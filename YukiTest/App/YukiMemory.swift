import Foundation

/// 她记得的事、日记、回复建议。全部只存在这台手机上；整理时用设置里填的那个大模型（和聊天是同一家）。
@MainActor
final class YukiMemory: ObservableObject {
    static let shared = YukiMemory()
    struct Line: Codable { var at: Date; var me: String; var her: String }
    struct Page: Codable, Identifiable { var id = UUID(); var at: Date; var text: String }

    @Published var facts: String { didSet { d.set(facts, forKey: "yuki.facts") } }
    @Published private(set) var pages: [Page]
    @Published private(set) var lines: [Line]
    /// 你可能想回的几句话，点一下就发出去
    @Published private(set) var ideas: [String] = []
    @Published var ideasOn: Bool { didSet { d.set(ideasOn, forKey: "yuki.ideas"); if !ideasOn { ideas = [] } } }
    @Published private(set) var writing = false
    @Published var problem = ""
    weak var store: Store?

    private let d = UserDefaults.standard
    private var round = 0          // 又聊了一句，上一次要的建议就作废
    private var sinceFacts = 0

    private init() {
        facts = d.string(forKey: "yuki.facts") ?? ""
        ideasOn = d.object(forKey: "yuki.ideas") as? Bool ?? true
        pages = Self.load("yuki.pages") ?? []
        lines = Self.load("yuki.lines") ?? []
    }

    private static func load<T: Decodable>(_ key: String) -> T? {
        UserDefaults.standard.data(forKey: key).flatMap { try? JSONDecoder().decode(T.self, from: $0) }
    }
    private func keep<T: Encodable>(_ v: T, _ key: String) { d.set(try? JSONEncoder().encode(v), forKey: key) }

    /// 接在人设后面，告诉她以前的事
    var prompt: String { facts.isEmpty ? "" : "\n你记得关于主人的这些事（自然地用，不要念出来）：\n" + facts }

    /// 聊完一个来回
    func heard(me: String, her: String) {
        guard !me.isEmpty, !her.isEmpty else { return }
        lines.append(Line(at: Date(), me: me, her: her))
        if lines.count > 200 { lines.removeFirst(lines.count - 200) }
        keep(lines, "yuki.lines")
        round += 1
        ideas = []
        if ideasOn { think() }
        sinceFacts += 1
        if sinceFacts >= 5 { sinceFacts = 0; remember() }
    }

    func clearIdeas() { round += 1; ideas = [] }

    private func chat(_ some: ArraySlice<Line>) -> String { some.map { "主人：\($0.me)\n\(Store.herName)：\($0.her)" }.joined(separator: "\n") }

    private func think() {
        let mine = round, talk = chat(lines.suffix(4))
        Task {
            guard let t = try? await ask("根据对话，替主人想 3 句接下来可能说的话。每句不超过 12 个字，口语，互相不一样。一行一句，不要编号、不要引号、不要别的话。", talk), mine == round else { return }
            ideas = Array(t.split(separator: "\n").map { $0.trimmingCharacters(in: CharacterSet(charactersIn: " -•·\"“”1234567890.、")) }.filter { !$0.isEmpty && $0.count <= 24 }.prefix(3))
        }
    }

    private func remember() {
        let old = facts, talk = chat(lines.suffix(8))
        Task {
            guard let t = try? await ask("你负责整理 \(Store.herName) 对主人的记忆。把旧记忆和新对话合成一份：只留以后还有用的事（名字、喜好、习惯、重要的人和事、约定），对话里没说的不要编。一行一件，最多 20 行，每行不超过 30 个字。没有就只写「无」。只写记忆本身。", "旧记忆：\n\(old.isEmpty ? "无" : old)\n\n新对话：\n\(talk)") else { return }
            // 整理的这一会儿主人自己改过或者清空过，就以主人的为准
            guard facts == old, !lines.isEmpty, t != "无", !t.isEmpty else { return }
            facts = t
        }
    }

    /// 今天聊过、还没写进日记的有几句
    var fresh: Int {
        let last = pages.last.map(\.at) ?? .distantPast
        return lines.filter { Calendar.current.isDateInToday($0.at) && $0.at > last }.count
    }

    /// 写今天的日记（一天一篇，后来又聊了就重写今天这篇）
    func write() {
        let today = lines.filter { Calendar.current.isDateInToday($0.at) }
        guard !writing, !today.isEmpty else { return }
        writing = true
        Task {
            defer { writing = false }
            do {
                let t = try await ask("你是 \(Store.herName)，一个住在手机里的二次元女生。根据今天和主人的对话，用第一人称写一篇今天的日记，80 到 150 字，口语、真诚、有点小心思。只写对话里真的有的事。只写正文，不要日期和标题。", chat(today.suffix(40)))
                guard !lines.isEmpty, !t.isEmpty else { return }
                if let p = pages.last, Calendar.current.isDateInToday(p.at) { pages.removeLast() }
                pages.append(Page(at: Date(), text: t))
                keep(pages, "yuki.pages")
            } catch { problem = error.localizedDescription }
        }
    }

    /// 全部忘掉：记忆、日记、聊天记录
    func erase() {
        round += 1
        facts = ""; pages = []; lines = []; ideas = []; sinceFacts = 0
        keep(pages, "yuki.pages"); keep(lines, "yuki.lines")
    }

    /// 问一次大模型：有 DeepSeek 密钥就用它，没有就用 Gemini
    private func ask(_ system: String, _ text: String) async throws -> String {
        guard let s = store else { throw Chat.Failure(message: "还没准备好") }
        if !s.llmKey.isEmpty {
            var out = ""
            try await Chat.stream(base: s.llmBase, key: s.llmKey, model: s.llmModel, messages: [["role": "system", "content": system], ["role": "user", "content": text]]) { out += $0 }
            return out.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        let key = s.geminiKey.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !key.isEmpty else { throw Chat.Failure(message: "请先在设置里填密钥") }
        var r = URLRequest(url: URL(string: "https://\(LiveTalk.host)/v1beta/models/gemini-flash-latest:generateContent")!, timeoutInterval: 60)
        r.httpMethod = "POST"
        r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        r.setValue(key, forHTTPHeaderField: "x-goog-api-key")
        r.httpBody = try JSONSerialization.data(withJSONObject: ["systemInstruction": ["parts": [["text": system]]], "contents": [["role": "user", "parts": [["text": text]]]]])
        let (data, resp) = try await URLSession.shared.data(for: r)
        let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
        guard code == 200 else { throw Chat.Failure(message: "Gemini 返回 \(code)") }
        let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        let content = (obj?["candidates"] as? [[String: Any]])?.first?["content"] as? [String: Any]
        let parts = content?["parts"] as? [[String: Any]] ?? []
        return parts.compactMap { $0["text"] as? String }.joined().trimmingCharacters(in: .whitespacesAndNewlines)
    }
}
