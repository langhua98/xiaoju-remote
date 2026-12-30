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
        ("none", "不要背景", ["不要背景", "没有背景", "关掉背景", "关背景"]),
    ]
''')
    t = block(t, "    static let outfits:", "\n    ]\n", '''    static let outfits: [(id: String, name: String, words: [String])] = [
        ("default", "默认装", ["默认", "校服", "JK", "jk", "原版", "原来", "第一套", "一号", "由纪", "Yuki", "yuki"]),
        ("halloween", "万圣节装", ["万圣节", "婚纱", "第二套", "二号"]),
        ("christmas", "圣诞装", ["圣诞", "毛衣", "第三套", "三号"]),
        ("ani", "阿妮", ["阿妮", "安妮", "Ani", "ani"]),      // 另一个角色，借衣服这条路切换
    ]
    /// 现在屏幕里是谁
    static private(set) var isAni = false
    static var herName: String { isAni ? "阿妮" : "Yuki" }
    /// 她自己能穿的衣服
    static var wardrobe: [(id: String, name: String, words: [String])] { outfits.filter { ($0.id == "ani") == isAni } }
    /// 她能用的背景：万圣节、圣诞是 Yuki 的
    static var places: [(id: String, name: String, words: [String])] { backgrounds.filter { !isAni || !["halloween", "christmas"].contains($0.id) } }
''')
    return swap(t, [
        ('var outfit: String { didSet { save("outfit", outfit) } }', 'var outfit: String { didSet { Store.isAni = outfit == "ani"; save("outfit", outfit) } }'),
        ('? id : nil } ?? "auto"\n', '? id : nil } ?? "auto"\n        Store.isAni = outfit == "ani"      // 要等上面全部填完才能读\n'),
        ("        if let id = outfitID(named: text) { return id }\n", "        if let id = outfitID(named: text) { return isAni && [\"halloween\", \"christmas\"].contains(id) ? nil : id }   // 阿妮没有这两套\n"),
        ("            let i = outfits.firstIndex { $0.id == current } ?? 0\n            return outfits[(i + 1) % outfits.count].id\n", "            guard !isAni else { return nil }\n            let i = wardrobe.firstIndex { $0.id == current } ?? 0\n            return wardrobe[(i + 1) % wardrobe.count].id\n"),
        ("if let b = backgrounds.first(where:", "if let b = places.first(where:"), ("let words = backgrounds.flatMap", "let words = places.flatMap"),
        ("            let i = backgrounds.firstIndex { $0.id == current } ?? 0\n            return backgrounds[(i + 1) % backgrounds.count].id\n", "            let i = places.firstIndex { $0.id == current } ?? 0\n            return places[(i + 1) % places.count].id\n"),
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
        ("static var outfitNames: String { ", "static var outfitNames: String { Store.isAni ? \"（只有身上这一套，换不了）\" : "),
    ])
    for name in ("personaForTags", "personaForTool"):
        a = t.index("static var " + name); b = t.index('\n    """\n', a) + len('\n    """'); t = t[:b] + " }" + t[b:]
    a = t.index("static var toolDeclaration"); b = t.index("\n    ]\n", a) + len("\n    ]"); t = t[:b] + " }" + t[b:]
    return swap(t, [
        ('"飞吻", "摆姿势", "生气"', '"飞吻", "转圈", "生气"'), ('"跳舞", "慢舞", "快舞", "律动", "转圈舞"', '"跳舞", "慢舞", "快舞"'),
        ('"玩手机", "打电话", "打游戏", "看报纸", "吃爆米花", "边吃边聊"', '"玩手机", "打游戏", "看报纸", "吃爆米花"'),
        ('"摸头", "摸左手", "摸右手", "摸左腿", "摸右腿"', '"摸头", "摸左手", "摸右手"'), ("[换装 洋装]", "[换装 圣诞装]"),
        ('emo("开心", "happy"), ', 'emo("开心", "happy"), emo("大笑", "great_happiness"), emo("喜欢", "love"), emo("超喜欢", "great_love"), emo("兴奋", "excited"), emo("害羞", "shy"), emo("难过", "sad"), emo("大哭", "great_sadness"), emo("烦躁", "frustration"), emo("心疼", "compassion"), emo("惊叹", "amazement"), '),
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
        ("            store.outfit = id\n            log(\"换装：\\(Store.outfitName(id))\")\n            say(id == \"default\" ?", "            let swapped = (id == \"ani\") != Store.isAni\n            store.outfit = id\n            log(\"换装：\\(Store.outfitName(id))\")\n            say(swapped ? \"嗨，我是\\(Store.isAni ? \"阿妮\" : \"由纪\")，我来啦。\" : id == \"default\" ?"),
        ('            log("回答：\\(reply)")\n', '            log("回答：\\(reply)")\n            YukiMemory.shared.heard(me: text, her: reply)\n'),
        ("    func cancel() {\n", "    /// 忘掉刚才聊的\n    func forget() { cancel(); history = []; userLine = \"\"; subtitle = \"\" }\n    /// 屏幕里换了个人：前面的话她没听过，通话也要重新打\n    func newPerson() { history = []; if live.phase != .off { cancel() } }\n\n    func cancel() {\n"),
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
    return re.sub(r'static let emotions: Set<String> = \[[^\]]*\]', 'static let emotions: Set<String> = ["neutral", ' + ", ".join(f'"{m}"' for m in MOODS) + "]", t)


def live(t):
    """加上静音、给她看摄像头、记忆"""
    t = persona(t)
    return swap(t, NAME + QUIT + [
        ('    var onFail: ((String) -> Void)?\n', """    var onFail: ((String) -> Void)?
    /// 静音：她照样说话，但听不到你
    @Published var muted = false { didSet { gateMic(open: phase != .speaking) } }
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
        ("                guard self.phase == .listening else { return }\n                if Date()", "                if self.muted || self.watching { self.lastActivity = Date() }   // 静音、看摄像头时不算没人说话\n                guard self.phase == .listening else { return }\n                if Date()"),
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
