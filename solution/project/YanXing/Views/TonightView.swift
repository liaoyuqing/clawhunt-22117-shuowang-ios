import SwiftUI
import SwiftData

struct TonightView: View {
    @Query private var observations: [Observation]

    private var upcoming: [EventCatalog.Event] {
        Array(EventCatalog.events.prefix(3))
    }

    var body: some View {
        NavigationStack {
            List {
                Section("今夜天象") {
                    ForEach(upcoming) { event in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(event.name)
                                .font(.headline)
                            Text("观测点：\(event.siteID)")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                    }
                }
                Section("手账") {
                    LabeledContent("已归档", value: "\(observations.count) 条")
                }
            }
            .navigationTitle("今夜天象")
        }
    }
}
