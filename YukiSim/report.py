#!/usr/bin/env python3
"""看 sim_log.csv：画面顺不顺、说话时手和头有没有突然跳。只打印数字。"""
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
