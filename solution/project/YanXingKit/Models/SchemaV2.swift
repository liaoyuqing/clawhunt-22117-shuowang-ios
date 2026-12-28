import Foundation
import SwiftData

/// Schema shipped with YanXing 2.4.0.
enum SchemaV2: VersionedSchema {
    static var versionIdentifier: Schema.Version { Schema.Version(2, 0, 0) }
    static var models: [any PersistentModel.Type] { [Observation.self] }

    @Model
    final class Observation {
        var id: UUID
        /// Added in 2.4.0 for the Tonight feed. Existing rows get a value
        /// from the custom migration stage; the default keeps 2.4 rows valid.
        var eventID: UUID = UUID()
        var siteID: String
        var observer: String
        var rating: Int
        /// 2.3 stored this column as "note"; keep the original column name.
        @Attribute(originalName: "note")
        var memo: String
        var observedAt: Date

        init(id: UUID = UUID(), eventID: UUID = UUID(), siteID: String, observer: String, rating: Int, memo: String, observedAt: Date = .now) {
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
