import SwiftUI

/// 她的日记和记忆
struct YukiDiary: View {
    @ObservedObject var memory: YukiMemory
    let forget: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var part = 0
    @State private var draft = ""
    @State private var sure = false

    init(memory: YukiMemory, forget: @escaping () -> Void) {
        self.memory = memory
        self.forget = forget
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("", selection: $part) { Text("日记").tag(0); Text("记忆").tag(1) }.pickerStyle(.segmented).padding()
                if part == 0 { diary } else { facts }
            }
            .navigationTitle("\(Store.herName) 的本子").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("好") { save(); dismiss() } } }
            .onAppear { draft = memory.facts; if memory.fresh >= 3 { memory.write() } }
            .onChange(of: memory.facts) { draft = memory.facts }
            .onChange(of: part) { save() }
            .onDisappear { save() }
            .alert("没写成", isPresented: Binding(get: { !memory.problem.isEmpty }, set: { if !$0 { memory.problem = "" } })) {
                Button("好") { memory.problem = "" }
            } message: { Text(memory.problem) }
        }
    }

    private func save() { if draft != memory.facts { memory.facts = draft } }

    private var diary: some View {
        List {
            if memory.writing {
                HStack { ProgressView(); Text("正在写今天的日记……").foregroundColor(.secondary) }
            } else if memory.fresh > 0 {
                Button("写今天的日记") { memory.write() }
            }
            if memory.pages.isEmpty && !memory.writing { Text("还没有日记。今天和她多聊几句，她就会写。").foregroundColor(.secondary) }
            ForEach(memory.pages.reversed()) { p in
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text(p.at.formatted(.dateTime.locale(Locale(identifier: "zh_CN")).month().day().weekday())).font(.headline)
                        Spacer()
                        ShareLink(item: p.text) { Image(systemName: "square.and.arrow.up") }.buttonStyle(.borderless)
                    }
                    Text(p.text).font(.body)
                }.padding(.vertical, 4)
            }
        }
    }

    private var facts: some View {
        Form {
            Section {
                TextEditor(text: $draft).frame(minHeight: 220)
            } header: { Text("她记得关于你的事") } footer: { Text("聊着聊着她会自己记，一行一件。你可以直接改，下次聊天就按新的来。只存在这台手机上。") }
            Section { Button("全部忘掉", role: .destructive) { sure = true } }
        }
        .confirmationDialog("记忆、日记和聊天记录都会删掉，找不回来。", isPresented: $sure, titleVisibility: .visible) {
            Button("全部忘掉", role: .destructive) { memory.erase(); draft = ""; forget() }
            Button("取消", role: .cancel) {}
        }
    }
}
