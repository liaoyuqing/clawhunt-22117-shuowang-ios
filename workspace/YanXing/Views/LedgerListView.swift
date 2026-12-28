import SwiftUI
import SwiftData

struct LedgerListView: View {
    @Query(sort: \Observation.observedAt, order: .reverse) private var observations: [Observation]
    @State private var searchText = ""

    private var filtered: [Observation] {
        guard !searchText.isEmpty else { return observations }
        return observations.filter {
            $0.memo.localizedCaseInsensitiveContains(searchText) || $0.siteID.localizedCaseInsensitiveContains(searchText)
        }
    }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    ForEach(filtered) { observation in
                        NavigationLink {
                            LedgerDetailView(observation: observation)
                        } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(observation.memo)
                                    .font(.body)
                                    .lineLimit(2)
                                Text("\(observation.siteID) · \(observation.observer) · \(observation.rating) 星")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                            }
                        }
                    }
                } header: {
                    Text("共 \(filtered.count) 条手账")
                }
            }
            .searchable(text: $searchText, prompt: "搜索手账或观测点")
            .navigationTitle("观星手账")
        }
    }
}
