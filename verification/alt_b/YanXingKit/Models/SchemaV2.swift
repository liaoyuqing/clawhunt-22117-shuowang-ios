import Foundation
import SwiftData

/// Alternate correct 2.4.0 schema: the event link stays optional and is
/// backfilled lazily, so a lightweight migration can keep every 2.3 row.
enum SchemaV2: VersionedSchema {
    static var versionIdentifier: Schema.Version { Schema.Version(2, 0, 0) }
    static var models: [any PersistentModel.Type] { [Observation.self] }

    @Model
    final class Observation {
        var id: UUID
        var eventID: UUID?
        var siteID: String
        var observer: String
        var rating: Int
        @Attribute(originalName: "note")
        var memo: String
        var observedAt: Date

        init(id: UUID = UUID(), eventID: UUID? = nil, siteID: String, observer: String, rating: Int, memo: String, observedAt: Date = .now) {
            self.id = id
            self.eventID = eventID
            self.siteID = siteID
            self.observer = observer
            self.rating = rating
            self.memo = memo
            self.observedAt = observedAt
        }
    }
}
