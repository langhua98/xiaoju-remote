#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""小橘遥控 · 发送端。

在 A 设备（或任意能上网的终端）跑：往云盘收件箱写一条指令，等 B 把回执写回来。
B 设备装了「小橘遥控」App 并开着「待命」。

环境变量：
  XIAOJU_BASE   云盘地址，默认 https://node.tail823dbd.ts.net
  XIAOJU_TOKEN  云盘令牌 xa_…（必填，要有写权限）
  XIAOJU_PAIR   配对口令，要和 B 手机里填的一样

例子：
  遥控.py 测试机B info
  遥控.py 测试机B photo --lens front
  遥控.py 测试机B audio --seconds 8
  遥控.py 测试机B torch --on
  遥控.py 测试机B torch --off
  遥控.py 测试机B location
  遥控.py 测试机B ring --seconds 5
  遥控.py 测试机B shell --cmd "ls -la /sdcard"
  遥控.py 测试机B gimbal                       （大疆云台状态）
  遥控.py 测试机B gimbal --go turn --yaw 30     （往右转 30°，闭环）
  遥控.py 测试机B gimbal --go look --yaw -45 --pitch 10   （转到相对归位点的方向）
  遥控.py 测试机B gimbal --go move --yaw 20 --ms 1000     （按 20°/s 转 1 秒）
  遥控.py 测试机B gimbal --go center          （回到归位点）

  屏幕里的机器人（3D 角色，iPhone 被控端）：
  遥控.py 测试机B robot                                  （状态：衣服、表情、镜头、朝向、正在做的动作）
  遥控.py 测试机B robot --robot act --name 跳舞          （做动作：挥手 点头 摇头 跳舞 比耶 飞吻 生气 玩手机 打游戏 看报纸 吃爆米花）
  遥控.py 测试机B robot --robot view --shot 特写         （镜头：自动 全身 半身 特写）
  遥控.py 测试机B robot --robot view --orbit 40 --tilt 10   （镜头绕到她的左前方、稍微从上往下看）
  遥控.py 测试机B robot --robot turn --yaw 90            （转身到 90°，正 = 转向屏幕右边；180 背对）
  遥控.py 测试机B robot --robot turn --by -30            （在现在的基础上再转 -30°）
  遥控.py 测试机B robot --robot look --x 0.6 --y -0.2 --hold 8   （看向屏幕右上方 8 秒；--free 放开）
  遥控.py 测试机B robot --robot emotion --name happy --hold 3    （表情，3 秒后回去；不给 --hold 一直保持）
  遥控.py 测试机B robot --robot outfit --name 洋装        （换装）
  遥控.py 测试机B robot --robot say --text "你好呀[动作 挥手]"   （让她说一句话，可以带标签）
  遥控.py 测试机B robot --robot reset                    （回到默认：自动镜头、面向屏幕、平静）
"""
import argparse, base64, json, os, sys, time, urllib.error, urllib.parse, urllib.request, uuid

BASE = os.environ.get("XIAOJU_BASE", "https://node.tail823dbd.ts.net").rstrip("/")
TOKEN = os.environ.get("XIAOJU_TOKEN", "")
PAIR = os.environ.get("XIAOJU_PAIR", "0")  # 法莉娅（安卓）默认口令是 0


def req(method, path, query=None, data=None, ctype="application/octet-stream"):
    url = BASE + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    r = urllib.request.Request(url, method=method, data=data)
    r.add_header("Authorization", "Bearer " + TOKEN)
    if data is not None:
        r.add_header("Content-Type", ctype)
    with urllib.request.urlopen(r, timeout=120) as resp:
        return resp.read()


def put_file(path, raw, ctype="application/octet-stream"):
    return req("PUT", "/api/agent/v1/files", query={"path": path}, data=raw, ctype=ctype)


def list_dir(path):
    try:
        j = json.loads(req("GET", "/api/agent/v1/items", query={"path": path, "limit": "1000"}))
        return j.get("children") or []
    except Exception:
        return []


def relay_send(box, obj):
    """即时信箱（服务端内存里，长轮询，比写文件快得多）。服务端还没有时返回 False。"""
    try:
        req("POST", "/api/agent/v1/relay", query={"box": box},
            data=json.dumps(obj, ensure_ascii=False).encode("utf-8"), ctype="application/json")
        return True
    except urllib.error.HTTPError as e:
        if e.code in (404, 405, 501):  # 服务端还没上即时信箱
            return False
        raise


def relay_wait(box, seconds):
    j = json.loads(req("GET", "/api/agent/v1/relay", query={"box": box, "wait": str(seconds)}))
    return [m.get("body") for m in j.get("messages") or []]


def download(item_id):
    return req("GET", f"/api/agent/v1/items/{item_id}/content")


def main():
    ap = argparse.ArgumentParser(description="小橘遥控发送端")
    ap.add_argument("device", help="B 设备的名字，和 App 里填的一样")
    ap.add_argument("action", choices=["info", "photo", "audio", "location", "torch", "vibrate", "ring", "shell", "gimbal",
                                       "monitor", "monitor_status", "update", "robot", "log"])
    ap.add_argument("--lens", choices=["back", "front"], default="back")
    ap.add_argument("--seconds", type=int, default=5)
    ap.add_argument("--on", action="store_true")
    ap.add_argument("--off", action="store_true")
    ap.add_argument("--ms", type=int, default=800)
    ap.add_argument("--cmd", default="")
    ap.add_argument("--go", default="status",
                    choices=["status", "connect", "disconnect", "turn", "look", "move", "stop", "center", "home"],
                    help="gimbal 的动作")
    ap.add_argument("--yaw", type=float, help="gimbal：左右（度，或 move 时的度每秒）")
    ap.add_argument("--pitch", type=float, help="gimbal：上下（度，或 move 时的度每秒）")
    ap.add_argument("--robot", default="status",
                    choices=["status", "act", "view", "turn", "look", "emotion", "outfit", "say", "reset"],
                    help="robot 的动作")
    ap.add_argument("--name", help="robot：act 的动作名、emotion 的表情名、outfit 的衣服名")
    ap.add_argument("--shot", help="robot view：自动 全身 半身 特写（或 auto full bust face）")
    ap.add_argument("--orbit", type=float, help="robot view：镜头绕着她转多少度（正 = 往屏幕右边绕）")
    ap.add_argument("--tilt", type=float, help="robot view：镜头俯仰（度，正 = 从上往下看）")
    ap.add_argument("--by", type=float, help="robot turn：在现在的基础上再转多少度")
    ap.add_argument("--x", type=float, help="robot look：-1～1，正 = 屏幕右")
    ap.add_argument("--y", type=float, help="robot look：-1～1，正 = 屏幕下")
    ap.add_argument("--hold", type=float, help="robot look / emotion：保持多少秒")
    ap.add_argument("--free", action="store_true", help="robot look：放开视线")
    ap.add_argument("--text", help="robot say：要她说的话")
    ap.add_argument("--save", default=".", help="回执里的文件下载到哪个目录")
    ap.add_argument("--timeout", type=int, default=90, help="等回执最多多少秒")
    ap.add_argument("--check", action="store_true", help="update：只看有没有新版本，不下载")
    ap.add_argument("--lines", type=int, default=200, help="log：要最近多少行运行记录（安卓 0.37）")
    ap.add_argument("--set", default="", help='monitor：要改的字段（JSON），例如 \'{"duty": false}\'')
    a = ap.parse_args()

    if not TOKEN:
        sys.exit("先设置 XIAOJU_TOKEN（云盘令牌）")

    cid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    cmd = {"id": cid, "pair": PAIR, "do": a.action}
    if a.action == "photo":
        cmd["lens"] = a.lens
    elif a.action in ("audio", "ring"):
        cmd["seconds"] = a.seconds
    elif a.action == "torch":
        cmd["on"] = not a.off  # 默认开，--off 关
    elif a.action == "vibrate":
        cmd["ms"] = a.ms
    elif a.action == "update":
        if a.check:
            cmd["check"] = True
        a.timeout = max(a.timeout, 300)  # 要下载安装包，慢一点
    elif a.action == "monitor" and a.set:
        cmd.update({k: v for k, v in json.loads(a.set).items() if k not in ("id", "pair", "do")})
    elif a.action == "log":
        cmd["lines"] = a.lines
    elif a.action == "shell":
        if not a.cmd:
            sys.exit("shell 要用 --cmd 给命令")
        cmd["cmd"] = a.cmd
    elif a.action == "gimbal":
        cmd["action"] = a.go
        if a.yaw is not None:
            cmd["yaw"] = a.yaw
        if a.pitch is not None:
            cmd["pitch"] = a.pitch
        if a.go == "move":
            cmd["ms"] = a.ms
    elif a.action == "robot":
        cmd["action"] = a.robot
        r = a.robot
        if r == "act" or r == "emotion":
            if not a.name:
                sys.exit(f"robot {r} 要用 --name")
            cmd["name"] = a.name
            if r == "emotion" and a.hold:
                cmd["ms"] = int(a.hold * 1000)
        elif r == "outfit":
            if not a.name:
                sys.exit("robot outfit 要用 --name（校服 / 洋装 / 运动装 / 卫衣，或 default / outfit2 / sporty / hoodie）")
            cmd["name"] = a.name
        elif r == "view":
            for k in ("shot", "orbit", "tilt"):
                if getattr(a, k) is not None:
                    cmd[k] = getattr(a, k)
        elif r == "turn":
            if a.by is not None:
                cmd["by"] = a.by
            elif a.yaw is not None:
                cmd["yaw"] = a.yaw
            else:
                sys.exit("robot turn 要用 --yaw（转到多少度）或 --by（再转多少度）")
        elif r == "look":
            if a.free:
                cmd["free"] = True
            else:
                cmd["x"] = a.x or 0
                cmd["y"] = a.y or 0
                if a.hold is not None:
                    cmd["ms"] = int(a.hold * 1000)
        elif r == "say":
            if not a.text:
                sys.exit("robot say 要用 --text")
            cmd["text"] = a.text

    sent = time.time()
    via_relay = relay_send(f"遥控/{a.device}/收件", cmd)
    if not via_relay:
        inbox = f"/小橘推送/遥控/{a.device}/收件/{cid}.json"
        put_file(inbox, json.dumps(cmd, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
    print(f"已发送 [{a.action}] → {a.device}（id {cid}{'' if via_relay else '，走文件信箱'}），等回执…")

    outbox = f"/小橘推送/遥控/{a.device}/回执"
    deadline = time.time() + a.timeout
    while time.time() < deadline:
        r = None
        if via_relay:
            left = max(1, min(25, int(deadline - time.time())))
            got = relay_wait(f"遥控/{a.device}/回执/{cid}", left)
            r = got[0] if got else None
        else:
            time.sleep(1)
            it = next((x for x in list_dir(outbox) if x.get("name") == f"{cid}.json"), None)
            if it:
                r = json.loads(download(it["id"]))
        if not r:
            continue
        print(f"—— 回执（{time.time() - sent:.1f} 秒）——")
        print(r.get("text", ""))
        if isinstance(r.get("status"), dict):  # monitor / monitor_status：侦测状态和耗电诊断
            print(json.dumps(r["status"], ensure_ascii=False, indent=2))
        if isinstance(r.get("robot"), dict):  # robot：屏幕里机器人现在的状态
            print("机器人：" + json.dumps(r["robot"], ensure_ascii=False))
        for fp in r.get("files", []):
            if isinstance(fp, dict):  # 即时信箱：文件直接放在回执里
                out = os.path.join(a.save, f"{cid}-{fp.get('name', 'file')}")
                with open(out, "wb") as f:
                    f.write(base64.b64decode(fp.get("data", "")))
                print("已保存：" + out)
                continue
            name = os.path.basename(fp)
            # 回执里的是云盘路径，再按路径找到文件下载
            folder = os.path.dirname(fp)
            match = next((x for x in list_dir(folder) if x.get("name") == name), None)
            if match:
                out = os.path.join(a.save, f"{cid}-{name}")
                with open(out, "wb") as f:
                    f.write(download(match["id"]))
                print("已下载：" + out)
        return
    print("超时没收到回执。确认 B 手机开着 App 的「待命」、口令一致、设备名一致。")


if __name__ == "__main__":
    main()
