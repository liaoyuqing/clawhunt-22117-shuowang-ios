import WidgetKit
import SwiftUI
import SwiftData

struct TonightEntry: TimelineEntry {
    let date: Date
    let eventName: String
    let ledgerCount: Int
}

struct TonightProvider: TimelineProvider {
    func placeholder(in context: Context) -> TonightEntry {
        TonightEntry(date: .now, eventName: "月掩心宿二", ledgerCount: 0)
    }

    func getSnapshot(in context: Context, completion: @escaping (TonightEntry) -> Void) {
        completion(loadEntry())
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<TonightEntry>) -> Void) {
        let entry = loadEntry()
        let next = Date(timeIntervalSinceNow: 3600)
        completion(Timeline(entries: [entry], policy: .after(next)))
    }

    private func loadEntry() -> TonightEntry {
        var count = 0
        do {
            let configuration = ModelConfiguration("YanXing", groupContainer: .identifier(AppGroup.identifier))
            let container = try ModelContainer(
                for: SchemaV2.self,
                migrationPlan: MigrationPlan.self,
                configurations: [configuration]
            )
            let context = ModelContext(container)
            count = try context.fetchCount(FetchDescriptor<SchemaV2.Observation>())
        } catch {
            count = 0
        }
        let eventName = EventCatalog.events.first?.name ?? "今夜无掩星"
        return TonightEntry(date: .now, eventName: eventName, ledgerCount: count)
    }
}

struct TonightWidgetView: View {
    let entry: TonightEntry

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("今夜天象")
                .font(.caption)
                .foregroundStyle(.secondary)
            Text(entry.eventName)
                .font(.headline)
            Text("手账 \(entry.ledgerCount) 条")
                .font(.caption2)
                .foregroundStyle(.secondary)
        }
        .containerBackground(.fill.tertiary, for: .widget)
    }
}

@main
struct YanXingWidgetBundle: WidgetBundle {
    var body: some Widget {
        TonightWidget()
    }
}

struct TonightWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "TonightWidget", provider: TonightProvider()) { entry in
            TonightWidgetView(entry: entry)
        }
        .configurationDisplayName("今夜天象")
        .description("显示下一场掩星与手账条数。")
        .supportedFamilies([.systemSmall, .systemMedium])
    }
}
