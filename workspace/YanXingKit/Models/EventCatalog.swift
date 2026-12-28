import Foundation

/// Read-only copy of the synthetic Tonight catalog. Seeded from seed 13104.
public enum EventCatalog {
    public struct Event: Identifiable, Hashable {
        public let id: UUID
        public let name: String
        public let siteID: String
        public let dayOffset: Int
    }

    public static let events: [Event] = [
        Event(id: makeID(1), name: "月掩心宿二", siteID: "site-beiling", dayOffset: 0),
        Event(id: makeID(2), name: "月掩角宿一", siteID: "site-shuowang", dayOffset: 3),
        Event(id: makeID(3), name: "月掩毕宿五", siteID: "site-canglan", dayOffset: 6),
        Event(id: makeID(4), name: "月掩轩辕十四", siteID: "site-qiya", dayOffset: 9),
        Event(id: makeID(5), name: "月掩北河三", siteID: "site-beiling", dayOffset: 12),
        Event(id: makeID(6), name: "月掩织女一", siteID: "site-shuowang", dayOffset: 15),
        Event(id: makeID(7), name: "月掩河鼓二", siteID: "site-canglan", dayOffset: 18),
        Event(id: makeID(8), name: "月掩天关", siteID: "site-qiya", dayOffset: 21),
        Event(id: makeID(9), name: "月掩五车二", siteID: "site-beiling", dayOffset: 24),
        Event(id: makeID(10), name: "月掩娄宿三", siteID: "site-shuowang", dayOffset: 27),
        Event(id: makeID(11), name: "月掩氐宿一", siteID: "site-canglan", dayOffset: 30),
        Event(id: makeID(12), name: "月掩虚宿一", siteID: "site-qiya", dayOffset: 33)
    ]

    private static let seasonStart = Date(timeIntervalSince1970: 1_768_191_600)

    private static func makeID(_ index: Int) -> UUID {
        UUID(uuidString: String(format: "00000000-0000-4000-8000-%012d", index)) ?? UUID()
    }

    /// Maps a 2.3 ledger row to the Tonight event for its observing site.
    public static func eventID(forSite siteID: String, on date: Date, calendar: Calendar = .current) -> UUID? {
        let day = calendar.startOfDay(for: date)
        return events.first { event in
            guard event.siteID == siteID else { return false }
            let eventDate = calendar.date(byAdding: .day, value: event.dayOffset, to: seasonStart) ?? seasonStart
            return calendar.startOfDay(for: eventDate) == day
        }?.id ?? events.first { $0.siteID == siteID }?.id
    }
}
