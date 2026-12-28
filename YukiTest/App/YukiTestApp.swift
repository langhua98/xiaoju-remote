import SwiftUI
import SwiftGodotKit
import UniformTypeIdentifiers

@main
struct YukiTestApp: App {
    var body: some Scene { WindowGroup { RootView() } }
}

/// 素材包放在 App 的「文稿」里，文件名固定。
enum Pack {
    static let name = "yuki.pck"
    static let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    static var file: URL { folder.appendingPathComponent(name) }

    static var sizeText: String? {
        guard let n = try? FileManager.default.attributesOfItem(atPath: file.path)[.size] as? Int64 else { return nil }
        return ByteCountFormatter.string(fromByteCount: n, countStyle: .file)
    }

    /// 先看文件头是不是 Godot 素材包，再替换旧的。
    static func install(from src: URL) throws {
        let h = try FileHandle(forReadingFrom: src)
        defer { try? h.close() }
        guard try h.read(upToCount: 4) == Data("GDPC".utf8) else { throw PackError("这不是 Yuki 素材包") }
        let tmp = folder.appendingPathComponent("yuki.tmp")
        try? FileManager.default.removeItem(at: tmp)
        try FileManager.default.copyItem(at: src, to: tmp)
        if FileManager.default.fileExists(atPath: file.path) {
            _ = try FileManager.default.replaceItemAt(file, withItemAt: tmp)
        } else {
            try FileManager.default.moveItem(at: tmp, to: file)
        }
    }
}

struct PackError: LocalizedError {
    let message: String
    init(_ m: String) { message = m }
    var errorDescription: String? { message }
}

struct RootView: View {
    @State private var app: GodotApp?

    var body: some View {
        if let app {
            GodotAppView()
                .environment(\.godotApp, app)
                .ignoresSafeArea()
                .statusBarHidden()
                .persistentSystemOverlays(.hidden)
                .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
        } else {
            SetupView { app = GodotApp(packFile: Pack.name, godotPackPath: Pack.folder.path) }
        }
    }
}

struct SetupView: View {
    let start: () -> Void
    @AppStorage("base") private var base = "https://node.tail823dbd.ts.net"
    @AppStorage("path") private var path = "/小橘推送/Yuki测试/yuki.pck"
    @State private var token = ""          // 只在这次下载时用，不保存
    @State private var size = Pack.sizeText
    @State private var note = ""
    @State private var working = false
    @State private var picking = false

    var body: some View {
        NavigationStack {
            Form {
                Section("素材包") {
                    Text(size.map { "手机里已有（\($0)）" } ?? "手机里还没有")
                    Button("开始", action: start).disabled(size == nil || working).bold()
                }
                Section("从云盘下载") {
                    TextField("云盘地址", text: $base).textInputAutocapitalization(.never).autocorrectionDisabled()
                    TextField("路径", text: $path).autocorrectionDisabled()
                    SecureField("令牌 xa_…（不会保存）", text: $token)
                    Button(working ? "下载中…" : "下载") { Task { await download() } }.disabled(working || token.isEmpty)
                }
                Section("或者从「文件」里选") {
                    Button("选择 yuki.pck") { picking = true }.disabled(working)
                }
                if !note.isEmpty { Text(note).foregroundStyle(.secondary) }
            }
            .navigationTitle("Yuki 测试")
            .fileImporter(isPresented: $picking, allowedContentTypes: [.data]) { r in
                do {
                    let u = try r.get()
                    let ok = u.startAccessingSecurityScopedResource()
                    defer { if ok { u.stopAccessingSecurityScopedResource() } }
                    try Pack.install(from: u)
                    done()
                } catch { note = error.localizedDescription }
            }
        }
    }

    private func done() {
        size = Pack.sizeText
        note = "素材包已放好"
    }

    private func get(_ url: String, _ query: [URLQueryItem]) throws -> URLRequest {
        guard var c = URLComponents(string: base + url) else { throw PackError("云盘地址不对") }
        c.queryItems = query.isEmpty ? nil : query
        guard let u = c.url, u.scheme == "https" else { throw PackError("云盘地址要以 https:// 开头") }
        var r = URLRequest(url: u)
        r.setValue("Bearer \(token.trimmingCharacters(in: .whitespacesAndNewlines))", forHTTPHeaderField: "Authorization")
        r.timeoutInterval = 300
        return r
    }

    private func check(_ r: URLResponse) throws {
        let code = (r as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(code) else { throw PackError("云盘返回 \(code)") }
    }

    private func download() async {
        working = true
        defer { working = false }
        do {
            struct Item: Decodable { let id: String; let name: String }
            struct Listing: Decodable { let children: [Item]? }
            let dir = (path as NSString).deletingLastPathComponent, name = (path as NSString).lastPathComponent
            let (data, r1) = try await URLSession.shared.data(for: get("/api/agent/v1/items", [.init(name: "path", value: dir), .init(name: "limit", value: "1000")]))
            try check(r1)
            guard let it = try JSONDecoder().decode(Listing.self, from: data).children?.first(where: { $0.name == name }) else { throw PackError("云盘里没找到 \(path)") }
            let (tmp, r2) = try await URLSession.shared.download(for: get("/api/agent/v1/items/\(it.id)/content", []))
            try check(r2)
            try Pack.install(from: tmp)
            done()
        } catch { note = error.localizedDescription }
    }
}
