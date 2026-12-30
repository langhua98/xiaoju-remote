import SwiftUI
import UIKit

/// 省电降温：画面限在每秒 30 帧（原作默认也是 30）；手机自己报告很烫时，再把画面画粗一点，凉了恢复。
@MainActor
final class YukiCool: ObservableObject {
    private weak var face: FaceBridge?
    private weak var link: CADisplayLink?
    private var tries = 0

    init(face: FaceBridge) {
        self.face = face
        NotificationCenter.default.addObserver(forName: ProcessInfo.thermalStateDidChangeNotification, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in self?.heat() }
        }
        heat()
    }

    /// 画面的节拍器在引擎外壳里、没有公开，只能从界面里找到它。刚打开时还没有，每半秒找一次，最多找一分钟
    func slowDown() {
        guard link == nil else { return }
        for case let scene as UIWindowScene in UIApplication.shared.connectedScenes {
            for window in scene.windows {
                if let l = Self.find(in: window) {
                    l.preferredFrameRateRange = CAFrameRateRange(minimum: 30, maximum: 30, preferred: 30)
                    link = l
                    print("[Yuki] 画面限在 30 帧")
                    return
                }
            }
        }
        tries += 1
        guard tries < 120 else { print("[Yuki] 没找到画面节拍器，帧数没限住"); return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [weak self] in self?.slowDown() }
    }

    private static func find(in view: UIView) -> CADisplayLink? {
        if String(describing: type(of: view)).contains("GodotAppView") {
            for child in Mirror(reflecting: view).children where child.label == "displayLink" {
                // 属性是可选的，先拆开一层
                let m = Mirror(reflecting: child.value)
                let v: Any = m.displayStyle == .optional ? (m.children.first?.value as Any) : child.value
                if let l = v as? CADisplayLink { return l }
            }
        }
        for s in view.subviews { if let l = find(in: s) { return l } }
        return nil
    }

    private func heat() {
        let scale: Double
        switch ProcessInfo.processInfo.thermalState {
        case .serious: scale = 0.75
        case .critical: scale = 0.6
        default: scale = 1
        }
        face?.send(["type": "heat", "scale": scale])
    }
}
