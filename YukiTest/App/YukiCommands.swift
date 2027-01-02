import Foundation

/// 话里的指令：换背景、换衣服、道别。一句话按标点切成小段，整小段只由下面这些词拼成才算；
/// 多出别的字就是在聊别的事（「去上班了，晚上见」「我刚换衣服」），不动，交给她自己听懂再决定。
/// 原来 App/Store.swift 里那两个同名的，编译前由 shared.py 拿掉
extension Store {
    private static let soft = ["请", "麻烦", "你", "那", "就", "快", "快点", "赶紧", "赶快", "能", "能不能", "可以", "可不可以", "帮我", "给我", "替我", "我想看", "我要看", "我想让你", "我要你", "想看", "让我看", "看看", "看", "一下", "下", "个", "一", "件", "套", "张", "身", "那个", "那件", "那套", "那张", "的", "吧", "啊", "呀", "嘛", "吗", "呢", "哦", "哈", "好吗", "好不好", "行吗", "行不行", "来", "去", "把", "再", "先", "重新", "嗯", "好", "宝贝", "宝宝", "老婆", "亲爱的", "由纪", "yuki", "阿妮", "安妮", "ani"]
    private static let changes = ["换", "换上", "换成", "换到", "换回", "换回来", "换回去", "穿", "穿上", "穿回", "衣服", "裙子", "装"]
    private static let scenes = ["换", "换成", "换到", "切", "切换", "切成", "切到", "切换到", "改", "改成", "变", "变成", "调成", "设成", "用", "到", "回", "回到", "关掉", "关", "不要", "没有", "去掉", "背景", "画面"]
    private static let byes = ["再见", "拜拜", "不聊了", "晚安", "先这样", "退下", "你退下"]
    private static let softBye = ["那", "好", "好的", "好了", "行", "嗯", "ok", "我", "我们", "咱们", "今天", "现在", "就", "先", "要", "得", "去", "睡", "睡觉", "休息", "挂", "撤", "走", "了", "啦", "咯", "喽", "哦", "噢", "喔", "啊", "呀", "哈", "吧", "嘛", "宝贝", "宝宝", "老婆", "亲爱的", "由纪", "yuki", "阿妮", "明天", "晚上", "回头", "下次", "改天", "见", "聊", "再", "你也", "早点", "祝你", "好梦", "做个好梦", "爱你", "么么哒"]

    private static func pieces(_ raw: String) -> [String] {
        simplified(raw).lowercased().components(separatedBy: CharacterSet(charactersIn: "，。！？；：、,.!?;:~～…“”\n")).filter { !$0.isEmpty }
    }

    private static func only(_ piece: String, _ words: [String]) -> Bool {
        let any = words.sorted { $0.count > $1.count }.map { NSRegularExpression.escapedPattern(for: $0) }.joined(separator: "|")
        return piece.count <= 20 && piece.range(of: "^(?:" + any + ")+$", options: .regularExpression) != nil
    }

    private static func has(_ piece: String, _ words: [String]) -> Bool { words.contains { piece.contains($0) } }

    /// 就这一小段有内容，别的都是叫名字、「好」「那」这类字
    private static func alone(_ all: [String]) -> Bool { all.filter { !only($0, soft) }.count <= 1 }

    /// 道别：「晚安」「好了先这样吧」「拜拜，明天见」。「他没跟我说晚安」「先这样，再那样」不算
    static func isBye(_ raw: String) -> Bool {
        let all = pieces(raw)
        for (i, p) in all.enumerated() where has(p, byes) && only(p, byes + softBye) {
            if i == all.count - 1 || !p.contains("先这样") { return true }
        }
        return false
    }

    /// 「换到夜晚」「背景换成早晨」「换个背景」「去城堡」→ 背景 id；不是换背景返回 nil
    static func backgroundCommand(_ raw: String, current: String = "auto") -> String? {
        let all = pieces(raw)
        var spots: [(id: String, word: String)] = [("auto", "卧室")]      // 只说了卧室、没说什么时候，就跟着时间
        for b in places { for w in [b.name, b.id] + b.words { spots.append((b.id, w.lowercased())) } }
        spots.sort { $0.word.count > $1.word.count }                      // 从长的开始比，免得短的先把长的截走
        let known = soft + scenes + spots.map { $0.word }
        for p in all where only(p, known) {
            let about = p.contains("背景")
            if let s = spots.first(where: { p.contains($0.word) }) {
                if about || has(p, ["换到", "切到", "切换到"]) || (p.contains("去") && has(p, ["城堡", "小屋", "房间", "卧室", "灯箱", "雪景"])) { return s.id }
            } else if about {
                if has(p, ["关", "不要", "没有", "去掉"]) { return "none" }
                guard has(p, ["换", "切", "改", "变"]) || (p == "背景" && alone(all)) else { continue }
                let i = places.firstIndex { $0.id == current } ?? 0
                return places[(i + 1) % places.count].id
            }
        }
        return nil
    }

    /// 「换上圣诞装」「换件衣服」「换回原来的」「换成阿妮」→ 衣服 id；不是换装返回 nil。current：现在穿的
    static func outfitCommand(_ raw: String, current: String = "default") -> String? {
        let all = pieces(raw)
        var known = soft + changes
        for o in outfits { known += ([o.name] + o.words).map { $0.lowercased() } }
        for p in all where has(p, ["换", "穿上", "穿回"]) && only(p, known) {
            let id = outfitID(named: p)
            if has(p, ["换回", "穿回"]) {      // 没说是谁、是哪套节日衣服：穿着节日装就换回她自己的默认装，不然就换回由纪
                if let id, !["default", "ani"].contains(id) || has(p, ["阿妮", "安妮", "ani"]) { return id }
                return current.hasPrefix("ani_") && !has(p, ["由纪", "yuki"]) ? "ani" : "default"
            }
            // 光叫她名字（「由纪换件衣服」）不算说了哪套
            let called = id == (isAni ? "ani" : "default") && !has(p, ["默认", "校服", "jk", "原版", "原来", "第一套", "一号"])
            let next = has(p, ["衣服", "换装", "套", "身", "件"])
            if let id, !called || !next { return id }
            // 没说哪套就换下一套。一长句里光有「换衣服」三个字，多半是说他自己，要带着「你」「吧」这类字才算
            guard next, alone(all) || has(p, ["你", "吧", "嘛", "吗", "请", "能", "可以", "给我", "帮我", "好不好"]) else { continue }
            let i = wardrobe.firstIndex { $0.id == current } ?? 0
            return wardrobe[(i + 1) % wardrobe.count].id
        }
        return nil
    }
}
