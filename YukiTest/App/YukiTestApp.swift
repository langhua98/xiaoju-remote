import SwiftUI
import SwiftGodotKit

/// 打开就是 Yuki。素材包 yuki.pck 在编译时从云盘拉进来，不在仓库里。
@main
struct YukiTestApp: App {
    @State private var app = GodotApp(packFile: "yuki.pck")
    @StateObject private var core = YukiCore()

    var body: some SwiftUI.Scene {
        WindowGroup {
            ZStack {
                GodotAppView()
                    .environment(\.godotApp, app)
                    .ignoresSafeArea()
                YukiOverlay(core: core)
            }
            .statusBarHidden()
            .persistentSystemOverlays(.hidden)
            .onAppear {
                UIApplication.shared.isIdleTimerDisabled = true
                core.cool.slowDown()
            }
        }
    }
}
