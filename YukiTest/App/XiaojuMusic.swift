import SwiftUI

/// 小橘音乐：自己的歌库（langhua98/xiaoju-music）。这里只用它公开的歌单和音频地址，不需要登录。
struct Tune: Codable, Identifiable, Equatable {
    let id: Int
    let title: String
    let artist: String?
    let duration: Double?
    let mime: String?
    let playable: Bool?

    var singer: String { (artist ?? "").isEmpty ? "小橘音乐" : artist! }
    /// iPhone 自己放不了 ogg、opus
    var ok: Bool { playable != false && !["ogg", "opus", "webm"].contains { (mime ?? "").contains($0) } }
}

struct TuneList: Codable, Identifiable { let id: Int; let name: String; let tracks: [Int] }

@MainActor
final class XiaojuMusic: ObservableObject {
    enum Phase: Equatable { case idle, opening, waking, playing, paused }

    @Published private(set) var tunes: [Tune] = []
    @Published private(set) var lists: [TuneList] = []
    @Published private(set) var loading = false
    @Published private(set) var trouble = ""
    @Published private(set) var now: Tune?
    @Published private(set) var phase: Phase = .idle
    @Published private(set) var favs: [Int] = UserDefaults.standard.array(forKey: "yuki.tunes.favs") as? [Int] ?? []
    @Published var shuffle = UserDefaults.standard.bool(forKey: "yuki.tunes.shuffle") { didSet { UserDefaults.standard.set(shuffle, forKey: "yuki.tunes.shuffle") } }

    private static let base = URL(string: "https://xiaoju-music.langhua98.workers.dev")!
    private let music: MusicBox
    private var byID: [Int: Tune] = [:]
    private var queue: [Tune] = []
    private var fetched = Date.distantPast
    private var turn = 0
    private var fails = 0

    init(music: MusicBox) {
        self.music = music
        // 别处停了歌（说话、「停下」、切到后台），这边也跟着停
        music.onStop = { [weak self] in self?.stopped() }
    }

    private struct Answer: Codable { let tracks: [Tune]; let playlists: [TuneList]? }

    func load(force: Bool = false) async {
        guard !loading, force || tunes.isEmpty || Date().timeIntervalSince(fetched) > 600 else { return }
        loading = true
        defer { loading = false }
        do {
            var q = URLRequest(url: Self.base.appendingPathComponent("api/tracks"))
            q.timeoutInterval = 25
            let (data, r) = try await URLSession.shared.data(for: q)
            guard (r as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
            let a = try JSONDecoder().decode(Answer.self, from: data)
            tunes = a.tracks.filter(\.ok)
            byID = Dictionary(tunes.map { ($0.id, $0) }, uniquingKeysWith: { x, _ in x })
            lists = (a.playlists ?? []).filter { !songs(in: $0).isEmpty }
            fetched = Date()
            trouble = ""
        } catch {
            if tunes.isEmpty { trouble = "连不上小橘音乐：\(error.localizedDescription)" }
        }
    }

    func songs(in l: TuneList) -> [Tune] { l.tracks.compactMap { byID[$0] } }
    var favorites: [Tune] { favs.compactMap { byID[$0] } }
    func isFav(_ t: Tune) -> Bool { favs.contains(t.id) }
    func toggleFav(_ t: Tune) {
        if let i = favs.firstIndex(of: t.id) { favs.remove(at: i) } else { favs.insert(t.id, at: 0) }
        UserDefaults.standard.set(favs, forKey: "yuki.tunes.favs")
    }

    /// 空格隔开的几个词都要对上，歌名、歌手都算
    static func find(_ words: String, in all: [Tune]) -> [Tune] {
        let w = words.lowercased().split(separator: " ")
        guard !w.isEmpty else { return all }
        return all.filter { t in let s = (t.title + " " + (t.artist ?? "")).lowercased(); return w.allSatisfy { s.contains($0) } }
    }

    // MARK: 放歌

    func play(_ t: Tune, from all: [Tune]) {
        queue = all
        fails = 0
        start(t)
    }

    /// 聊天框里打「放一首晴天」「我想听周杰伦」。对得上歌才算数，否则当普通聊天
    func ask(_ text: String) async -> Bool {
        let s = text.trimmingCharacters(in: CharacterSet(charactersIn: " 。！!.，,？?"))
        guard let head = ["放一首", "来一首", "播放", "我想听", "我要听", "点歌"].first(where: { s.hasPrefix($0) }) else { return false }
        let want = String(s.dropFirst(head.count)).replacingOccurrences(of: "的歌", with: "").replacingOccurrences(of: "的", with: " ").trimmingCharacters(in: .whitespaces)
        guard !want.isEmpty else { return false }
        await load()
        let hits = Self.find(want, in: tunes)
        guard let first = hits.first(where: { $0.title.lowercased() == want.lowercased() }) ?? hits.first else { return false }
        play(first, from: hits.count > 1 ? hits : tunes)
        return true
    }

    func toggle() {
        switch phase {
        case .playing: music.pauseTune()
        case .paused: music.resumeTune()
        case .idle: if let t = now { fails = 0; start(t) }
        case .opening, .waking: stop()
        }
    }

    func next() { fails = 0; step(1) }
    func previous() { fails = 0; step(-1) }

    func stop() { turn += 1; music.stop(); phase = .idle }

    private func stopped() { turn += 1; phase = .idle }

    private func step(_ by: Int) {
        guard !queue.isEmpty else { return }
        if shuffle, queue.count > 1 { start(queue.filter { $0.id != now?.id }.randomElement() ?? queue[0]); return }
        let i = queue.firstIndex { $0.id == now?.id } ?? -1
        start(queue[((i + by) % queue.count + queue.count) % queue.count])
    }

    private func start(_ t: Tune) {
        music.stop()        // 会经过 stopped()
        turn += 1
        let mine = turn
        now = t
        phase = .opening
        let url = Self.base.appendingPathComponent("a/\(t.id)")
        Task {
            let (type, why) = await wake(url, mine)
            guard mine == turn else { return }
            if let why = why { failed(why); return }
            music.stream(url, type: type, name: "\(t.title) · \(t.singer)") { [weak self] event in
                guard let self = self, mine == self.turn else { return }
                switch event {
                case .playing: self.phase = .playing; self.fails = 0
                case .waiting: self.phase = .opening
                case .paused: self.phase = .paused
                case .ended: self.step(1)
                case .failed(let why): self.failed(why)
                }
            }
        }
    }

    /// 大文件的服务闲久了会睡着，先回 503。等它醒，最多两分钟。顺便看文件开头是什么格式。返回（真正的格式，放不了的原因）
    private func wake(_ url: URL, _ mine: Int) async -> (String?, String?) {
        var q = URLRequest(url: url)
        q.setValue("bytes=0-15", forHTTPHeaderField: "Range")
        q.timeoutInterval = 40
        for _ in 0..<12 {
            guard mine == turn else { return (nil, nil) }
            var code = 0, head = Data()
            do {
                let (d, r) = try await URLSession.shared.data(for: q)
                code = (r as? HTTPURLResponse)?.statusCode ?? 0
                head = d
            } catch { return (nil, error.localizedDescription) }
            guard mine == turn else { return (nil, nil) }
            if code == 200 || code == 206 { return (Self.sniff(head), nil) }
            if code != 503 { return (nil, code == 404 ? "歌库里已经没有这首了" : "歌库回了 \(code)") }
            phase = .waking
            try? await Task.sleep(for: .seconds(10))
        }
        return (nil, "放大文件的服务没醒过来，过一会儿再试")
    }

    /// 只认这几种开头，认不出就听服务器的
    private static func sniff(_ head: Data) -> String? {
        let b = [UInt8](head)
        if b.starts(with: Array("fLaC".utf8)) { return "audio/flac" }
        if b.starts(with: Array("ID3".utf8)) || (b.count > 1 && b[0] == 0xFF && b[1] & 0xE6 == 0xE2) { return "audio/mpeg" }
        if b.count > 7, Array(b[4..<8]) == Array("ftyp".utf8) { return "audio/mp4" }
        return nil
    }

    /// 这首不行就换下一首，连着三首都不行才停下来说
    private func failed(_ why: String) {
        let name = now?.title ?? ""
        fails += 1
        if fails < 3, queue.count > 1 { step(1); return }
        stop()
        music.problem = "《\(name)》放不了：\(why)"
    }
}

private let orange = Color(red: 1, green: 0.55, blue: 0.2)

/// 找歌的那一页
struct XiaojuMusicView: View {
    @ObservedObject var tunes: XiaojuMusic
    var beforePlay: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var words = ""
    @State private var tab = 0

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("", selection: $tab) { Text("全部").tag(0); Text("歌单").tag(1); Text("我喜欢").tag(2) }
                    .pickerStyle(.segmented).padding(.horizontal).padding(.vertical, 8)
                content
                if tunes.now != nil { TuneBar(tunes: tunes).padding(12) }
            }
            .navigationTitle("小橘音乐").navigationBarTitleDisplayMode(.inline)
            .searchable(text: $words, placement: .navigationBarDrawer(displayMode: .always), prompt: "搜歌名或歌手")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("关闭") { dismiss() } }
                ToolbarItem(placement: .primaryAction) {
                    Button { tunes.shuffle.toggle() } label: { Image(systemName: "shuffle").foregroundColor(tunes.shuffle ? orange : .secondary) }
                        .accessibilityLabel(tunes.shuffle ? "关掉随机播放" : "随机播放")
                }
            }
            .task { await tunes.load() }
        }
    }

    @ViewBuilder private var content: some View {
        if tunes.tunes.isEmpty {
            VStack(spacing: 12) {
                Spacer()
                if tunes.trouble.isEmpty { ProgressView("正在取歌单") } else {
                    Text(tunes.trouble).multilineTextAlignment(.center).foregroundColor(.secondary)
                    Button("再试一次") { Task { await tunes.load(force: true) } }
                }
                Spacer()
            }.padding().frame(maxWidth: .infinity)
        } else if tab == 1 && words.isEmpty {
            List(tunes.lists) { l in
                NavigationLink { songs(tunes.songs(in: l)).navigationTitle(l.name) } label: {
                    HStack { Text(l.name); Spacer(); Text("\(tunes.songs(in: l).count) 首").foregroundColor(.secondary).font(.footnote) }
                }
            }.listStyle(.plain)
        } else {
            songs(XiaojuMusic.find(words, in: tab == 2 ? tunes.favorites : tunes.tunes))
        }
    }

    private func songs(_ all: [Tune]) -> some View {
        List(all) { t in
            Button { beforePlay(); tunes.play(t, from: all) } label: {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(t.title).lineLimit(1).foregroundColor(t.id == tunes.now?.id ? orange : .primary)
                        Text(t.singer).font(.footnote).foregroundColor(.secondary).lineLimit(1)
                    }
                    Spacer()
                    if tunes.isFav(t) { Image(systemName: "heart.fill").foregroundColor(.red).font(.footnote) }
                }
            }
            .swipeActions { Button(tunes.isFav(t) ? "取消喜欢" : "喜欢") { tunes.toggleFav(t) }.tint(.red) }
        }
        .listStyle(.plain)
        .overlay { if all.isEmpty { Text(tab == 2 && words.isEmpty ? "往左划一首歌，就能加到这里" : "没有找到").foregroundColor(.secondary) } }
    }
}

/// 正在放的歌：上一首、暂停、下一首
struct TuneBar: View {
    @ObservedObject var tunes: XiaojuMusic
    var close: (() -> Void)?

    var body: some View {
        HStack(spacing: 14) {
            VStack(alignment: .leading, spacing: 1) {
                Text(tunes.now?.title ?? "").font(.footnote.weight(.semibold)).lineLimit(1)
                Text(state).font(.caption2).opacity(0.7).lineLimit(1)
            }
            Spacer(minLength: 0)
            Button { tunes.previous() } label: { Image(systemName: "backward.fill") }.accessibilityLabel("上一首")
            Button { tunes.toggle() } label: { Image(systemName: tunes.phase == .playing ? "pause.fill" : tunes.phase == .paused ? "play.fill" : "stop.fill").frame(width: 22) }
                .accessibilityLabel(tunes.phase == .playing ? "暂停" : tunes.phase == .paused ? "播放" : "停下")
            Button { tunes.next() } label: { Image(systemName: "forward.fill") }.accessibilityLabel("下一首")
            if let close = close { Button(action: close) { Image(systemName: "xmark").font(.footnote) }.accessibilityLabel("不听了") }
        }
        .foregroundColor(.white).padding(.horizontal, 16).padding(.vertical, 10)
        .background(RoundedRectangle(cornerRadius: 16).fill(Color.black.opacity(0.55)))
        .buttonStyle(.plain)
    }

    private var state: String {
        switch tunes.phase {
        case .opening: return "正在取歌…"
        case .waking: return "大文件服务正在唤醒，大约一分钟"
        default: return tunes.now?.singer ?? ""
        }
    }
}
