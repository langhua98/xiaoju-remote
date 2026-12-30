import AVFoundation
import MediaToolbox

/// 边下边放网上的一首歌，同时把声音抄一份出来给她数拍子。
@MainActor
final class TunePlayer {
    enum Event { case playing, waiting, paused, ended, failed(String) }

    private let player = AVPlayer()
    private let onEvent: (Event) -> Void
    private let relay: TuneRelay
    private var watches: [NSKeyValueObservation] = []
    private var notes: [NSObjectProtocol] = []
    private var closed = false

    /// type：文件真正的格式。歌库里有些 flac 标成了 mp3，照标的放会放不出来
    init(url: URL, type: String?, onSound: @escaping @Sendable (Data, Double) -> Void, onEvent: @escaping (Event) -> Void) {
        self.onEvent = onEvent
        relay = TuneRelay(out: onSound)
        let asset = AVURLAsset(url: url, options: type.map { [AVURLAssetOverrideMIMETypeKey: $0] })
        Task { await self.open(asset) }
    }

    var seconds: Double { let t = player.currentTime().seconds; return t.isFinite ? t : 0 }

    private func open(_ asset: AVURLAsset) async {
        do {
            guard let track = try await asset.loadTracks(withMediaType: .audio).first else { throw Self.oops("这个文件里没有声音") }
            guard !closed else { return }
            let item = AVPlayerItem(asset: asset)
            guard let tap = relay.makeTap() else { throw Self.oops("取不到这首歌的声音") }
            let p = AVMutableAudioMixInputParameters(track: track)
            p.audioTapProcessor = tap
            let mix = AVMutableAudioMix()
            mix.inputParameters = [p]
            item.audioMix = mix
            watch(item)
            player.replaceCurrentItem(with: item)
            player.play()
        } catch {
            if !closed { onEvent(.failed(error.localizedDescription)) }
        }
    }

    private func watch(_ item: AVPlayerItem) {
        watches = [
            player.observe(\.timeControlStatus) { [weak self] _, _ in
                Task { @MainActor in self?.tell() }
            },
            item.observe(\.status) { [weak self] _, _ in
                Task { @MainActor in
                    guard let self = self, !self.closed, item.status == .failed else { return }
                    self.onEvent(.failed(item.error?.localizedDescription ?? "放不了"))
                }
            },
        ]
        let center = NotificationCenter.default
        notes = [
            center.addObserver(forName: .AVPlayerItemDidPlayToEndTime, object: item, queue: .main) { [weak self] _ in
                Task { @MainActor in if let self = self, !self.closed { self.onEvent(.ended) } }
            },
            center.addObserver(forName: .AVPlayerItemFailedToPlayToEndTime, object: item, queue: .main) { [weak self] _ in
                Task { @MainActor in if let self = self, !self.closed { self.onEvent(.failed("网断了，没放完")) } }
            },
        ]
    }

    private func tell() {
        guard !closed else { return }
        switch player.timeControlStatus {
        case .playing: onEvent(.playing)
        case .waitingToPlayAtSpecifiedRate: onEvent(.waiting)
        default: onEvent(.paused)
        }
    }

    func pause() { player.pause() }
    func resume() { player.play() }

    func close() {
        closed = true
        watches.removeAll()
        notes.forEach { NotificationCenter.default.removeObserver($0) }
        notes.removeAll()
        player.pause()
        player.replaceCurrentItem(with: nil)
    }

    private static func oops(_ s: String) -> NSError { NSError(domain: "Yuki", code: 2, userInfo: [NSLocalizedDescriptionKey: s]) }
}

/// 从播放器里抄声音。除了 makeTap，都在播放器自己的线程上跑
private final class TuneRelay: @unchecked Sendable {
    private let out: @Sendable (Data, Double) -> Void
    private var cut: SoundCutter?
    private var format: AVAudioFormat?

    init(out: @escaping @Sendable (Data, Double) -> Void) { self.out = out }

    func makeTap() -> MTAudioProcessingTap? {
        var calls = MTAudioProcessingTapCallbacks(
            version: kMTAudioProcessingTapCallbacksVersion_0,
            clientInfo: Unmanaged.passRetained(self).toOpaque(),        // finalize 里放掉
            init: { _, info, storage in storage.pointee = info },
            finalize: { tap in Unmanaged<TuneRelay>.fromOpaque(MTAudioProcessingTapGetStorage(tap)).release() },
            prepare: { tap, _, format in
                Unmanaged<TuneRelay>.fromOpaque(MTAudioProcessingTapGetStorage(tap)).takeUnretainedValue().begin(format.pointee)
            },
            unprepare: nil,
            process: { tap, frames, _, list, framesOut, flagsOut in
                guard MTAudioProcessingTapGetSourceAudio(tap, frames, list, flagsOut, nil, framesOut) == noErr else { return }
                Unmanaged<TuneRelay>.fromOpaque(MTAudioProcessingTapGetStorage(tap)).takeUnretainedValue().add(list, framesOut.pointee)
            })
        let tap = Self.made { MTAudioProcessingTapCreate(kCFAllocatorDefault, &calls, kMTAudioProcessingTapCreationFlag_PostEffects, $0) }
        if tap == nil { Unmanaged.passUnretained(self).release() }
        return tap.map { Self.plain($0) }
    }

    /// 新旧 SDK 交回来的类型不一样（有的包着 Unmanaged），两种都接得住
    private static func made<T>(_ make: (UnsafeMutablePointer<T?>) -> OSStatus) -> T? {
        var t: T?
        return make(&t) == noErr ? t : nil
    }
    private static func plain(_ t: MTAudioProcessingTap) -> MTAudioProcessingTap { t }
    private static func plain(_ t: Unmanaged<MTAudioProcessingTap>) -> MTAudioProcessingTap { t.takeRetainedValue() }

    private func begin(_ d: AudioStreamBasicDescription) {
        var d = d
        guard let f = AVAudioFormat(streamDescription: &d), f.commonFormat == .pcmFormatFloat32, f.sampleRate > 0 else { format = nil; cut = nil; return }
        format = f
        cut = SoundCutter(rate: f.sampleRate) { [out] in out($0, f.sampleRate) }
    }

    private func add(_ list: UnsafeMutablePointer<AudioBufferList>, _ frames: CMItemCount) {
        guard frames > 0, let f = format, let b = AVAudioPCMBuffer(pcmFormat: f, bufferListNoCopy: list) else { return }
        b.frameLength = min(AVAudioFrameCount(frames), b.frameCapacity)
        cut?.add(b)
    }
}
