import Foundation
import SwiftData

/// Schema shipped with YanXing 2.3.0 (build 239).
enum SchemaV1: VersionedSchema {
    static var versionIdentifier: Schema.Version { Schema.Version(1, 0, 0) }
    static var models: [any PersistentModel.Type] { [Observation.self] }

    @Model
    final class Observation {
        var id: UUID
        var siteID: String
        var observer: String
        var rating: Int
        var note: String
        var observedAt: Date

        init(id: UUID = UUID(), siteID: String, observer: String, rating: Int, note: String, observedAt: Date = .now) {
            self.id = id
            self.siteID = siteID
            self.observer = observer
            self.rating = rating
            self.note = note
            self.observedAt = observedAt
        }
    }
}
