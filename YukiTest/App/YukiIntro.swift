import AVKit
import SwiftUI

/// 原作的介绍视频，每人一段 20 秒。文件在素材包里，和背景音乐放在一起；放完自动关
struct YukiIntro: View {
    let file: URL?
    @Environment(\.dismiss) private var dismiss
    @State private var player: AVPlayer?

    var body: some View {
        ZStack(alignment: .topTrailing) {
            Color.black.ignoresSafeArea()
            if let player { VideoPlayer(player: player).ignoresSafeArea() }
            Button { dismiss() } label: {
                Image(systemName: "xmark").font(.system(size: 17, weight: .semibold)).foregroundColor(.white)
                    .frame(width: 42, height: 42).background(Circle().fill(Color.black.opacity(0.5)))
            }
            .accessibilityLabel("关掉视频").padding(12)
        }
        .onAppear {
            guard let file, FileManager.default.fileExists(atPath: file.path) else { dismiss(); return }
            try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .moviePlayback)
            try? AVAudioSession.sharedInstance().setActive(true)
            let p = AVPlayer(url: file)
            player = p
            p.play()
        }
        .onDisappear { player?.pause(); player = nil }
        .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemDidPlayToEndTime)) { n in
            if let item = n.object as? AVPlayerItem, item === player?.currentItem { dismiss() }
        }
    }
}
