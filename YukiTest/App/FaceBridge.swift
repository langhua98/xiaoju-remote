import Foundation
import UIKit

/// 把消息交给 Godot 里的 Yuki：往她的 yuki_in 文件夹放 json，她按文件名顺序读完就删（见 Yuki_Godot 的 link.gd）。
/// 名字和 send 的用法与 Vania 的 FaceBridge 一样，所以 Talk、LiveTalk 不用改。
@MainActor
final class FaceBridge: ObservableObject {
    /// 她已经醒了，可以收消息
    @Published private(set) var isReady = false
    private var inbox: URL?
    /// 她自己的文件夹
    var home: URL? { inbox?.deletingLastPathComponent() }
    private var pending: [[String: Any]] = []
    private var count = 0
    private var search: Timer?
    private let started = Date()

    init() {
        search = Timer.scheduledTimer(withTimeInterval: 0.3, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.find() }
        }
    }

    /// 她每秒写一次 yuki_out.json。找到这次启动后写的那个，旁边就是收消息的文件夹
    private func find() {
        guard inbox == nil else { return }
        let fm = FileManager.default
        for place in [FileManager.SearchPathDirectory.documentDirectory, .applicationSupportDirectory, .libraryDirectory] {
            guard let root = fm.urls(for: place, in: .userDomainMask).first else { continue }
            var found = [root.appendingPathComponent("yuki_out.json")]
            if let e = fm.enumerator(at: root, includingPropertiesForKeys: nil) {
                for case let u as URL in e where u.lastPathComponent == "yuki_out.json" { found.append(u) }
            }
            for u in found {
                guard let when = try? fm.attributesOfItem(atPath: u.path)[.modificationDate] as? Date, when > started else { continue }
                inbox = u.deletingLastPathComponent().appendingPathComponent("yuki_in")
                search?.invalidate()
                search = nil
                isReady = true
                let waiting = pending
                pending.removeAll()
                for m in waiting { send(m) }
                return
            }
        }
    }

    /// 在后台时她不动，口型和歌声不用传，免得攒一大堆
    private var asleep: Bool { UIApplication.shared.applicationState == .background }

    func send(_ msg: [String: Any]) {
        if asleep, msg["mouth_level"] != nil, msg["state"] == nil { return }
        guard let inbox = inbox else {
            pending.append(msg)
            if pending.count > 40 { pending.removeFirst() }
            return
        }
        guard let data = try? JSONSerialization.data(withJSONObject: msg) else { return }
        count += 1
        let name = String(format: "%09d", count)
        let tmp = inbox.appendingPathComponent(name + ".tmp")
        // 先写成 .tmp 再改名，免得她读到只写了一半的
        guard (try? data.write(to: tmp)) != nil else { return }
        try? FileManager.default.moveItem(at: tmp, to: inbox.appendingPathComponent(name + ".json"))
    }

    /// 一小段声音（16 位单声道），她用来数拍子
    func sendSound(_ data: Data, rate: Double, mic: Bool) {
        guard let inbox = inbox, !asleep else { return }
        let name = String(format: "s%09d.pcm", count + 1)
        guard (try? data.write(to: inbox.appendingPathComponent(name))) != nil else { return }
        send(["type": "music", "source": "pcm", "path": name, "rate": rate, "mic": mic])
    }
}
