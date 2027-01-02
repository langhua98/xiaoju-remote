import AVFoundation
import Foundation

/// 听歌：放小橘音乐的歌、放手机里的一首歌，或者用麦克风听外面的歌。声音每 0.25 秒切一段交给 Yuki 数拍子，她跟着跳。
@MainActor
final class MusicBox: ObservableObject {
    enum Mode: Equatable { case off, song(String), tune(String), mic }
    @Published private(set) var mode: Mode = .off
    @Published var problem = ""

    private let face: FaceBridge
    private var engine: AVAudioEngine?
    private var node: AVAudioPlayerNode?
    private var tapped: AVAudioNode?
    private var round = 0
    private var tune: TunePlayer?
    /// 歌停了，不管是谁停的
    var onStop: (() -> Void)?

    init(face: FaceBridge) {
        self.face = face
        // 来电话、闹钟响：系统已经把声音停了，这里跟着收掉，别还显示在放。网上的歌播放器自己会变成暂停，不用管
        NotificationCenter.default.addObserver(forName: AVAudioSession.interruptionNotification, object: nil, queue: .main) { [weak self] note in
            let began = (note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt) == AVAudioSession.InterruptionType.began.rawValue
            Task { @MainActor in
                guard began, let self = self, self.engine != nil else { return }
                self.stop()
            }
        }
    }

    func play(_ picked: URL) {
        stop()
        let open = picked.startAccessingSecurityScopedResource()
        defer { if open { picked.stopAccessingSecurityScopedResource() } }
        // 复制一份再放：选文件的权限只在这一下有效
        let copy = FileManager.default.temporaryDirectory.appendingPathComponent("song." + picked.pathExtension)
        do {
            try? FileManager.default.removeItem(at: copy)
            try FileManager.default.copyItem(at: picked, to: copy)
            let file = try AVAudioFile(forReading: copy)
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playback, mode: .default)
            try session.setActive(true)
            let e = AVAudioEngine()
            let n = AVAudioPlayerNode()
            e.attach(n)
            e.connect(n, to: e.mainMixerNode, format: file.processingFormat)
            tap(n, format: file.processingFormat, mic: false)
            e.prepare()
            try e.start()
            engine = e
            node = n
            mode = .song(picked.deletingPathExtension().lastPathComponent)
            loop(file, round)
            n.play()
        } catch {
            stop()
            problem = "这首歌放不了：\(error.localizedDescription)"
        }
    }

    private func loop(_ file: AVAudioFile, _ mine: Int) {
        guard mine == round, let n = node else { return }
        n.scheduleFile(file, at: nil, completionCallbackType: .dataPlayedBack) { [weak self] _ in
            Task { @MainActor in self?.loop(file, mine) }
        }
    }

    /// 边下边放网上的一首歌（小橘音乐）
    func stream(_ url: URL, type: String?, name: String, onEvent: @escaping (TunePlayer.Event) -> Void) {
        end()       // 不经过 onStop：这是换歌，不是停
        let mine = round
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.playback, mode: .default)
        try? session.setActive(true)
        mode = .tune(name)
        tune = TunePlayer(url: url, type: type, onSound: { [weak self] data, rate in
            Task { @MainActor in
                guard let self = self, mine == self.round, !self.tunePaused else { return }
                self.face.sendSound(data, rate: rate, mic: false)
            }
        }, onEvent: { [weak self] event in
            guard let self = self, mine == self.round else { return }
            if case .playing = event { self.tunePaused = false } else if !self.tunePaused { self.tunePaused = true; self.hush(mine) }
            onEvent(event)
        })
    }

    private var tunePaused = true

    /// 暂停或卡住时接着送静音：她会停下，但拍子还记着，接着放马上就能跳。半分钟还没接着放才算停
    private func hush(_ mine: Int) {
        Task {
            let rate = 22050.0, still = Data(count: Int(rate / 4) * 2)
            for _ in 0..<120 {
                guard mine == round, tunePaused else { return }
                face.sendSound(still, rate: rate, mic: false)
                try? await Task.sleep(for: .seconds(0.25))
            }
            if mine == round, tunePaused { face.send(["type": "music", "source": "stop"]) }
        }
    }

    func pauseTune() { tune?.pause() }
    func resumeTune() { tune?.resume() }

    func listen() {
        stop()
        let mine = round
        AVAudioApplication.requestRecordPermission { ok in
            Task { @MainActor in
                guard mine == self.round else { return }
                guard ok else { self.problem = "请先在系统设置里允许 Yuki 用麦克风。"; return }
                self.openMic()
            }
        }
    }

    private func openMic() {
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, mode: .measurement, options: [.defaultToSpeaker, .mixWithOthers])
            try session.setActive(true)
            let e = AVAudioEngine()
            let format = e.inputNode.outputFormat(forBus: 0)
            guard format.sampleRate > 0, format.channelCount > 0 else { throw NSError(domain: "Yuki", code: 1, userInfo: [NSLocalizedDescriptionKey: "没有声音输入"]) }
            tap(e.inputNode, format: format, mic: true)
            e.prepare()
            try e.start()
            engine = e
            mode = .mic
        } catch {
            stop()
            problem = "麦克风打不开：\(error.localizedDescription)"
        }
    }

    private func tap(_ n: AVAudioNode, format: AVAudioFormat, mic: Bool) {
        let cut = SoundCutter(rate: format.sampleRate) { [weak self] data in
            Task { @MainActor in
                guard let self = self, self.mode != .off else { return }
                self.face.sendSound(data, rate: format.sampleRate, mic: mic)
            }
        }
        n.installTap(onBus: 0, bufferSize: 4096, format: format) { buffer, _ in cut.add(buffer) }
        tapped = n
    }

    func stop() { end(); onStop?() }

    private func end() {
        round += 1
        let hadTune = tune != nil
        tune?.close()
        tune = nil
        tunePaused = true
        guard engine != nil || tapped != nil || hadTune else { mode = .off; return }
        tapped?.removeTap(onBus: 0)
        tapped = nil
        node?.stop()
        node = nil
        engine?.stop()
        engine = nil
        mode = .off
        face.send(["type": "music", "source": "stop"])
    }
}

/// 把声音并成单声道、16 位，攒够 0.25 秒交出去一次。只在录音线程上用
final class SoundCutter {
    private let want: Int
    private let out: (Data) -> Void
    private var data = Data()

    init(rate: Double, out: @escaping (Data) -> Void) {
        want = Int(rate / 4) * 2
        self.out = out
    }

    func add(_ b: AVAudioPCMBuffer) {
        guard let ch = b.floatChannelData else { return }
        let n = Int(b.frameLength), c = Int(b.format.channelCount), step = b.stride
        for i in 0..<n {
            var v: Float = 0
            for k in 0..<c { v += ch[k][i * step] }
            var s = Int16(max(-1, min(1, v / Float(c))) * 32767).littleEndian
            withUnsafeBytes(of: &s) { data.append(contentsOf: $0) }
        }
        if data.count >= want {
            out(data)
            data = Data()
        }
    }
}
