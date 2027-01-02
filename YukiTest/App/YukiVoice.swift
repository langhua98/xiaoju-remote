import AVFoundation

/// 原作里仅有的两句原声：第一次见面打招呼、第一次听到你说话。各只放一次。都是 Yuki 的，阿妮没有。
/// 还有选角色画面里那句 Hello lo，每次打开、换回她时放。
/// 声音文件在素材包里，Yuki 醒来时放到自己的文件夹，这里来取
@MainActor
final class YukiVoice {
    static let shared = YukiVoice()
    weak var face: FaceBridge?
    private var player: AVAudioPlayer?
    private var waiting = false
    private let saved = UserDefaults.standard

    /// 第一次取返回文件，之后都是 nil
    private func once(_ key: String, _ file: String) -> URL? {
        guard !Store.isAni, !saved.bool(forKey: "yuki.voice." + key), let u = face?.home?.appendingPathComponent("yuki_voice/" + file),
              FileManager.default.fileExists(atPath: u.path) else { return nil }
        saved.set(true, forKey: "yuki.voice." + key)
        return u
    }

    /// 放一句，她同时对口型。返回多少秒
    private func play(_ u: URL, quiet: Bool = false) -> TimeInterval {
        let session = AVAudioSession.sharedInstance()
        if quiet { try? session.setCategory(.ambient, mode: .default) } else { try? session.setCategory(.playback, mode: .default, options: .mixWithOthers) }     // quiet：手机静音时不响
        try? session.setActive(true)
        guard let p = try? AVAudioPlayer(contentsOf: u) else { return 0 }
        player = p
        waiting = true
        Task { @MainActor in
            let core = YukiMotionCore.shared
            await core.opened()
            guard player === p else { return }
            if let d = try? Data(contentsOf: u), let s = YukiMotionCore.samples(d), core.begin() {
                let mine = core.turn
                core.feed(s.pcm, rate: s.rate); core.finish()
                await core.untilReady()
                waiting = false
                guard player === p, core.turn == mine else { return }
                p.play()
                core.run({ p.isPlaying || (self.player === p && self.waiting) ? p.currentTime : nil }, hold: { wait in
                    guard self.player === p else { return }
                    if wait {
                        guard p.isPlaying else { return }
                        self.waiting = true          // 停着等动作，不算说完
                        p.pause()
                        Task { @MainActor in         // 中途换别人说话了，就不会再有人叫它接着放
                            try? await Task.sleep(for: .seconds(4.5))
                            if self.player === p, self.waiting, core.turn != mine { self.waiting = false }
                        }
                    } else if self.waiting {
                        self.waiting = false
                        p.play()
                    }
                })
            } else {
                waiting = false
                p.play()
                face?.send(["type": "say", "path": u.path, "mute": true])
            }
        }
        return p.duration + 1      // 多 1 秒是等动作算好
    }

    var playing: Bool { waiting || player?.isPlaying == true }

    /// 要打电话了：排着还没出声的那句不说了；已经在说的让她说完
    func hush() {
        guard waiting, let p = player, !p.isPlaying, p.currentTime == 0 else { return }
        player = nil
        waiting = false
        YukiMotionCore.shared.cancel()
    }

    /// 第一次见面说 Hi, I'm Yuki，以后都是 Hello lo
    func hello() {
        if let u = once("hello", "hello.wav") { _ = play(u); return }
        guard !Store.isAni, let u = face?.home?.appendingPathComponent("yuki_voice/greet.wav"), FileManager.default.fileExists(atPath: u.path) else { return }
        _ = play(u, quiet: true)
    }

    /// 一问一答时：放完再去想怎么回答
    func niceToHear() -> TimeInterval {
        guard let u = once("nice", "nice.wav") else { return 0 }
        return play(u)
    }

    /// 实时语音时：接在她第一句回答的前面
    func niceForLive() -> Data? {
        once("nice", "nice_24k.pcm").flatMap { try? Data(contentsOf: $0) }
    }
}
