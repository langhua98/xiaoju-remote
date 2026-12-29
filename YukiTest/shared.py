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
    ]
''')
    return block(t, "    static let outfits:", "\n    ]\n", '''    static let outfits: [(id: String, name: String, words: [String])] = [
        ("default", "默认装", ["默认", "校服", "JK", "jk", "原版", "原来", "第一套", "一号"]),
        ("halloween", "万圣节装", ["万圣节", "婚纱", "第二套", "二号"]),
        ("christmas", "圣诞装", ["圣诞", "毛衣", "第三套", "三号"]),
    ]
''')


def body(t):
    t = block(t, "    static let actions:", "\n    ]\n", '''    static let actions: [(name: String, id: String)] = [
        ("挥手", "wave"), ("点头", "nod"), ("摇头", "shake"), ("跳舞", "dance"), ("慢舞", "slow"), ("快舞", "dance_120bpm"),
        ("比耶", "peace"), ("飞吻", "kiss"), ("生气", "angry"), ("玩手机", "phone"), ("打游戏", "play"), ("看报纸", "read"),
        ("吃爆米花", "popcorn"), ("摸头", "touch_head"), ("摸左手", "touch_hand_l"), ("摸右手", "touch_hand_r"),
    ]
''')
    return swap(t, [
        ('"飞吻", "摆姿势", "生气"', '"飞吻", "生气"'), ('"跳舞", "慢舞", "快舞", "律动", "转圈舞"', '"跳舞", "慢舞", "快舞"'),
        ('"玩手机", "打电话", "打游戏", "看报纸", "吃爆米花", "边吃边聊"', '"玩手机", "打游戏", "看报纸", "吃爆米花"'),
        ('"摸头", "摸左手", "摸右手", "摸左腿", "摸右腿"', '"摸头", "摸左手", "摸右手"'), ("[换装 洋装]", "[换装 圣诞装]")])


NAME = [("你是云来（Yunlai Robot），一个住在手机屏幕里的数字生命体", "你是 Yuki，一个住在手机屏幕里的二次元女生")]
MOODS = ["happy", "surprised", "confused", "alert", "sad", "angry", "shy", "love", "excited", "curious"]


def talk(t):
    t = swap(t, NAME + [("只能是这五个之一：[neutral] [happy] [surprised] [confused] [alert]", "只能是这些里的一个：[neutral] " + " ".join(f"[{m}]" for m in MOODS))])
    return re.sub(r'static let emotions: Set<String> = \[[^\]]*\]', 'static let emotions: Set<String> = ["neutral", ' + ", ".join(f'"{m}"' for m in MOODS) + "]", t)


FILES = {"Store.swift": store, "Body.swift": body, "Talk.swift": talk, "Live.swift": lambda t: swap(t, NAME), "Gimbal.swift": lambda t: t, "Duml.swift": lambda t: t}
if __name__ == "__main__":
    os.makedirs(DST, exist_ok=True)
    for name, fix in FILES.items():
        with open(os.path.join(SRC, name), encoding="utf8") as f:
            text = fix(f.read().replace("\r\n", "\n"))
        with open(os.path.join(DST, name), "w", encoding="utf8", newline="\n") as f:
            f.write(text)
    print("对话代码准备好了：" + "、".join(FILES))
