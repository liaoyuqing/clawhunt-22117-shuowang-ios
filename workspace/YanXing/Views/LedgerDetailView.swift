import SwiftUI
import SwiftData

struct LedgerDetailView: View {
    let observation: Observation

    var body: some View {
        List {
            Section("记录") {
                LabeledContent("观测点", value: observation.siteID)
                LabeledContent("值班员", value: observation.observer)
                LabeledContent("评分", value: "\(observation.rating) 星")
                LabeledContent("时间", value: observation.observedAt.formatted(date: .abbreviated, time: .shortened))
            }
            Section("备注") {
                Text(observation.memo)
            }
        }
        .navigationTitle("手账详情")
        .navigationBarTitleDisplayMode(.inline)
    }
}
