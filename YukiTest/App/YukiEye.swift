import AVFoundation
import CoreImage
import ReplayKit
import SwiftUI

/// 实时语音时给她看的摄像头：打开时发一张，之后你开口说话时再发，最多 15 秒一张（和原作一样）。不保存。
final class YukiEye: NSObject, ObservableObject, AVCaptureVideoDataOutputSampleBufferDelegate {
    @Published private(set) var on = false
    @Published private(set) var front = true
    @Published var problem = ""
    var onPicture: ((Data) -> Void)?
    let session = AVCaptureSession()

    private let output = AVCaptureVideoDataOutput()
    private let queue = DispatchQueue(label: "yuki.eye")
    private let ci = CIContext()
    private var last = Date.distantPast      // 这两个只在 queue 上用
    private var want: Date?                  // 到这个时间就发一张

    func toggle() { on ? stop() : start() }

    func start() {
        AVCaptureDevice.requestAccess(for: .video) { ok in
            DispatchQueue.main.async {
                guard ok else { self.problem = "请先在系统设置里允许 Yuki 用相机。"; return }
                self.on = true
                self.open(front: self.front)
            }
        }
    }

    func stop() {
        guard on else { return }
        on = false
        queue.async { self.session.stopRunning() }
    }

    func flip() { front.toggle(); if on { open(front: front) } }

    /// 你开口说话了：离上一张够 15 秒就再发一张
    func heard() {
        queue.async {
            guard self.session.isRunning, self.want == nil, Date().timeIntervalSince(self.last) >= 15 else { return }
            self.want = Date()
        }
    }

    private func open(front: Bool) {
        queue.async {
            let s = self.session
            s.beginConfiguration()
            s.automaticallyConfiguresApplicationAudioSession = false     // 声音归实时语音管，摄像头别动它
            s.sessionPreset = .vga640x480
            s.inputs.forEach(s.removeInput)
            guard let cam = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: front ? .front : .back),
                  let input = try? AVCaptureDeviceInput(device: cam), s.canAddInput(input) else {
                s.commitConfiguration()
                DispatchQueue.main.async { self.on = false; self.problem = "摄像头打不开。" }
                return
            }
            s.addInput(input)
            if s.outputs.isEmpty, s.canAddOutput(self.output) {
                self.output.alwaysDiscardsLateVideoFrames = true
                self.output.setSampleBufferDelegate(self, queue: self.queue)
                s.addOutput(self.output)
            }
            if let c = self.output.connection(with: .video), c.isVideoRotationAngleSupported(90) { c.videoRotationAngle = 90 }
            s.commitConfiguration()
            if !s.isRunning { s.startRunning() }
            self.want = Date().addingTimeInterval(0.7)      // 刚打开的头几张是黑的，等它亮起来
        }
    }

    func captureOutput(_ output: AVCaptureOutput, didOutput buffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        guard let at = want, Date() >= at, let px = CMSampleBufferGetImageBuffer(buffer) else { return }
        last = Date(); want = nil
        guard let jpeg = ci.jpegRepresentation(of: CIImage(cvPixelBuffer: px), colorSpace: CGColorSpaceCreateDeviceRGB(), options: [:]) else { return }
        DispatchQueue.main.async { if self.on { self.onPicture?(jpeg) } }
    }
}

/// 右上角的小画面
struct EyeView: UIViewRepresentable {
    let session: AVCaptureSession
    final class V: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
    }
    func makeUIView(context: Context) -> V {
        let v = V()
        if let l = v.layer as? AVCaptureVideoPreviewLayer { l.session = session; l.videoGravity = .resizeAspectFill }
        return v
    }
    func updateUIView(_ v: V, context: Context) {}
}

/// 录下画面和她的声音，停了以后用系统自带的页面剪辑、保存、分享
@MainActor
final class YukiRecorder: NSObject, ObservableObject, RPPreviewViewControllerDelegate {
    @Published private(set) var on = false
    @Published var problem = ""

    func toggle() {
        let r = RPScreenRecorder.shared()
        if on {
            on = false
            r.stopRecording { page, error in
                Task { @MainActor in
                    if let e = error { self.problem = "录像没存下来：\(e.localizedDescription)"; return }
                    guard let page = page else { return }
                    page.previewControllerDelegate = self
                    page.modalPresentationStyle = .fullScreen
                    Self.top?.present(page, animated: true)
                }
            }
        } else {
            guard r.isAvailable else { problem = "现在录不了。"; return }
            r.isMicrophoneEnabled = false        // 麦克风留给实时语音，不抢
            r.startRecording { error in
                Task { @MainActor in
                    if let e = error { self.problem = "没开始录：\(e.localizedDescription)" } else { self.on = true }
                }
            }
        }
    }

    private static var top: UIViewController? {
        let w = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow }.first
        var c = w?.rootViewController
        while let p = c?.presentedViewController { c = p }
        return c
    }

    nonisolated func previewControllerDidFinish(_ page: RPPreviewViewController) {
        Task { @MainActor in page.dismiss(animated: true) }
    }
}
