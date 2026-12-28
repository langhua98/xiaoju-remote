import SwiftUI
import SwiftGodotKit

/// 打开就是 Yuki。素材包 yuki.pck 在编译时从云盘拉进来，不在仓库里。
@main
struct YukiTestApp: App {
    @State private var app = GodotApp(packFile: "yuki.pck")

    var body: some Scene {
        WindowGroup {
            GodotAppView()
                .environment(\.godotApp, app)
                .ignoresSafeArea()
                .statusBarHidden()
                .persistentSystemOverlays(.hidden)
                .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
        }
    }
}
