import SwiftUI
import UniformTypeIdentifiers

/// 对话、听歌这几样东西放在一起，整个 App 只有一份
@MainActor
final class YukiCore: ObservableObject {
    let store = Store()
    let face = FaceBridge()
    let talk: Talk
    let music: MusicBox
    let tunes: XiaojuMusic
    let memory = YukiMemory.shared
    let eye = YukiEye()
    let recorder = YukiRecorder()
    let cool: YukiCool
    @Published var showIntro = false      // 正在看介绍视频，背景音乐要停

    init() {
        let s = store, f = face
        talk = Talk(store: s, face: f, gimbal: Gimbal()) { print("[Yuki] \($0)") }
        music = MusicBox(face: f)
        tunes = XiaojuMusic(music: music)
        cool = YukiCool(face: f)
        memory.store = s
        let live = talk.live
        eye.onPicture = { [weak live] jpeg in live?.sendPicture(jpeg) }
        live.onHeard = { [weak eye] in eye?.heard() }
        YukiVoice.shared.face = f
        YukiMotionCore.shared.face = f
        dress()
        YukiBgm.shared.start(self)
        talk.warmUp()
        let t = talk, m = music
        Task {      // 第一次打开：等她出来了，打个招呼。已经在打电话、听歌就不说，不然会抢走麦克风的声音设置
            while !f.isReady { try? await Task.sleep(for: .seconds(0.3)) }
            YukiMotionCore.shared.warmUp()
            try? await Task.sleep(for: .seconds(1))
            if t.live.phase == .off && t.phase == .idle && m.mode == .off { YukiVoice.shared.hello() }
        }
    }

    /// 节日衣服自带背景；穿默认装时才用设置里选的背景
    func dress() {
        face.send(["type": "outfit", "id": store.outfit])
        if ["default", "ani"].contains(store.outfit) { face.send(["type": "bg", "id": store.background]) }
    }

    /// 菜单里点的：马上生效，正在通话也一样；重复点同一个也重新来一次
    func wear(_ id: String) { if store.outfit == id { dress() } else { store.outfit = id } }
    func place(_ id: String) { if store.background == id { face.send(["type": "bg", "id": id]) } else { store.background = id } }
    func halt() { music.stop(); face.send(["type": "action", "name": "stop"]) }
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
    @ObservedObject var tunes: XiaojuMusic
    @ObservedObject var memory: YukiMemory
    @ObservedObject var eye: YukiEye
    @ObservedObject var recorder: YukiRecorder
    @AppStorage("yuki.background") private var stayOn = true      // 像打电话一样，切到别的 App 也不挂
    @Environment(\.scenePhase) private var scene
    @State private var showDiary = false
    @State private var draft = ""
    @State private var showSettings = false
    @State private var pickSong = false
    @State private var showTunes = false
    @FocusState private var typing: Bool

    init(core: YukiCore) {
        self.core = core
        store = core.store
        talk = core.talk
        live = core.talk.live
        music = core.music
        tunes = core.tunes
        memory = core.memory
        eye = core.eye
        recorder = core.recorder
    }

    // 分成三段写，一长串编译器会算不过来
    private var layers: some View {
        VStack(spacing: 8) {
            Spacer().allowsHitTesting(false)
            captions.allowsHitTesting(false)
            if !memory.ideas.isEmpty && !typing && music.mode == .off { ideas }
            if live.phase != .off { callBar }
            if tunes.now != nil && (tunes.phase != .idle) && !typing { TuneBar(tunes: tunes) { tunes.stop() } }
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
        .overlay(alignment: .topTrailing) {
            VStack(alignment: .trailing, spacing: 8) {
                HStack(spacing: 8) {
                    if recorder.on { Button { recorder.toggle() } label: { icon("stop.circle.fill", active: true) }.accessibilityLabel("停止录像") }
                    Button { showDiary = true } label: { icon("book.closed.fill") }.accessibilityLabel("日记和记忆")
                }
                if eye.on {
                    EyeView(session: eye.session).frame(width: 96, height: 128).clipShape(RoundedRectangle(cornerRadius: 14))
                        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color.white.opacity(0.3), lineWidth: 1)).allowsHitTesting(false)
                }
            }.padding(.trailing, 12).padding(.top, 8)
        }
        .onChange(of: live.phase) { if live.phase == .off { eye.stop() } }
        .onChange(of: eye.on) { live.watching = eye.on }
        .onAppear { YukiHome.shared.wake() }
        .onChange(of: scene) {
            if scene == .active { YukiHome.shared.wake(); live.comeBack() }
            guard scene == .background else { return }
            eye.stop()
            if !stayOn { quiet(); music.stop() }
        }
    }

    private var watched: some View {
        layers
        .onChange(of: store.outfit) { old, new in
            core.dress()
            if old.hasPrefix("ani") != new.hasPrefix("ani") { memory.clearIdeas(); talk.newPerson(); YukiHome.shared.wake() }
            if old.hasPrefix("ani") && !new.hasPrefix("ani") && live.phase == .off && talk.phase == .idle && music.mode == .off { YukiVoice.shared.hello() }     // 换回她：打个招呼
        }
        .onChange(of: store.background) { core.face.send(["type": "bg", "id": store.background]) }
        .fullScreenCover(isPresented: $core.showIntro) {
            YukiIntro(file: core.face.home?.appendingPathComponent(Store.isAni ? "yuki_voice/intro_ani.mp4" : "yuki_voice/intro_yuki.mp4"))
        }
    }

    var body: some View {
        watched
        .sheet(isPresented: $showDiary) { YukiDiary(memory: memory) { talk.forget() } }
        .sheet(isPresented: $showSettings) { YukiSettings(store: store, memory: memory, stayOn: $stayOn) { core.face.send(["type": "panel"]) } }
        .sheet(isPresented: $showTunes) { XiaojuMusicView(tunes: tunes) { quiet() } }
        .fileImporter(isPresented: $pickSong, allowedContentTypes: [.audio]) { r in
            guard case .success(let url) = r else { return }
            quiet()
            music.play(url)
        }
        .alert("听歌", isPresented: Binding(get: { !music.problem.isEmpty }, set: { if !$0 { music.problem = "" } })) {
            Button("好") { music.problem = "" }
        } message: { Text(music.problem) }
        .alert("提示", isPresented: Binding(get: { !(eye.problem + recorder.problem).isEmpty }, set: { if !$0 { eye.problem = ""; recorder.problem = "" } })) {
            Button("好") { eye.problem = ""; recorder.problem = "" }
        } message: { Text(eye.problem + recorder.problem) }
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

    // MARK: 通话按钮、回复建议

    private var callBar: some View {
        HStack(spacing: 10) {
            Button { live.muted.toggle() } label: { icon(live.muted ? "mic.slash.fill" : "mic.fill", active: live.muted) }.accessibilityLabel(live.muted ? "取消静音" : "静音")
            if !live.atHome { Button { eye.toggle() } label: { icon(eye.on ? "video.fill" : "video.slash.fill", active: eye.on) }.accessibilityLabel(eye.on ? "关掉摄像头" : "打开摄像头给她看") }   // 家里电脑那边看不见画面
            if eye.on { Button { eye.flip() } label: { icon("arrow.triangle.2.circlepath.camera") }.accessibilityLabel("切换前后镜头") }
        }
    }

    private var ideas: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(memory.ideas, id: \.self) { s in
                    Button { memory.clearIdeas(); talk.typed(s) } label: {
                        Text(s).font(.footnote).foregroundColor(.white).padding(.horizontal, 12).padding(.vertical, 8)
                            .background(Capsule().fill(Color.black.opacity(0.42))).overlay(Capsule().stroke(orange.opacity(0.6), lineWidth: 1))
                    }
                }
                Button { memory.clearIdeas() } label: { Image(systemName: "xmark").font(.footnote).foregroundColor(.white.opacity(0.6)).padding(8) }.accessibilityLabel("收起建议")
            }
        }
    }

    // MARK: 聊天框

    private var bar: some View {
        HStack(spacing: 8) {
            Menu {
                Button("小橘音乐", systemImage: "music.note.list") { showTunes = true }
                if music.mode == .off {
                    Button("放手机里存的歌", systemImage: "music.note") { pickSong = true }
                    Button("听外面的歌", systemImage: "ear") { quiet(); music.listen() }
                } else {
                    Button("不听歌了", systemImage: "stop.fill") { music.stop() }
                }
                ForEach(RobotBody.menu.indices, id: \.self) { g in
                    Menu(RobotBody.menu[g].title) {
                        ForEach(RobotBody.menu[g].items.indices, id: \.self) { i in
                            Button(RobotBody.menu[g].items[i].name) { talk.typed(RobotBody.menu[g].items[i].name) }
                        }
                    }
                }
                Menu("换人") {
                    Button("Yuki") { if Store.isAni { core.wear("default") } }
                    Button("阿妮") { if !Store.isAni { core.wear("ani") } }
                }
                Menu("换装") { ForEach(Store.wardrobe, id: \.id) { o in Button(o.name) { core.wear(o.id) } } }
                Menu("背景") { ForEach(Store.places, id: \.id) { b in Button(b.name) { core.place(b.id) } } }
                Button("介绍视频", systemImage: "play.rectangle") { quiet(); music.stop(); core.showIntro = true }
                Button(recorder.on ? "停止录像" : "录像", systemImage: "record.circle") { recorder.toggle() }
                Button("停下", systemImage: "stop.circle") { core.halt() }
            } label: { icon("sparkles", active: music.mode != .off) }

            TextField("和 \(Store.herName) 说点什么……", text: $draft)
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

    private func submit() {
        let text = draft
        draft = ""
        typing = false
        memory.clearIdeas()
        // 放歌时说话会抢声音，先停歌；「跳舞」这类短指令不算说话
        let quick = RobotBody.quickCommand(text)
        if quick == nil, live.phase == .off {       // 「放一首晴天」：歌库里有就直接放
            Task {
                if await tunes.ask(text) { quiet(); return }
                music.stop()
                talk.typed(text)
            }
            return
        }
        if quick == nil || quick?.msg["type"] as? String == "body" { music.stop() }     // body 就是「停下」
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
        if !live.notice.isEmpty { return live.notice }
        switch music.mode {
        case .song(let name), .tune(let name): return "正在放：\(name)"
        case .mic: return "在听外面的歌"
        case .off: break
        }
        switch live.phase {
        case .connecting: return live.again ? "断了一下，正在重连" : live.waking ? "正在叫醒她，第一次要等一会儿" : live.atHome ? "正在连家里电脑" : "正在连实时语音"
        case .listening: return live.quietCall ? "麦克风关着，点上面的麦克风就能说话" : live.muted ? "已静音，她听不到你" : "实时对话中，直接说话"
        case .speaking: return live.muted ? "她在说话" : "直接说话就能打断她"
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
    @ObservedObject var memory: YukiMemory
    @ObservedObject var home = YukiHome.shared
    @ObservedObject var bgm = YukiBgm.shared
    @Binding var stayOn: Bool
    let panel: () -> Void
    @Environment(\.dismiss) private var dismiss

    /// 她那边（motion.gd）每句说完写的一行
    private var speed: String {
        guard let u = YukiVoice.shared.face?.home?.appendingPathComponent("motion_speed.txt"), let s = try? String(contentsOf: u, encoding: .utf8) else { return "还没说过话" }
        return s
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Picker("角色", selection: Binding(get: { store.outfit.hasPrefix("ani") }, set: { store.outfit = $0 ? "ani" : "default" })) {
                        Text("Yuki").tag(false)
                        Text("阿妮").tag(true)
                    }
                    Picker("衣服", selection: $store.outfit) {
                        ForEach(Store.wardrobe, id: \.id) { o in Text(o.name).tag(o.id) }
                    }
                    Picker("背景", selection: $store.background) {
                        ForEach(Store.places, id: \.id) { b in Text(b.name).tag(b.id) }
                    }
                } footer: { Text("万圣节装、圣诞装会自动换上配套的背景。穿默认装时，阿妮的背景是巴黎的早晨、白天和夜晚。立体房间两人各有一间，转镜头能看到前后。") }
                Section {
                    Toggle("背景音乐", isOn: $bgm.on)
                    if bgm.on {
                        Slider(value: $bgm.volume, in: 0.05...1) { Text("音量") } minimumValueLabel: { Image(systemName: "speaker.fill") } maximumValueLabel: { Image(systemName: "speaker.wave.3.fill") }
                        if store.outfit == "ani" {
                            Picker("阿妮默认装的音乐", selection: $bgm.aniSong) {
                                Text("Grok 里的歌").tag("grok")
                                Text("圣诞").tag("christmas")
                                Text("万圣节").tag("halloween")
                                Text("不放").tag("")
                            }
                        }
                    }
                } footer: { Text("穿万圣节装、圣诞装时放那套衣服自己的音乐。Yuki 的默认装没有音乐，阿妮的默认装可以在上面挑。打电话时自动变小声，听歌时停。手机开了静音就不响。") }
                Section {
                    TextField("地址", text: $home.base).textInputAutocapitalization(.never).disableAutocorrection(true).keyboardType(.URL)
                    SecureField("配对码", text: $home.code)
                } header: { Text("家里电脑（她自己的声音）") } footer: { Text("填了配对码，和 Yuki 打字、通话都先用家里的电脑，电脑要开着。连不上时自动用下面的。阿妮不用这个。") }
                Section {
                    TextField("接口地址", text: $store.llmBase).textInputAutocapitalization(.never).disableAutocorrection(true).keyboardType(.URL)
                    Picker("模型", selection: $store.llmModel) {
                        ForEach(Store.llmModels, id: \.id) { m in Text(m.name).tag(m.id) }
                    }
                    SecureField("API 密钥", text: $store.llmKey)
                } header: { Text("对话（DeepSeek）") } footer: { Text("和 Vania 里填的是同一种密钥。两个 App 分开存，这里要再填一次。") }
                Section {
                    SecureField("Gemini API 密钥", text: $store.geminiKey)
                } header: { Text("实时语音（Gemini Live）") } footer: { Text("没用家里电脑时优先用它：像打电话一样，随时能插话。空着就用上面的 DeepSeek。") }
                Section {
                    Toggle("回复建议", isOn: $memory.ideasOn)
                    Toggle("后台继续聊", isOn: $stayOn)
                } footer: { Text("回复建议：她说完后给你几句可以点的话，每次会多用一点大模型。后台继续聊：切到别的 App 时通话和歌不断，麦克风也还开着。") }
                Section { Button("测试面板（帧数、跑分）") { panel(); dismiss() } }
                Section {
                    LabeledContent("版本", value: Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "")
                    LabeledContent("动作速度", value: speed)
                } footer: { Text("动作速度：她上一句说完后记的，这台手机算一批动作要多久。0.4 秒以内跟得上。") }
            }
            .navigationTitle("Yuki 设置")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("好") { dismiss() } } }
        }
    }
}
