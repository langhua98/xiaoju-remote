import AVFoundation
import UIKit

/// 原作的背景音乐：跟着节日衣服走；阿妮穿默认装时在设置里挑。文件在素材包里，Yuki 醒来时放到自己的文件夹。
/// 每 0.3 秒看一眼现在该不该放、该多大声：听歌时停，通话和说话时压低，听你说话时不出声
@MainActor
final class YukiBgm: ObservableObject {
    static let shared = YukiBgm()
    @Published var on: Bool { didSet { UserDefaults.standard.set(on, forKey: "yuki.bgm.on") } }
    @Published var volume: Double { didSet { UserDefaults.standard.set(volume, forKey: "yuki.bgm.volume") } }
    @Published var aniSong: String { didSet { UserDefaults.standard.set(aniSong, forKey: "yuki.bgm.ani") } }
    private weak var core: YukiCore?
    private var player: AVAudioPlayer?
    private var song = ""
    private var level: Float = 0
    private var timer: Timer?

    private init() {
        let d = UserDefaults.standard
        on = d.object(forKey: "yuki.bgm.on") as? Bool ?? true
        volume = d.object(forKey: "yuki.bgm.volume") as? Double ?? 0.5
        aniSong = d.string(forKey: "yuki.bgm.ani") ?? "christmas"
    }

    func start(_ c: YukiCore) {
        core = c
        timer = Timer.scheduledTimer(withTimeInterval: 0.3, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.look() }
        }
    }

    /// 现在该放哪首；不该放就是空的
    private func wanted(_ c: YukiCore) -> String {
        guard on, volume > 0.01, !c.showIntro, !YukiVoice.shared.playing, c.music.mode == .off, UIApplication.shared.applicationState == .active else { return "" }
        if c.store.outfit.hasPrefix("ani_") { return "bgm_" + c.store.outfit }
        if Store.isAni { return aniSong.isEmpty ? "" : "bgm_ani_" + aniSong }
        return ["halloween", "christmas"].contains(c.store.outfit) ? "bgm_yuki_" + c.store.outfit : ""
    }

    private func look() {
        guard let c = core else { return }
        let want = wanted(c)
        guard !want.isEmpty else {
            player?.stop()
            player = nil
            song = ""
            return
        }
        let calling = c.talk.live.phase != .off, busy = calling || c.talk.phase != .idle
        if want != song || player == nil {
            player?.stop()
            player = nil
            song = ""
            guard let u = c.face.home?.appendingPathComponent("yuki_voice/" + want + ".mp3"), let p = try? AVAudioPlayer(contentsOf: u) else { return }
            p.numberOfLoops = -1
            p.volume = 0
            level = 0
            player = p
            song = want
        }
        guard let p = player else { return }
        if !p.isPlaying {
            guard !busy else { return }        // 说话的声音设置别去动，等说完再放
            let session = AVAudioSession.sharedInstance()
            guard !session.secondaryAudioShouldBeSilencedHint else { return }      // 别的 App 正在放歌
            try? session.setCategory(.ambient, mode: .default)       // 手机侧边开了静音就不响
            try? session.setActive(true)
            p.play()
        }
        var to = Float(volume)
        if c.talk.phase == .listening { to = 0 } else if busy { to *= 0.12 }
        if to != level { level = to; p.setVolume(to, fadeDuration: 0.4) }
    }
}
