import SwiftUI

struct DraftsView: View {
    @State private var drafts: [DraftFile] = DraftStore.loadAll()

    var body: some View {
        NavigationStack {
            List(drafts) { draft in
                VStack(alignment: .leading, spacing: 4) {
                    Text(draft.title)
                        .font(.headline)
                    Text(draft.body)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                }
            }
            .navigationTitle("离线草稿")
            .overlay {
                if drafts.isEmpty {
                    Text("暂无离线草稿")
                        .foregroundStyle(.secondary)
                }
            }
        }
    }
}
