#!/usr/bin/env python3
"""只在模拟器测试里用：给编译机上临时那份代码加自动测试，要在 shared.py 前面跑。手机版的代码不受影响。
她的文件夹里出现这些文件就做一件事（做完删掉）：
  sim_listen 进入“听你说”；sim_talk.wav 直接喂给实时动作说一遍；sim_stop 打断；
  sim_live.wav 走实时通话那条路放（不连网）；sim_slow.wav 也走通话，中间假装断网一下。"""
p = "App/YukiVoice.swift"
s = open(p, encoding="utf8").read()
s += '''
extension YukiVoice {
    /// 模拟器测试：每 0.2 秒看一眼有没有要做的
    func simLoop(_ live: LiveTalk) {
        setvbuf(stdout, nil, _IOLBF, 0)
        Task { @MainActor in
            let fm = FileManager.default
            while true {
                try? await Task.sleep(for: .milliseconds(200))
                guard let f = face, let home = f.home else { continue }
                func took(_ n: String) -> Data? {
                    let u = home.appendingPathComponent(n)
                    guard fm.fileExists(atPath: u.path) else { return nil }
                    let d = (try? Data(contentsOf: u)) ?? Data()
                    try? fm.removeItem(at: u)
                    return d
                }
                @MainActor func say(_ state: String) { f.send(["type": "robot_state", "state": state]) }
                if took("sim_listen") != nil { print("[Sim] 听你说"); say("listening") }
                if took("sim_stop") != nil { print("[Sim] 打断"); YukiMotionCore.shared.cancel(); say("listening") }
                if let d = took("sim_live.wav") { await YukiMotionCore.shared.opened(); live.simCall(d, slow: false) }
                if let d = took("sim_slow.wav") { await YukiMotionCore.shared.opened(); live.simCall(d, slow: true) }
                guard let d = took("sim_talk.wav") else { continue }
                let core = YukiMotionCore.shared
                await core.opened()
                print("[Sim] 模型状态 \\(ym_state()) \\(String(cString: ym_error()))")
                guard let s = YukiMotionCore.samples(d), core.begin() else { print("[Sim] 开不了口"); continue }
                say("speaking")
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
                    if wall >= long { print("[Sim] 说完，计时乱跳 \\(jumps) 次"); say("listening"); return nil }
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

# 实时通话：写在同一个文件里才碰得到它自己的计时
p = "../App/Live.swift"
s = open(p, encoding="utf8").read()
s += '''
extension LiveTalk {
    /// 模拟器测试：把一段 24 kHz 声音当成她的回答，一小段一小段送进来，再拿它报的时间和播放器真正放到的地方比
    func simCall(_ wav: Data, slow: Bool) {
        Task { @MainActor in
            let name = slow ? "通话断网" : "通话"
            if engine == nil {
                do { try startAudio() } catch {
                    print("[Live] 带回声消除打不开：\\(error.localizedDescription)")
                    stopAudio(); voiceProcessing = false
                    do { try startAudio() } catch { print("[Live] 声音打不开：\\(error.localizedDescription)"); return }
                }
            }
            guard let at = wav.range(of: Data("data".utf8)), let e = engine else { return }
            print("[Live] \\(name)：引擎在跑 \\(e.isRunning)，回声消除 \\(voiceProcessing)")
            phase = .listening
            face.send(["type": "robot_state", "state": "listening"])
            try? await Task.sleep(for: .seconds(3))
            let pcm = Data(wav[(at.upperBound + 4)...]), step = 9600      // 0.2 秒一段
            let long = Double(pcm.count) / 48000
            let watch = Task { @MainActor in
                var base: Double?, worst = 0.0, last = -1.0, jumps = 0, n = 0, blind = 0, quiet = 0.0
                while !Task.isCancelled {
                    try? await Task.sleep(for: .milliseconds(50))
                    guard phase == .speaking, playStarted, let p = player else { continue }
                    let told = min(heardSec + Date().timeIntervalSince(heardAt), buffered)
                    if last >= 0, heardSec - last > 0.3 { jumps += 1; print(String(format: "[Live] 计时跳 %.3f→%.3f", last, heardSec)) }
                    last = heardSec
                    guard let r = p.lastRenderTime, let q = p.playerTime(forNodeTime: r) else { blind += 1; continue }
                    let real = Double(q.sampleTime) / q.sampleRate
                    if base == nil { base = real - told }
                    quiet = max(quiet, real - base! - buffered)      // 没声音可放、播放器空转的时间不算
                    let off = told - (real - base! - quiet); n += 1
                    if abs(off) > abs(worst) { worst = off }
                }
                print(String(format: "[Live] %@ 结束：声音 %.2f 秒，比了 %d 次（看不到 %d 次），计时最多差 %.3f 秒，跳 %d 次，中途断声 %.2f 秒", name, long, n, blind, worst, jumps, quiet))
            }
            var i = 0, k = 0
            while i < pcm.count {
                play(pcm.subdata(in: i..<min(i + step, pcm.count))); i += step; k += 1
                try? await Task.sleep(for: .milliseconds(slow && k == 8 ? 6000 : slow && k < 8 ? 190 : 60))
            }
            turnComplete()
            for _ in 0..<600 where phase == .speaking { try? await Task.sleep(for: .milliseconds(50)) }
            watch.cancel()
        }
    }
}
'''
open(p, "w", encoding="utf8").write(s)

p = "App/YukiTestApp.swift"
s = open(p, encoding="utf8").read()
a = "                core.cool.slowDown()\n"
assert s.count(a) == 1
s = s.replace(a, a + "                YukiVoice.shared.simLoop(core.talk.live)\n")
b = 'GodotApp(packFile: "yuki.pck")'
assert s.count(b) == 1
# 模拟器只有 OpenGL，画不动她；SIM_NOPIC=1 时不画图，只跑动作
s = s.replace(b, 'GodotApp(packFile: "yuki.pck", displayDriver: ProcessInfo.processInfo.environment["SIM_NOPIC"] == "1" ? "headless" : "embedded")')
open(p, "w", encoding="utf8").write(s)
