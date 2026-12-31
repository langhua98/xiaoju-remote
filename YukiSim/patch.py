#!/usr/bin/env python3
"""只在模拟器测试里用：给编译机上临时那份 YukiTest 加一个自动说话的测试。手机版的代码不受影响。
她的文件夹里出现 sim_talk.wav 就说一遍（用完删掉）；出现 sim_stop 就打断。"""
p = "App/YukiVoice.swift"
s = open(p, encoding="utf8").read()
s += '''
extension YukiVoice {
    /// 模拟器测试：每 0.2 秒看一眼有没有要说的
    func simLoop() {
        setvbuf(stdout, nil, _IOLBF, 0)
        Task { @MainActor in
            let fm = FileManager.default
            while true {
                try? await Task.sleep(for: .milliseconds(200))
                guard let home = face?.home else { continue }
                let u = home.appendingPathComponent("sim_talk.wav"), stop = home.appendingPathComponent("sim_stop")
                if fm.fileExists(atPath: stop.path) { try? fm.removeItem(at: stop); print("[Sim] 打断"); YukiMotionCore.shared.cancel() }
                guard fm.fileExists(atPath: u.path) else { continue }
                let core = YukiMotionCore.shared
                await core.opened()
                let d = try? Data(contentsOf: u)
                try? fm.removeItem(at: u)
                print("[Sim] 模型状态 \\(ym_state()) \\(String(cString: ym_error()))")
                guard let d, let s = YukiMotionCore.samples(d), core.begin() else { print("[Sim] 开不了口"); continue }
                let t0 = Date(), mine = core.turn, long = Double(s.pcm.count) / s.rate
                core.feed(s.pcm, rate: s.rate); core.finish()
                await core.untilReady()
                print(String(format: "[Sim] 声音 %.2f 秒，等了 %.2f 秒，动作好了 %d", long, Date().timeIntervalSince(t0), ym_playable(mine)))
                let p = try? AVAudioPlayer(data: d)
                let ok = p?.play() ?? false, t1 = Date()
                print("[Sim] 放声音 \\(ok)")
                var last = -1.0, jumps = 0
                core.run {
                    let wall = Date().timeIntervalSince(t1)
                    if wall >= long { print("[Sim] 说完，计时乱跳 \\(jumps) 次"); return nil }
                    let t = ok ? (p?.isPlaying == true ? p!.currentTime : wall) : wall
                    if last >= 0, abs(t - last - 0.1) > 0.15 { jumps += 1; print(String(format: "[Sim] 计时跳 %.3f→%.3f 实际 %.3f", last, t, wall)) }
                    last = t
                    return t
                }
            }
        }
    }
}
'''
open(p, "w", encoding="utf8").write(s)

p = "App/YukiTestApp.swift"
s = open(p, encoding="utf8").read()
a = "                core.cool.slowDown()\n"
assert s.count(a) == 1
s = s.replace(a, a + "                YukiVoice.shared.simLoop()\n")
b = 'GodotApp(packFile: "yuki.pck")'
assert s.count(b) == 1
# 模拟器只有 OpenGL，画不动她；SIM_NOPIC=1 时不画图，只跑动作
s = s.replace(b, 'GodotApp(packFile: "yuki.pck", displayDriver: ProcessInfo.processInfo.environment["SIM_NOPIC"] == "1" ? "headless" : "embedded")')
open(p, "w", encoding="utf8").write(s)
