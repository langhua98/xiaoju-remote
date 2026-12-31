import AVFoundation
import UIKit

/// 由纪说话时的实时动作和表情，在手机上现算，和原作一样。
/// 声音喂给核心（yuki_motion，编译时从家里电脑拉来），她那边（Yuki_Godot 的 motion.gd）排队、播放；这里管三件事：喂声音、决定什么时候出声、告诉她声音放到哪了。
/// 边算边来的声音（通话）最多等 0.45 秒就先出声，动作算好了从声音现在的位置接上，声音不再为动作停下（motion.gd 的 VOICE_FIRST）。这一点和原作不一样，原作是一起停一起走。
/// 核心没开、算不动、在后台、或者现在是阿妮时，begin 返回 false，还用原来的口型。
@MainActor
final class YukiMotionCore {
    static let shared = YukiMotionCore()
    weak var face: FaceBridge?
    private(set) var turn: Int32 = 0
    private var began = Date()
    private var heard = 0.0
    private var timer: Timer?
    private var hold: (@MainActor (Bool) -> Void)?
    private var holding = false       // 她那边在等
    private var stopped = false       // 声音真的停着
    private var heldAt = Date()
    private var ticks = 0
    private var started = false
    /// 最多等动作这么久，再不好就先出声：声音一次给齐时动作很快就好，等得起；通话时声音是一点点来的，等齐要多等一秒，就先出声
    private static let patience: TimeInterval = 3
    private static let soon: TimeInterval = 0.45      // 实测：0.3 秒动作平均只跟上 70%，0.45 秒 86%
    private var limit: TimeInterval = YukiMotionCore.patience
    /// 中途最多让声音停着等这么久（原作等 3 秒，这里多留 1 秒）。motion.gd 的 VOICE_FIRST 开着时不会停
    private static let longest: TimeInterval = 4

    private var asleep: Bool { UIApplication.shared.applicationState == .background }
    var on: Bool { turn > 0 }

    /// 把模型读进内存（后台读，不卡画面）。她醒来以后才有地方传东西
    func warmUp() {
        guard !started, let home = face?.home, let models = Bundle.main.url(forResource: "motion_models", withExtension: nil) else { return }
        started = true
        if ym_start(models.path, home.appendingPathComponent("yuki_motion").path, 4) == 0 { print("[Yuki] 实时动作：文件夹建不了") }
    }

    /// 正在读模型的话等一等
    func opened() async {
        warmUp()
        for _ in 0..<150 where ym_state() == 1 { try? await Task.sleep(for: .milliseconds(20)) }
        if ym_state() == -1 { print("[Yuki] 实时动作开不了：\(String(cString: ym_error()))") }
    }

    /// 新的一句话。streaming：声音是边算边来的
    @discardableResult
    func begin(streaming: Bool = false) -> Bool {
        warmUp()
        cancel()
        guard !Store.isAni, !asleep, ym_state() == 2 else { return false }
        turn = ym_begin(); began = Date(); heard = 0; limit = streaming ? Self.soon : Self.patience
        return on
    }

    func feed(_ pcm: [Float], rate: Double) {
        guard on, !pcm.isEmpty else { return }
        pcm.withUnsafeBufferPointer { ym_audio(turn, $0.baseAddress, Int32($0.count), Int32(rate)) }
    }

    /// 声音给完了
    func finish() { if on { ym_finish(turn) } }

    /// 可以出声了
    var ready: Bool { !on || ym_playable(turn) != 0 || Date().timeIntervalSince(began) > limit }

    func untilReady() async {
        while !ready && !Task.isCancelled { try? await Task.sleep(for: .milliseconds(10)) }
    }

    /// 开始出声。now 说声音放到第几秒了，说完返回 nil。hold：下一批动作没算好时声音先停着，算好了接着放——原作的声音、嘴、身体是一起停、一起走的
    func run(_ now: @escaping @MainActor () -> Double?, hold: @escaping @MainActor (Bool) -> Void) {
        timer?.invalidate()
        guard on else { return }
        self.hold = hold; holding = false; stopped = false; ticks = 0
        tick(now)
        timer = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.tick(now) }
        }
    }

    private func tick(_ now: @MainActor () -> Double?) {
        guard on else { return }
        guard let t = now() else { return done() }
        let wait = ym_held(turn) != 0
        if wait != holding { holding = wait; heldAt = Date() }
        let stop = holding && Date().timeIntervalSince(heldAt) < Self.longest
        if stop != stopped { stopped = stop; hold?(stop) }
        ticks += 1
        guard ticks % 2 == 1 else { return }
        heard = max(heard, t - AVAudioSession.sharedInstance().outputLatency)      // 蓝牙耳机会晚一点才响
        if !asleep { ym_clock(turn, Float(heard)) }
    }

    /// 声音放完了：她自己走回待机
    func done() {
        timer?.invalidate(); timer = nil; hold = nil
        turn = 0
    }

    /// 被打断：脸马上平静，身体从现在的姿势走回待机
    func cancel() {
        if on { ym_cancel(turn) }
        done()
    }

    /// 一整段 wav 或 mp3 → 单声道
    static func samples(_ data: Data) -> (pcm: [Float], rate: Double)? {
        let u = FileManager.default.temporaryDirectory.appendingPathComponent("ym_\(UUID().uuidString)." + (data.starts(with: Data("RIFF".utf8)) ? "wav" : "mp3"))
        defer { try? FileManager.default.removeItem(at: u) }
        guard (try? data.write(to: u)) != nil, let f = try? AVAudioFile(forReading: u), f.length > 0,
              let b = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: AVAudioFrameCount(f.length)),
              (try? f.read(into: b)) != nil, let c = b.floatChannelData?[0] else { return nil }
        return (Array(UnsafeBufferPointer(start: c, count: Int(b.frameLength))), f.processingFormat.sampleRate)
    }

    /// 16 位单声道 → 小数
    static func samples16(_ pcm: Data) -> [Float] {
        pcm.withUnsafeBytes { raw in raw.bindMemory(to: Int16.self).map { Float(Int16(littleEndian: $0)) / 32768 } }
    }
}
