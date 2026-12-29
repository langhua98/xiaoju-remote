import SwiftUI
import UniformTypeIdentifiers

/// 对话、听歌这几样东西放在一起，整个 App 只有一份
@MainActor
final class YukiCore: ObservableObject {
    let store = Store()
    let face = FaceBridge()
    let talk: Talk
    let music: MusicBox

    init() {
        let s = store, f = face
        talk = Talk(store: s, face: f, gimbal: Gimbal()) { print("[Yuki] \($0)") }
        music = MusicBox(face: f)
        dress()
        talk.warmUp()
    }

    /// 节日衣服自带背景；穿默认装时才用设置里选的背景
    func dress() {
        face.send(["type": "outfit", "id": store.outfit])
        if store.outfit == "default" { face.send(["type": "bg", "id": store.background]) }
    }
}

/// 在 View 里写 Body 指的是 View 自己的 Body 类型，所以给 Body.swift 的 Body 起个别名
private typealias RobotBody = Body
private let orange = Color(red: 1, green: 0.55, blue: 0.2)

/// 盖在 Yuki 画面上的一层：字幕、聊天框、设置。没有按钮的地方手指照样能摸到她
struct YukiOverlay: View {
    @ObservedObject var core: YukiCore
    @ObservedObject var store: Store
    @ObservedObject var talk: Talk
    @ObservedObject var live: LiveTalk
    @ObservedObject var music: MusicBox
    @State private var draft = ""
    @State private var showSettings = false
    @State private var pickSong = false
    @FocusState private var typing: Bool

    init(core: YukiCore) {
        self.core = core
        store = core.store
        talk = core.talk
        live = core.talk.live
        music = core.music
    }

    var body: some View {
        VStack(spacing: 8) {
            Spacer().allowsHitTesting(false)
            captions.allowsHitTesting(false)
            bar
            Text(hint).font(.caption2).foregroundColor(.white.opacity(0.45)).allowsHitTesting(false)
        }
        .padding(.horizontal, 12)
        .padding(.bottom, 4)
        // 打字时：点画面任何空白处，或往下划，都收起键盘；这时手指不会摸到她
        .background {
            if typing {
                Color.clear.contentShape(Rectangle()).ignoresSafeArea()
                    .onTapGesture { typing = false }
                    .gesture(DragGesture(minimumDistance: 20).onEnded { if $0.translation.height > 20 { typing = false } })
            }
        }
        .overlay(alignment: .topLeading) {
            Button { showSettings = true } label: { icon("gearshape.fill") }.padding(.leading, 12).padding(.top, 8)
        }
        .onChange(of: store.outfit) { core.dress() }
        .onChange(of: store.background) { core.face.send(["type": "bg", "id": store.background]) }
        .sheet(isPresented: $showSettings) { YukiSettings(store: store) }
        .fileImporter(isPresented: $pickSong, allowedContentTypes: [.audio]) { r in
            guard case .success(let url) = r else { return }
            quiet()
            music.play(url)
        }
        .alert("听歌", isPresented: Binding(get: { !music.problem.isEmpty }, set: { if !$0 { music.problem = "" } })) {
            Button("好") { music.problem = "" }
        } message: { Text(music.problem) }
    }

    // MARK: 字幕

    @ViewBuilder private var captions: some View {
        let her = live.phase != .off ? live.caption : talk.subtitle
        if !talk.userLine.isEmpty {
            HStack {
                Spacer(minLength: 60)
                Text(talk.userLine).font(.footnote).foregroundColor(.white.opacity(0.9))
                    .padding(.horizontal, 12).padding(.vertical, 7)
                    .background(RoundedRectangle(cornerRadius: 14).fill(Color.white.opacity(0.18)))
            }
        }
        if !her.isEmpty {
            HStack {
                Text(her).font(.subheadline).foregroundColor(.white).lineLimit(4)
                    .padding(.horizontal, 12).padding(.vertical, 8)
                    .background(RoundedRectangle(cornerRadius: 14).fill(Color.black.opacity(0.42)))
                Spacer(minLength: 40)
            }
        }
    }

    // MARK: 聊天框

    private var bar: some View {
        HStack(spacing: 8) {
            Menu {
                if music.mode == .off {
                    Button("放一首歌给她跳", systemImage: "music.note") { pickSong = true }
                    Button("听外面的歌", systemImage: "ear") { quiet(); music.listen() }
                } else {
                    Button("不听歌了", systemImage: "stop.fill") { music.stop() }
                }
                ForEach(groups, id: \.self) { g in
                    Menu(RobotBody.menu[g].title) {
                        ForEach(RobotBody.menu[g].items.indices, id: \.self) { i in
                            Button(RobotBody.menu[g].items[i].name) { talk.typed(RobotBody.menu[g].items[i].name) }
                        }
                    }
                }
                Button("测试面板", systemImage: "speedometer") { core.face.send(["type": "panel"]) }
            } label: { icon("sparkles", active: music.mode != .off) }

            TextField("和 Yuki 说点什么……", text: $draft)
                .focused($typing).submitLabel(.send).onSubmit(submit)
                .disableAutocorrection(true).foregroundColor(.white)
                .padding(.horizontal, 16).frame(height: 42)
                .background(Capsule().fill(Color.black.opacity(0.38)))
                .overlay(Capsule().stroke(Color.white.opacity(0.18), lineWidth: 1))

            if typing {
                Button { typing = false } label: { icon("keyboard.chevron.compact.down") }.accessibilityLabel("收起键盘")
            }
            if draft.trimmingCharacters(in: .whitespaces).isEmpty {
                Button { music.stop(); talk.tap() } label: { icon(micIcon, active: busy) }
            } else {
                Button(action: submit) { icon("paperplane.fill", active: true) }
            }
        }
        .colorScheme(.dark)
    }

    /// 这个 App 没接云台，视线由她自己决定，这两类不列出来
    private var groups: [Int] { RobotBody.menu.indices.filter { !["云台", "视线"].contains(RobotBody.menu[$0].title) } }

    private func submit() {
        let text = draft
        draft = ""
        typing = false
        // 放歌时说话会抢声音，先停歌；「跳舞」这类短指令不算说话
        if RobotBody.quickCommand(text) == nil { music.stop() }
        talk.typed(text)
    }

    private func quiet() { if busy { talk.cancel() } }

    private var busy: Bool { talk.phase != .idle || live.phase != .off }
    private var micIcon: String {
        if live.phase != .off { return "phone.down.fill" }
        switch talk.phase {
        case .idle: return "mic.fill"
        case .listening: return "waveform"
        case .thinking, .speaking: return "stop.fill"
        }
    }

    private var hint: String {
        switch music.mode {
        case .song(let name): return "正在放：\(name)"
        case .mic: return "在听外面的歌"
        case .off: break
        }
        switch live.phase {
        case .connecting: return "正在连实时语音"
        case .listening: return "实时对话中，直接说话"
        case .speaking: return "直接说话就能打断她"
        case .off: break
        }
        switch talk.phase {
        case .idle: return "打字或点麦克风聊天"
        case .listening: return "在听，说「再见」结束"
        case .thinking: return "在想"
        case .speaking: return "点右边按钮打断"
        }
    }

    private func icon(_ name: String, active: Bool = false) -> some View {
        Image(systemName: name).font(.system(size: 17, weight: .semibold))
            .foregroundColor(active ? .white : .white.opacity(0.8))
            .frame(width: 42, height: 42)
            .background(Circle().fill(active ? orange.opacity(0.85) : Color.black.opacity(0.38)))
            .overlay(Circle().stroke(Color.white.opacity(0.18), lineWidth: 1))
    }
}

/// 设置：密钥自己填，只存在这台手机的钥匙串里
struct YukiSettings: View {
    @ObservedObject var store: Store
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Picker("衣服", selection: $store.outfit) {
                        ForEach(Store.outfits.indices, id: \.self) { i in Text(Store.outfits[i].name).tag(Store.outfits[i].id) }
                    }
                    Picker("背景", selection: $store.background) {
                        ForEach(Store.backgrounds.indices, id: \.self) { i in Text(Store.backgrounds[i].name).tag(Store.backgrounds[i].id) }
                    }
                } footer: { Text("万圣节装、圣诞装会自动换上配套的背景。") }
                Section {
                    TextField("接口地址", text: $store.llmBase).textInputAutocapitalization(.never).disableAutocorrection(true).keyboardType(.URL)
                    Picker("模型", selection: $store.llmModel) {
                        ForEach(Store.llmModels, id: \.id) { m in Text(m.name).tag(m.id) }
                    }
                    SecureField("API 密钥", text: $store.llmKey)
                } header: { Text("对话（DeepSeek）") } footer: { Text("和 Vania 里填的是同一种密钥。两个 App 分开存，这里要再填一次。") }
                Section {
                    SecureField("Gemini API 密钥", text: $store.geminiKey)
                } header: { Text("实时语音（Gemini Live）") } footer: { Text("填了就优先用它：像打电话一样，随时能插话。空着就用上面的 DeepSeek。") }
                Section { LabeledContent("版本", value: Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "") }
            }
            .navigationTitle("Yuki 设置")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("好") { dismiss() } } }
        }
    }
}
