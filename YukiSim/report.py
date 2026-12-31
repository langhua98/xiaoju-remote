#!/usr/bin/env python3
"""看 sim_log.csv：画面顺不顺、手和头有没有突然跳、从“听你说”开口时头退得多猛。只打印数字。"""
import csv, math, sys
L = open(sys.argv[1], encoding="utf8").read().splitlines()
if len(L) < 5: sys.exit("没有逐帧记录")
print(L[0])
R = list(csv.DictReader(L[1:]))
R = [r for r in R if r.get("jawOpen")]
B = ["Wrist_L", "Wrist_R", "Head_M", "Root_M"]
d = sorted(float(r["dt"]) for r in R)
print(f"画面 {len(R)} 个，平均每秒 {len(R) / max(sum(d), .001):.1f} 个，最慢一个 {d[-1] * 1000:.0f} 毫秒，超过 100 毫秒的 {sum(x > .1 for x in d)} 个")
talk = [r for r in R if r["playing"] == "1"]
print(f"说话时 {len(talk)} 个画面，算一批 {max([float(r['gen']) for r in talk] or [0]):.2f} 秒，动作断粮的画面 {sum(r['state'] == '1' and float(r['hold']) > .1 for r in talk)} 个")
out = []
for i in range(2, len(R)):
    p = [[list(map(float, R[k][b].split())) for b in B] for k in (i - 2, i - 1, i)]
    for n, b in enumerate(B):
        v0 = [x - y for x, y in zip(p[1][n], p[0][n])]; v1 = [x - y for x, y in zip(p[2][n], p[1][n])]
        out.append((math.dist(v0, v1) * 1000, math.hypot(*v1) * 1000, b, i))
out.sort(reverse=True)
seen = []
for a, v, b, i in out:
    if any(abs(i - k) < 15 for k in seen): continue
    seen.append(i); r = R[i]
    print(f"突变 {a:.0f} 毫米（这一画面移动 {v:.0f}）{b} 第 {int(r['ms']) / 1000:.2f} 秒 dt {float(r['dt']) * 1000:.0f} 毫秒 状态{r['state']} {r['brain']} 动画占 {r['weight']} 剩 {r['left']}")
    if len(seen) >= 10: break

# 从“听你说”开口：头在 1.4 秒里最快多少、0.2 秒里走了多少
at = lambda i, b="Head_M": list(map(float, R[i][b].split()))
ms = [int(r["ms"]) for r in R]
for i in range(1, len(R)):
    if R[i]["turn"] == "0" or R[i]["turn"] == R[i - 1]["turn"]: continue
    if not any(R[k]["brain"] == "Listening" for k in range(max(i - 12, 0), i + 1)): print(f"开口 第 {ms[i] / 1000:.2f} 秒：不是从“听你说”开始的（{R[i]['brain']}）"); continue
    j = i; top = 0; k2 = i
    while j < len(R) - 1 and ms[j] < ms[i] + 1400:
        j += 1
        if ms[j] <= ms[i] + 200: k2 = j
        k = j
        while k > 0 and ms[j] - ms[k] < 45: k -= 1
        top = max(top, math.dist(at(j), at(k)) / max(ms[j] - ms[k], 1) * 1000)
    said = next((ms[k] - ms[i] for k in range(i, len(R)) if R[k]["playing"] == "1"), -1)
    fair = R[i - 1]['state'] == '0' and float(R[i - 1]['weight']) > .98
    print(f"开口 第 {ms[i] / 1000:.2f} 秒 {'改后' if R[i]['fix'] == '1' else '现在'}{'' if fair else '（起点还没站稳，不算数）'}：头最快 {top * 100:.0f} 厘米/秒，头 0.2 秒走了 {math.dist(at(i), at(k2)) * 100:.1f} 厘米，1.4 秒共 {math.dist(at(i), at(j)) * 100:.1f} 厘米，{said / 1000:.2f} 秒后开始动嘴")
