import AVFoundation
import UIKit

/// 由纪说话时的实时动作和表情，在手机上现算，和原作一样。
/// 声音喂给核心（yuki_motion，编译时从家里电脑拉来），她那边（Yuki_Godot 的 motion.gd）排队、播放；这里管三件事：喂声音、等第一批动作好了再出声、告诉她声音放到哪了。
/// 核心没开、算不动、在后台、或者现在是阿妮时，begin 返回 false，还用原来的口型。
@MainActor
final class YukiMotionCore {
    static let shared = YukiMotionCore()
    weak var face: FaceBridge?
    private(set) var turn: Int32 = 0
    private var began = Date()
    private var heard = 0.0
    private var timer: Timer?
    private var started = false
    /// 最多等动作这么久，再不好就先出声
    private static let patience: TimeInterval = 3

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

    /// 新的一句话
    @discardableResult
    func begin() -> Bool {
        warmUp()
        cancel()
        guard !Store.isAni, !asleep, ym_state() == 2 else { return false }
        turn = ym_begin(); began = Date(); heard = 0
        return on
    }

    func feed(_ pcm: [Float], rate: Double) {
        guard on, !pcm.isEmpty else { return }
        pcm.withUnsafeBufferPointer { ym_audio(turn, $0.baseAddress, Int32($0.count), Int32(rate)) }
    }

    /// 声音给完了
    func finish() { if on { ym_finish(turn) } }

    /// 可以出声了
    var ready: Bool { !on || ym_playable(turn) != 0 || Date().timeIntervalSince(began) > Self.patience }

    func untilReady() async {
        while !ready && !Task.isCancelled { try? await Task.sleep(for: .milliseconds(10)) }
    }

    /// 开始出声。now 说声音放到第几秒了，说完返回 nil
    func run(_ now: @escaping @MainActor () -> Double?) {
        timer?.invalidate()
        guard on else { return }
        tick(now)
        timer = Timer.scheduledTimer(withTimeInterval: 0.1, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.tick(now) }
        }
    }

    private func tick(_ now: @MainActor () -> Double?) {
        guard on else { return }
        guard let t = now() else { return done() }
        heard = max(heard, t - AVAudioSession.sharedInstance().outputLatency)      // 蓝牙耳机会晚一点才响
        if !asleep { ym_clock(turn, Float(heard)) }
    }

    /// 声音放完了：她自己走回待机
    func done() {
        timer?.invalidate(); timer = nil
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
