#!/usr/bin/env python3
"""编译前跑：把 Vania（../App）的对话代码复制到 Shared/，换成 Yuki 的名字、衣服、背景和会做的动作。原文件不动，Shared/ 不进仓库。

原文件改了、下面要换的地方找不到时会报错停下，不会悄悄编出半套。
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, DST = os.path.join(HERE, "..", "App"), os.path.join(HERE, "Shared")


def block(text, start, end, new):
    a = text.index(start)
    b = text.index(end, a) + len(end)
    return text[:a] + new + text[b:]


def swap(text, pairs):
    for a, b in pairs:
        assert a in text, "找不到要换的地方：" + a[:40]
        text = text.replace(a, b)
    return text


def store(t):
    t = block(t, "    static let backgrounds:", "\n    ]\n", '''    static let backgrounds: [(id: String, name: String, words: [String])] = [
        ("auto", "跟着时间变", ["自动", "跟着时间"]),
        ("room_dawn", "早晨", ["早晨", "清晨", "早上"]),
        ("room_day", "白天", ["白天", "下午", "中午"]),
        ("room_night", "夜晚", ["夜晚", "晚上", "夜里"]),
        ("halloween", "万圣节城堡", ["万圣节", "城堡"]),
        ("christmas", "圣诞小屋", ["圣诞", "下雪", "雪景"]),
        ("room_3d", "立体房间", ["立体", "3D", "3d"]),
        ("lightbox", "灯箱", ["灯箱", "纯色背景"]),
        ("none", "不要背景", ["不要背景", "没有背景", "关掉背景", "关背景"]),
    ]
''')
    t = block(t, "    static let outfits:", "\n    ]\n", '''    static let outfits: [(id: String, name: String, words: [String])] = [
        ("default", "默认装", ["默认", "校服", "JK", "jk", "原版", "原来", "第一套", "一号", "由纪", "Yuki", "yuki"]),
        ("halloween", "万圣节装", ["万圣节", "婚纱", "第二套", "二号"]),
        ("christmas", "圣诞装", ["圣诞", "毛衣", "第三套", "三号"]),
        ("ani", "阿妮默认装", ["阿妮", "安妮", "Ani", "ani"]),      // 另一个角色，借衣服这条路切换；id 都以 ani 开头
        ("ani_halloween", "阿妮万圣节装", []),      // 叫法和由纪的共用，见 outfitID
        ("ani_christmas", "阿妮圣诞装", []),
    ]
    /// 现在屏幕里是谁
    static private(set) var isAni = false
    static var herName: String { isAni ? "阿妮" : "Yuki" }
    /// 她自己能穿的衣服
    static var wardrobe: [(id: String, name: String, words: [String])] { outfits.filter { $0.id.hasPrefix("ani") == isAni } }
    /// 她能用的背景：万圣节、圣诞这两张是 Yuki 的，阿妮的跟着节日衣服自动来
    static var places: [(id: String, name: String, words: [String])] { backgrounds.filter { !isAni || !["halloween", "christmas"].contains($0.id) } }
''')
    # 换背景、换衣服的判断换成由纪自己的（App/YukiCommands.swift）
    for a, b in (("    /// 「背景 哥特大厅」", "    /// 打开 App 时自动开始待命"), ("    /// 「换上洋装」", "    /// 名字、叫法或 id → 衣服 id")):
        i = t.index(a); t = t[:i] + t[t.index(b, i):]
    return swap(t, [
        ('var outfit: String { didSet { save("outfit", outfit) } }', 'var outfit: String { didSet { Store.isAni = outfit.hasPrefix("ani"); save("outfit", outfit) } }'),
        ('? id : nil } ?? "auto"\n', '? id : nil } ?? "auto"\n        Store.isAni = outfit.hasPrefix("ani")      // 要等上面全部填完才能读\n'),
        ('        return outfits.first { o in o.words.contains { text.contains($0) } }?.id\n', '''        if let o = outfits.first(where: { text.contains($0.name) && $0.id.hasPrefix("ani") }) { return o.id }
        let toAni = ["阿妮", "安妮", "Ani", "ani"].contains { text.contains($0) }, toYuki = text.contains("由纪") || text.lowercased().contains("yuki")
        let id = outfits.first { o in !["default", "ani"].contains(o.id) && o.words.contains { text.contains($0) } }?.id ?? outfits.first { o in o.words.contains { text.contains($0) } }?.id
        guard toAni || (isAni && !toYuki), let id else { return id }      // 只说「圣诞装」：现在是谁就给谁换
        return id == "default" || id == "ani" ? "ani" : "ani_" + id
'''),
    ])


def body(t):
    t = block(t, "    static let actions:", "\n    ]\n", '''    static var actions: [(name: String, id: String)] { Store.isAni ? aniActions : yukiActions }
    /// 飞吻、转圈、跳舞、玩手机、打游戏、吃爆米花是原作的；其余是照由纪的动作换算来的，原作没有
    private static let aniActions: [(name: String, id: String)] = [
        ("挥手", "wave"), ("点头", "nod"), ("摇头", "shake"), ("比耶", "peace"), ("飞吻", "kiss"), ("转圈", "spin"), ("跳舞", "dance"), ("生气", "angry"),
        ("玩手机", "phone"), ("打游戏", "play"), ("看报纸", "read"), ("吃爆米花", "popcorn"), ("摸头", "touch_head"), ("摸左手", "touch_hand_l"), ("摸右手", "touch_hand_r"),
    ]
    private static let yukiActions: [(name: String, id: String)] = [
        ("挥手", "wave"), ("点头", "nod"), ("摇头", "shake"), ("跳舞", "dance"), ("慢舞", "slow"), ("快舞", "dance_120bpm"),
        ("比耶", "peace"), ("飞吻", "kiss"), ("生气", "angry"), ("玩手机", "phone"), ("打游戏", "play"), ("看报纸", "read"),
        ("吃爆米花", "popcorn"), ("摸头", "touch_head"), ("摸左手", "touch_hand_l"), ("摸右手", "touch_hand_r"),
    ]
''')
    # 没接云台：云台、跟随的人设、工具、短指令都拿掉；原作不能转身，转身也拿掉；视线由她自己决定；镜头里和默认一样的拿掉
    t = block(t, "    屏幕里的你还能转身：[转身", "侧过身时用。\n", "")
    t = block(t, "    屏幕里的你还能转身：主人", "turn_body 工具。\n", "")
    t = block(t, '            "name": "turn_body"', "        ], [\n", "")
    t = block(t, '            ("转身", [', "            ]),\n", "")
    t = block(t, "        let turnWords =", "(Int(yaw))°\")\n        }\n", "")
    t = block(t, "    你能控制自己的身体：手机夹在大疆云台上", "你现在看不见东西（摄像头的画面不会给你），主人问你看到了什么就照实说看不见，不要编。\n", "    你看不见东西，主人问你看到了什么就照实说看不见，不要编。\n")
    t = block(t, "    你能控制自己的身体：手机夹在大疆云台上", "你现在看不见东西（摄像头的画面不会给你），主人问你看到了什么就照实说看不见，不要编。\n", "    主人打开摄像头时你会收到画面，可以说你看到了什么；没收到画面就照实说看不见，不要编。\n")
    t = block(t, '[[\n            "name": "gimbal"', '], [\n            "name": "change_outfit"', '[[\n            "name": "change_outfit"')
    t = block(t, '            ("视线", [', '("其他", [("停下", ["type": "body", "action": "stop"]), ("重置", ["type": "reset"])]),\n', "")
    t = block(t, '            ("镜头", shots.map', "            ]),\n", '            ("镜头", shots.filter { $0.id != "auto" }.map { s in (s.name, ["type": "view", "shot": s.id]) }),\n')
    t = block(t, '        if ["别跟了", "不跟了"', "describe(m))\n        }\n", "")
    t = block(t, "    static let menu: [", "= {\n", "    static var menu: [(title: String, items: [(name: String, msg: [String: Any]?)])] {\n")
    t = block(t, "\n        ]\n    }()\n", "    }()\n", "\n        ].filter { !$0.items.isEmpty }\n    }\n")
    t = swap(t, [
        ("            names.map { n in (n,", "            names.filter { n in actions.contains { $0.name == n } }.map { n in (n,"),
        ("static let personaForTags = \"\"\"\n", "static var personaForTags: String { \"\"\"\n"), ("static let personaForTool = \"\"\"\n", "static var personaForTool: String { \"\"\"\n"),
        ("static let toolDeclaration: [String: Any] = [\n", "static var toolDeclaration: [String: Any] { [\n"), ("Store.outfits", "Store.wardrobe"),
        ("static var outfitNames: String { ", "static var outfitNames: String { "),
    ])
    for name in ("personaForTags", "personaForTool"):
        a = t.index("static var " + name); b = t.index('\n    """\n', a) + len('\n    """'); t = t[:b] + " }" + t[b:]
    a = t.index("static var toolDeclaration"); b = t.index("\n    ]\n", a) + len("\n    ]"); t = t[:b] + " }" + t[b:]
    return swap(t, [
        ('"飞吻", "摆姿势", "生气"', '"飞吻", "转圈", "生气"'), ('"跳舞", "慢舞", "快舞", "律动", "转圈舞"', '"跳舞", "慢舞", "快舞"'),
        ('"玩手机", "打电话", "打游戏", "看报纸", "吃爆米花", "边吃边聊"', '"玩手机", "打游戏", "看报纸", "吃爆米花"'),
        ('"摸头", "摸左手", "摸右手", "摸左腿", "摸右腿"', '"摸头", "摸左手", "摸右手"'), ("[换装 洋装]", "[换装 圣诞装]"),
        ('emo("开心", "happy"), ', 'emo("开心", "happy"), emo("大笑", "great_happiness"), emo("喜欢", "love"), emo("超喜欢", "great_love"), emo("兴奋", "excited"), emo("害羞", "shy"), emo("难过", "sad"), emo("大哭", "great_sadness"), emo("烦躁", "frustration"), emo("心疼", "compassion"), emo("惊叹", "amazement"), '),
        # 她自己能做的：要有“停”；“摸”是碰到她时的躲闪，只留给菜单，不让她自己做
        ('{ actions.map { $0.name }.joined(separator: "、") }', '{ (["停"] + actions.map { $0.name }.filter { !$0.hasPrefix("摸") }).joined(separator: "、") }'),
        ("        let text = Store.simplified(raw)\n        if let a = actions.first(where: { $0.id == text.lowercased() }) { return a.id }\n", "        let text = Store.simplified(raw)\n        if text.hasPrefix(\"停\") { return \"stop\" }\n        if let a = actions.first(where: { $0.id == text.lowercased() }) { return a.id }\n"),
        ('"enum": actions.map { $0.name }, "description": "动作名"', '"enum": actionNames.components(separatedBy: "、"), "description": "动作名"'),
        ("主人让你跳舞、挥手、比耶时就做；平时表示同意可以 [动作 点头]，不同意可以 [动作 摇头]，一次回答最多一个动作，不要每句都做。", "主人让你跳舞、挥手、比耶时就做；主人让你停下、别跳了，就写 [动作 停]。一次回答最多一个动作，主人没叫你做就不要写。"),
        ("调用 play_action 工具，动作名只能是：\\(actionNames)。", "调用 play_action 工具，动作名只能是：\\(actionNames)。主人让你停下、别跳了时，动作名填「停」；没叫你做就不要调用。"),
        ('emo("疑惑", "confused"), emo("警觉", "alert")', 'emo("好奇", "curious"), emo("紧张", "alert")')])


NAME = [("你是云来（Yunlai Robot），一个住在手机屏幕里的数字生命体", "你是 \\(Store.herName)，一个住在手机屏幕里的二次元女生")]
MOODS = ["happy", "surprised", "confused", "alert", "sad", "angry", "shy", "love", "excited", "curious", "great_happiness", "great_sadness", "great_love", "frustration", "compassion", "amazement"]


QUIT = [("，云台是你的身体。", "。"), (' + "\\n云台现在的状态：" + gimbal.stateText()', " + YukiMemory.shared.prompt")]


def persona(t):
    """换人以后名字要跟着变，所以每次现算"""
    a = t.index('static let persona = """'); b = t.index('\n    """\n', a) + len('\n    """')
    return t[:a] + "static var persona: String {" + t[a:b].split("=", 1)[1] + " }" + t[b:]


def talk(t):
    t = persona(t)
    t = swap(t, QUIT + [
        ("        if let q = Body.quickCommand(text) {\n", """        if let o = Store.outfits.first(where: { "换上" + $0.name == text }) {   // 通话中也直接换
            store.outfit = o.id
            log("换装：\\(o.name)")
            scheduleClearCaptions()
            return
        }
        if let q = Body.quickCommand(text) {
"""),
        ("            store.outfit = id\n            log(\"换装：\\(Store.outfitName(id))\")\n            say(id == \"default\" ?", "            let swapped = id.hasPrefix(\"ani\") != Store.isAni\n            store.outfit = id\n            log(\"换装：\\(Store.outfitName(id))\")\n            say(swapped ? \"嗨，我是\\(Store.isAni ? \"阿妮\" : \"由纪\")，我来啦。\" : [\"default\", \"ani\"].contains(id) ?"),
        ('            log("回答：\\(reply)")\n', '            log("回答：\\(reply)")\n            YukiMemory.shared.heard(me: text, her: reply)\n'),
        ("    func cancel() {\n", "    /// 忘掉刚才聊的\n    func forget() { cancel(); history = []; userLine = \"\"; subtitle = \"\" }\n    /// 屏幕里换了个人：前面的话她没听过，通话也要重新打\n    func newPerson() { history = []; person += 1; if live.phase != .off { cancel() } }\n\n    func cancel() {\n"),
    ])
    t = swap(t, NAME + [("只能是这五个之一：[neutral] [happy] [surprised] [confused] [alert]", "只能是这些里的一个：[neutral] " + " ".join(f"[{m}]" for m in MOODS))])
    t = swap(t, [("        if Self.byeWords.contains(where: { text.contains($0) }) { conversing = false }\n        respond(to: text)\n", """        if Self.byeWords.contains(where: { text.contains($0) }) { conversing = false }
        let wait = YukiVoice.shared.niceToHear()
        guard wait > 0 else { return respond(to: text) }
        phase = .thinking      // 第一次听到你说话：先说完那句原声
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(wait))
            if self.phase == .thinking { self.respond(to: text) }
        }
""")])
    t = swap(t, [
        ("        live.onFail = { [weak self] _ in\n            guard let self = self else { return }\n", """        live.onFail = { [weak self] _ in
            guard let self = self else { return }
            if let line = self.live.takeLine() { self.respond(to: line); return }   // 打的那句话还没回答
"""),
        ("        phase = .idle\n        respond(to: text)\n", """        phase = .idle
        if live.homeReady { live.start(line: text); return }   // 家里电脑能用：用她自己的声音回答
        respond(to: text)
"""),
    ])
    t = once(t, MOVE_TALK)
    t = once(t, FIX_TALK)
    return re.sub(r'static let emotions: Set<String> = \[[^\]]*\]', 'static let emotions: Set<String> = ["neutral", ' + ", ".join(f'"{m}"' for m in MOODS) + "]", t)


HOME = [
    ("    private var socket: URLSessionWebSocketTask?\n", """    /// 这一通打给家里电脑（由纪自己的声音）；不是的话就是 Gemini
    @Published private(set) var atHome = false
    /// 家里电脑正在把模型装进内存
    @Published private(set) var waking = false
    /// 打字开始的通话：麦克风先关着，没动静就自己挂
    @Published private(set) var quietCall = false
    /// 要让你知道的一句话，几秒后消失
    @Published private(set) var notice = ""
    private var firstLine: String?        // 接通后先发这一句，不打招呼
    private var waits = 0
    private var mood = "happy"            // 家里电脑说的这一轮的心情
    private var dial = 0                  // 第几通，上一通留下的计时不算数
    private var lastMessage = Date()

    private var hasGemini: Bool { !store.geminiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
    /// 家里电脑只有由纪的声音，阿妮还走原来的路
    var homeReady: Bool { !Store.isAni && YukiHome.shared.request != nil }

    /// 没发出去的那句话，交给普通模式回答
    func takeLine() -> String? {
        defer { firstLine = nil }
        return firstLine
    }

    private func tell(_ s: String) {
        notice = s
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(6))
            if self?.notice == s { self?.notice = "" }
        }
    }

    private var socket: URLSessionWebSocketTask?
"""),
    ("    var available: Bool { !store.geminiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }\n", "    var available: Bool { homeReady || hasGemini }\n"),
    ("    func start() {\n        guard phase == .off, available else { return }\n", """    /// line：打字开始的，接通后先发这句。skipHome：家里刚才没连上，这一通不再试
    func start(line: String? = nil, skipHome: Bool = false) {
        guard phase == .off, skipHome ? hasGemini : available else { return }
        atHome = homeReady && !skipHome
        dial += 1
        waking = false; waits = 0; mood = "happy"; lastMessage = Date(); caption = ""
"""),
    ("        muted = false\n        heard = \"\"; said = \"\"\n", "        muted = line != nil\n        quietCall = line != nil\n        firstLine = line\n        heard = \"\"; said = \"\"\n"),
    ("        guard phase != .off else { return }\n        phase = .off\n", "        guard phase != .off else { return }\n        phase = .off\n        waking = false; quietCall = false; firstLine = nil\n"),
    ("        log(\"实时语音连不上：\\(reason)\")\n        stop()\n", """        log("实时语音连不上：\\(reason)")
        let line = firstLine, home = atHome && !reason.hasPrefix("麦克风")
        stop()
        firstLine = line
        if home {
            tell(reason.contains("配对码不对") ? "家里电脑说配对码不对，先用别的声音" : "家里电脑没连上，先用别的声音")
            if hasGemini { return start(line: line, skipHome: true) }     // 只试一次，Gemini 再不行就退回普通模式
        }
"""),
    ("    private func connect() async {\n        let key =", """    private func connect() async {
        let mine = dial
        if atHome {
            guard let r = YukiHome.shared.request else { return fail("地址不对") }
            modelName = "家里电脑"
            hook(URLSession.shared.webSocketTask(with: r))
            let her: [String: Any] = ["actions": Body.actionNames, "outfits": Body.outfitNames, "memory": YukiMemory.shared.prompt]
            send(["setup": ["model": "home", "yuki": her] as [String: Any]])
            return watch(mine)
        }
        let key ="""),
    ("        } catch {\n            return fail(error.localizedDescription)\n        }\n        guard phase == .connecting else { return }\n", """        } catch {
            guard phase == .connecting, dial == mine else { return }
            return fail(error.localizedDescription)
        }
        guard phase == .connecting, dial == mine else { return }
"""),
    ("        let ws = URLSession.shared.webSocketTask(with: url)\n        ws.maximumMessageSize = 8 << 20\n        socket = ws\n        ws.resume()\n        receive()\n", "        hook(URLSession.shared.webSocketTask(with: url))\n"),
    ("    /// 问谷歌：这个密钥能用哪些", """    private func hook(_ ws: URLSessionWebSocketTask) {
        ws.maximumMessageSize = 8 << 20
        socket = ws
        lastMessage = Date()
        ws.resume()
        receive()
    }

    /// 10 秒没有任何回音、或者总共 3 分钟还没接通，就算连不上（家里电脑装模型时每 2 秒会说一声）
    private func watch(_ mine: Int) {
        let began = Date()
        Task { [weak self] in
            while true {
                try? await Task.sleep(for: .seconds(1))
                guard let self = self, self.dial == mine, self.phase == .connecting else { return }
                if Date().timeIntervalSince(self.lastMessage) > 10 { return self.fail("10 秒没连上") }
                if Date().timeIntervalSince(began) > 180 { return self.fail("等了 3 分钟还没好") }
            }
        }
    }

    /// 问谷歌：这个密钥能用哪些"""),
    ("        socket?.receive { [weak self] result in\n            Task { @MainActor in\n                guard let self = self, self.socket != nil else { return }\n", "        guard let ws = socket else { return }\n        ws.receive { [weak self] result in\n            Task { @MainActor in\n                guard let self = self, self.socket === ws else { return }     // 上一通留下的不管\n"),
    ("self.log(\"实时语音断开：\\(detail)\"); self.stop() }", "self.log(\"实时语音断开：\\(detail)\"); if self.atHome { self.tell(\"和家里电脑断开了\") }; self.stop() }"),
    ("        msgCount += 1\n", "        msgCount += 1\n        lastMessage = Date()\n"),
    ("        if obj[\"setupComplete\"] != nil { ready() }\n", "        if obj[\"yukiWait\"] != nil {\n            if phase != .connecting { lastActivity = Date(); tell(\"她卡了一下，稍等\"); return }     // 通话中她那边在重开，别当成没人说话挂掉\n            waits += 1; waking = waits > 1; return\n        }\n        if obj[\"setupComplete\"] != nil { waking = false; ready() }\n"),
    ("        if (sc[\"interrupted\"] as? Bool) == true { interrupted() }\n", """        if (sc["interrupted"] as? Bool) == true { interrupted() }
        if let m = sc["mood"] as? String, Chat.emotions.contains(m) {
            mood = m
            if phase == .speaking { face.send(["type": "robot_state", "state": "speaking", "emotion": m]) }
        }
"""),
    ("        // 先让她打个招呼：", "        if let line = firstLine { firstLine = nil; sendText(line) } else {\n        // 先让她打个招呼："),
    ("用一句很短的话跟主人打个招呼。）\"]]]], \"turnComplete\": true]])\n", "用一句很短的话跟主人打个招呼。）\"]]]], \"turnComplete\": true]])\n        }\n"),
    ("        heard = \"\"; said = \"\"\n        usedOutfitTool = false\n", "        heard = \"\"; said = \"\"; mood = \"happy\"\n        usedOutfitTool = false\n"),
    ("\"state\": \"speaking\", \"emotion\": \"happy\"]", "\"state\": \"speaking\", \"emotion\": mood]"),
]


# 和家里电脑的通话断了：不挂，麦克风和喇叭都留着（在后台一关，系统就把 App 停了），自己重连，连上接着聊
AGAIN = [
    ("    private func tell(_ s: String) {\n", """    /// 断了，正在自己重连
    @Published private(set) var again = false
    private var againSince = Date()
    private var tries = 0
    private var resume = false            // 告诉家里电脑：接着上一通聊，不用重新打招呼
    private var gone: Date?               // 重连到最后也没连上的时间，回到 App 时再试一次
    private var heartbeat = Date()        // 上次听到家里电脑回应
    private var checked = Date()
    private let wire = MicLine()

    /// 断了就重连，最多试 1 分半。返回 false：不该重连，照老样子挂掉
    private func redial(_ code: Int, _ why: String) -> Bool {
        guard atHome, phase != .off, engine != nil, code != 4401, code != 4409 else { return false }     // 4401 配对码不对，4409 别处打进来了
        if !again { again = true; againSince = Date(); tries = 0 }
        guard Date().timeIntervalSince(againSince) < 90 else { return false }
        log("和家里电脑断了（\\(why)），第 \\(tries + 1) 次重连")
        wire.set(nil)
        socket?.cancel(with: .goingAway, reason: nil)
        socket = nil
        if phase == .speaking {
            backToListening()
            player?.stop()     // 排着没放完的扔掉
            if engine?.isRunning == true { player?.play() }
            pending = 0
        }
        heard = ""; said = ""; caption = ""
        waking = false; waits = 0
        phase = .connecting
        dial += 1; tries += 1
        let mine = dial, rest = min(Double(tries) - 0.5, 4)
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(rest))
            guard let self = self, self.dial == mine, self.phase == .connecting else { return }
            self.resume = true
            await self.connect()
        }
        return true
    }

    private func dropped() {
        gone = Date()
        tell("和家里电脑断开了，点话筒再打一次")
        stop()
    }

    /// 连回来了：声音设备一直开着，换条线就行
    private func backOn() {
        again = false; resume = false
        wire.set(socket)
        phase = .listening
        lastActivity = Date(); heartbeat = Date(); checked = Date()
        gateMic(open: true)
        log("重新连上家里电脑了")
        tell("接上了，接着说")
        face.send(["type": "robot_state", "state": "listening", "emotion": "neutral"])
    }

    /// 每 5 秒问一声家里电脑还在不在。换网络时连接会悄悄断掉，不问就不知道
    private func checkLine() {
        let t = Date()
        if t.timeIntervalSince(checked) > 12 { heartbeat = t }     // App 刚才被系统停过，重新数
        checked = t
        guard atHome, phase == .listening || phase == .speaking, let ws = socket else { return }
        if t.timeIntervalSince(max(heartbeat, lastMessage)) > 16 {
            if !redial(0, "16 秒没有回应") { dropped() }
            return
        }
        ws.sendPing { [weak self] err in
            guard err == nil else { return }
            Task { @MainActor in self?.heartbeat = Date() }
        }
    }

    /// 回到 App：刚才在后台断了没连上的，再打一次，接着聊
    func comeBack() {
        guard let g = gone else { return }
        gone = nil
        guard phase == .off, homeReady, Date().timeIntervalSince(g) < 300 else { return }
        start()
        resume = true
    }

    private func tell(_ s: String) {
"""),
    ("        waking = false; waits = 0; mood = \"happy\"; lastMessage = Date(); caption = \"\"\n", "        waking = false; waits = 0; mood = \"happy\"; lastMessage = Date(); caption = \"\"\n        again = false; resume = false; gone = nil\n"),
    ("        waking = false; quietCall = false; firstLine = nil\n", "        waking = false; quietCall = false; firstLine = nil\n        again = false; resume = false\n        wire.set(nil)\n"),
    ("        log(\"实时语音连不上：\\(reason)\")\n", "        if again && !reason.hasPrefix(\"麦克风\") {\n            if !redial(reason.contains(\"配对码不对\") ? 4401 : 0, reason) { dropped() }\n            return\n        }\n        log(\"实时语音连不上：\\(reason)\")\n"),
    ("            let her: [String: Any] = [\"actions\": Body.actionNames, ", "            let her: [String: Any] = [\"resume\": resume, \"actions\": Body.actionNames, "),
    ("                    if self.phase == .connecting { self.fail(detail) }\n", "                    if self.phase == .connecting { self.fail(detail) }\n                    else if self.redial(code, detail) { }\n"),
    ("        guard phase == .connecting else { return }\n        do { try startAudio() }", "        guard phase == .connecting else { return }\n        if again && engine != nil { return backOn() }\n        heartbeat = Date(); checked = Date()\n        do { try startAudio() }"),
    ("        if let line = firstLine { firstLine = nil; sendText(line) } else {\n", "        if let line = firstLine { firstLine = nil; sendText(line) } else if resume { resume = false; tell(\"接上了，接着说\") } else {\n"),
    ("                if let e = self.engine, !e.isRunning { self.restartEngine(\"发现引擎停了\") }\n", "                if let e = self.engine, !e.isRunning { self.restartEngine(\"发现引擎停了\") }\n                self.checkLine()\n"),
    ("        let ws = socket\n        pipe.send = { pcm in\n", "        self.wire.set(socket)\n        let out = self.wire\n        pipe.send = { pcm in\n"),
    ("            ws?.send(.string(s)) { _ in }\n        }\n        input.installTap", "            out.get()?.send(.string(s)) { _ in }\n        }\n        input.installTap"),
    ("/// 麦克风 → 16 kHz 16 位单声道，攒够 100 毫秒发一次（在音频线程上跑，不碰主线程的东西）\nfinal class MicPipe {\n", """/// 麦克风的声音现在往哪条连接送（音频线程在用，重连时主线程来换）
final class MicLine: @unchecked Sendable {
    private let lock = NSLock()
    private var ws: URLSessionWebSocketTask?
    func set(_ w: URLSessionWebSocketTask?) { lock.lock(); ws = w; lock.unlock() }
    func get() -> URLSessionWebSocketTask? { lock.lock(); defer { lock.unlock() }; return ws }
}

/// 麦克风 → 16 kHz 16 位单声道，攒够 100 毫秒发一次（在音频线程上跑，不碰主线程的东西）
final class MicPipe {
"""),
]


# 实时动作：声音一边放一边喂给核心，等第一批动作好了再出声（YukiMotionCore.swift）
MOVE_LIVE = [
    ("    private var pending = 0 ", """    private var heardAt = Date()         // 下面三个用来算这一轮的声音放到第几秒了
    private var heardSec = 0.0
    private var doneSec = 0.0
    private var soundRound = 0
    private var soundHeld = false        // 动作没算好，声音停着等
    private var pending = 0 """),
    ("        if !playStarted { player?.play(); playStarted = true }\n        if pending == 0 { doneSpeaking() }\n", "        YukiMotionCore.shared.finish()\n        openSound()\n        if pending == 0 { doneSpeaking() }\n"),
    ("    private func doneSpeaking() {\n", """    /// 攒够 0.3 秒、第一批动作也算好了，才出声
    private func openSound() {
        guard !playStarted, let p = player, buffered >= 0.3 || turnFinished else { return }
        guard YukiMotionCore.shared.ready else {
            let mine = soundRound
            Task { @MainActor [weak self] in
                try? await Task.sleep(for: .milliseconds(20))
                if self?.soundRound == mine { self?.openSound() }
            }
            return
        }
        p.play()
        playStarted = true
        heardAt = Date(); soundHeld = false
        let mine = soundRound
        YukiMotionCore.shared.run({ [weak self] in self?.soundAt() }, hold: { [weak self] wait in
            guard let self = self, self.soundRound == mine, self.phase == .speaking, let p = self.player else { return }
            _ = self.soundAt()               // 先把走到哪记下来，再停或接着走
            self.soundHeld = wait
            if wait { p.pause() } else { p.play() }
        })
    }

    /// 这一轮的声音放到第几秒了
    private func soundAt() -> Double? {
        guard phase == .speaking else { return nil }
        let t = Date()
        heardSec = min(max(heardSec + (soundHeld ? 0 : t.timeIntervalSince(heardAt)), doneSec - 0.1), buffered)
        heardAt = t
        return heardSec
    }

    private func doneSpeaking() {
        YukiMotionCore.shared.done()
"""),
    ("    private func backToListening() {\n", "    private func backToListening() {\n        YukiMotionCore.shared.cancel()      // 正常说完时上面已经收尾，这里只管被打断的\n        soundRound += 1\n"),
    ("        guard let e = engine else { return }\n        e.inputNode.removeTap(onBus: 0)\n", "        YukiMotionCore.shared.cancel()\n        soundRound += 1\n        guard let e = engine else { return }\n        e.inputNode.removeTap(onBus: 0)\n"),
    ("            playStarted = false\n            gateMic(open: false)\n", "            playStarted = false\n            gateMic(open: false)\n            soundRound += 1; heardSec = 0; doneSec = 0; soundHeld = false\n            YukiMotionCore.shared.begin()\n"),
    ("        if !playStarted && buffered >= 0.3 { p.play(); playStarted = true }\n        p.scheduleBuffer(buf) { [weak self] in\n", """        YukiMotionCore.shared.feed(YukiMotionCore.samples16(pcm), rate: playFormat.sampleRate)
        let mine = soundRound, sec = Double(frames) / playFormat.sampleRate
        p.scheduleBuffer(buf) { [weak self] in
"""),
    ("                self.pending = max(0, self.pending - 1)\n", "                if self.soundRound == mine { self.doneSec += sec }\n                self.pending = max(0, self.pending - 1)\n"),
    ("            face.send([\"type\": \"robot_state\", \"state\": \"speaking\", \"emotion\": mood])\n        }\n    }\n}\n", "            face.send([\"type\": \"robot_state\", \"state\": \"speaking\", \"emotion\": mood])\n        }\n        openSound()\n    }\n}\n"),
]
MOVE_TALK = [
    # 「听」的姿势：原作只在按住说话时摆，连续对话没有
    ("        face.send([\"type\": \"robot_state\", \"state\": \"listening\", \"emotion\": \"neutral\"])\n", "        face.send([\"type\": \"robot_state\", \"state\": \"listening\", \"emotion\": \"neutral\", \"press\": !conversing])\n"),
    ("    private var queue: [(text: String, audio: Task<Data?, Never>)] = []\n", """    private var queue: [(text: String, audio: Task<Data?, Never>, fed: Task<Void, Never>)] = []
    private var feeder: Task<Void, Never>?      // 按顺序把每句的声音喂给实时动作，不等前一句放完
    private var fedRound = 0
    private var fedCount = 0
    private var spokenSec = 0.0                 // 前面几句一共多少秒
"""),
    ("        queue.append((text, fetch))\n", """        let before = feeder, mine = fedRound
        let feed = Task { @MainActor [weak self] in
            await before?.value
            guard let d = await fetch.value, let self = self, self.fedRound == mine else { return }
            if self.fedCount == 0 { YukiMotionCore.shared.begin() }
            self.fedCount += 1
            if YukiMotionCore.shared.on, let s = YukiMotionCore.samples(d) { YukiMotionCore.shared.feed(s.pcm, rate: s.rate) }
        }
        feeder = feed
        queue.append((text, fetch, feed))
"""),
    ("    private func wakeQueue() {\n", """    /// 最后一句也排上了：等都喂完，告诉核心这段话到头了
    private func closeFeed() {
        let before = feeder, mine = fedRound
        feeder = Task { @MainActor [weak self] in
            await before?.value
            if self?.fedRound == mine { YukiMotionCore.shared.finish() }
        }
    }

    private func wakeQueue() {
"""),
    ("                enqueue(\"我好像连不上大脑了。\")\n            }\n        }\n        llmDone = true\n", "                enqueue(\"我好像连不上大脑了。\")\n            }\n        }\n        closeFeed()\n        llmDone = true\n"),
    ("        enqueue(text)\n        llmDone = true\n", "        enqueue(text)\n        closeFeed()\n        llmDone = true\n"),
    ("            let data = await item.audio.value\n", "            let data = await item.audio.value\n            await item.fed.value\n"),
    ("        playLoop?.cancel()\n        playLoop = nil\n", "        playLoop?.cancel()\n        playLoop = nil\n        fedRound += 1; feeder = nil; fedCount = 0; spokenSec = 0\n        YukiMotionCore.shared.cancel()\n"),
    ("        guard p.play() else { return false }\n        player = p\n", """        await YukiMotionCore.shared.untilReady()      // 只有第一句要等
        guard !Task.isCancelled, p.play() else { return false }
        player = p
        let base = spokenSec, long = p.duration
        spokenSec += long
        YukiMotionCore.shared.run({ [weak self] in base + (self?.player === p ? p.currentTime : long) }, hold: { [weak self] wait in
            guard self?.player === p else { return }
            if wait { p.pause() } else { p.play() }
        })
"""),
    ("    private func speakWithSystemVoice(_ text: String) async {\n", "    private func speakWithSystemVoice(_ text: String) async {\n        fedCount += 1\n        YukiMotionCore.shared.cancel()      // 拿不到系统语音的声音，这段改用原来的口型\n"),
    ("    private func doneSpeaking() {\n        playLoop = nil\n", "    private func doneSpeaking() {\n        YukiMotionCore.shared.done()\n        playLoop = nil\n"),
]


# 01-02 通读查出来的毛病
FIX_TALK = [
    ("    private static let byeWords = [\"再见\", \"拜拜\", \"不聊了\", \"晚安\", \"先这样\", \"退下\"]\n", ""),
    ("        if Self.byeWords.contains(where: { text.contains($0) }) { conversing = false }\n", "        if Store.isBye(text) { conversing = false }\n"),
    ("    private var history: [[String: String]] = []\n", "    private var history: [[String: String]] = []\n    private var person = 0        // 第几个人。想的时候换了人，想好的话就不记到新的人头上\n"),
    ("        history.append([\"role\": \"user\", \"content\": text])\n", "        let mine = person\n        history.append([\"role\": \"user\", \"content\": text])\n"),
    ("            history.append([\"role\": \"assistant\", ", "            if mine == person { history.append([\"role\": \"assistant\", "),
    ("\"嗯。\" : reply])\n", "\"嗯。\" : reply]) }\n"),
    ("            history.removeLast()\n", "            if mine == person, !history.isEmpty { history.removeLast() }      // 换了人就已经清空了\n"),
]
FIX_LIVE = [
    ("    static let byeWords = [\"再见\", \"拜拜\", \"不聊了\", \"晚安\", \"先这样\", \"退下\"]\n", ""),
    ("        again = false; resume = false; gone = nil\n", "        again = false; resume = false; gone = nil\n        YukiVoice.shared.hush()\n"),
    ("    private func turnComplete() {\n        let h = ", """    /// 一轮完了，或者她说到一半被打断（cut）：记下来，把他话里要办的事办了，字幕从头算
    private func settle(cut: Bool = false) {
        if cut && said.isEmpty {       // 她还没开口：他的话留着，和下一句一起算
            if let c = heard.last, !"，。！？,.!?".contains(c) { heard += "，" }
            return
        }
        let h = """),
    ("        if Self.byeWords.contains(where: { h.contains($0) }) { ending = true }\n", "        if !cut && Store.isBye(h) { ending = true }\n"),
    ("        usedOutfitTool = false\n        turnFinished = true\n", "        usedOutfitTool = false\n    }\n\n    private func turnComplete() {\n        settle()\n        turnFinished = true\n"),
    ("    private func interrupted() {\n        player?.stop()\n        player?.play()\n        playStarted = true\n        pending = 0\n        turnFinished = false\n", """    private func interrupted() {
        dropSound()
        player?.play()
        playStarted = true
        ending = false                 // 道别说到一半他又开口了，先不挂
        if atHome { settle(cut: true) }        // 家里电脑被打断后不会再说「这一轮完了」，在这里收尾；Gemini 会说
"""),
    ("    /// 攒够 0.3 秒、第一批动作也算好了，才出声\n", """    /// 排着没放完的声音不要了（插话、重连、声音设备重启）
    private func dropSound() {
        player?.stop()
        pending = 0
        turnFinished = false
    }

    /// 攒够 0.3 秒、第一批动作也算好了，才出声
"""),
    ("            player?.stop()     // 排着没放完的扔掉\n            if engine?.isRunning == true { player?.play() }\n            pending = 0\n", "            dropSound()\n            if engine?.isRunning == true { player?.play() }\n"),
    ("        guard phase != .off, let e = engine, !e.isRunning else { return }\n        do {\n", "        guard phase != .off, let e = engine, !e.isRunning else { return }\n        let bye = ending && turnFinished\n        dropSound()\n        if bye { log(\"说了再见，实时对话结束\"); return stop() }\n        do {\n"),
    ("            log(\"音频引擎重启失败：\\(error.localizedDescription)\")\n        }\n        pending = 0\n", "            log(\"音频引擎重启失败：\\(error.localizedDescription)\")\n        }\n"),
    ("        YukiMotionCore.shared.cancel()\n        soundRound += 1\n        guard let e = engine else { return }\n", "        YukiMotionCore.shared.cancel()\n        soundRound += 1\n        turnFinished = false\n        guard let e = engine else { return }\n"),
    ("                if self.soundRound == mine { self.doneSec += sec }\n", "                guard self.soundRound == mine else { return }     // 上一轮扔掉的，不算在这一轮里\n                self.doneSec += sec\n"),
]


def once(t, pairs):
    for a, b in pairs:
        assert t.count(a) == 1, f"要换的地方有 {t.count(a)} 处：" + a[:60]
        t = t.replace(a, b)
    return t


def live(t):
    """加上静音、给她看摄像头、记忆、家里电脑、实时动作"""
    t = persona(t)
    a = t.index("        // 10 秒还没 setupComplete"); b = t.index("        }\n", a) + len("        }\n")     # 换成会认「哪一通」的计时
    t = t[:a] + "        watch(mine)\n" + t[b:]
    t = extras(t)
    return once(once(once(once(t, HOME), AGAIN), MOVE_LIVE), FIX_LIVE)


def extras(t):
    return swap(t, NAME + QUIT + [
        ('    var onFail: ((String) -> Void)?\n', """    var onFail: ((String) -> Void)?
    /// 静音：她照样说话，但听不到你
    @Published var muted = false { didSet { if !muted { quietCall = false }; gateMic(open: phase != .speaking) } }
    /// 你用嘴说过话了（打字不算）
    private var spoke = false
    /// 摄像头开着
    var watching = false
    /// 你开口说话了（给她看摄像头时，趁这时补一张新的）
    var onHeard: (() -> Void)?

    /// 摄像头的一张图
    func sendPicture(_ jpeg: Data) {
        guard phase == .listening || phase == .speaking else { return }
        send(["realtimeInput": ["video": ["data": jpeg.base64EncodedString(), "mimeType": "image/jpeg"]]])
    }
"""),
        ("            heard += t\n            lastActivity = Date()\n", "            heard += t\n            lastActivity = Date()\n            spoke = true\n            onHeard?()\n"),
        ("                audioIn += 1\n                play(pcm)\n", "                audioIn += 1\n                if spoke, let nice = YukiVoice.shared.niceForLive() { play(nice) }   // 第一次听到你说话\n                play(pcm)\n"),
        ("mic?.muted = !voiceProcessing && !open", "mic?.muted = muted || (!voiceProcessing && !open)"),
        ("        engine = e; player = p; mic = pipe\n", "        engine = e; player = p; mic = pipe\n        gateMic(open: phase != .speaking)\n"),
        ("        phase = .connecting\n        ending = false\n", "        phase = .connecting\n        ending = false\n        muted = false\n"),
        ("                guard self.phase == .listening else { return }\n                if Date()", "                if (self.muted && !self.quietCall) || self.watching { self.lastActivity = Date() }   // 静音、看摄像头时不算没人说话\n                guard self.phase == .listening else { return }\n                if Date()"),
        ('            "tools": [Body.toolDeclaration],\n', '            "tools": [Body.toolDeclaration],\n            "contextWindowCompression": ["slidingWindow": [String: Any]()],   // 开摄像头时不压缩的话两分钟就断\n'),
        ('        if !s.isEmpty { log("回答：\\(s)") }\n', '        if !s.isEmpty { log("回答：\\(s)") }\n        YukiMemory.shared.heard(me: h, her: s)\n'),
    ])


FILES = {"Store.swift": store, "Body.swift": body, "Talk.swift": talk, "Live.swift": live, "Gimbal.swift": lambda t: t, "Duml.swift": lambda t: t}
if __name__ == "__main__":
    os.makedirs(DST, exist_ok=True)
    for name, fix in FILES.items():
        with open(os.path.join(SRC, name), encoding="utf8") as f:
            text = fix(f.read().replace("\r\n", "\n"))
        with open(os.path.join(DST, name), "w", encoding="utf8", newline="\n") as f:
            f.write(text)
    print("对话代码准备好了：" + "、".join(FILES))
