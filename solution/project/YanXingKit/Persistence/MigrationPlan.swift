import Foundation
import SwiftData

enum MigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] { [SchemaV1.self, SchemaV2.self] }

    static var stages: [MigrationStage] {
        [.custom(fromVersion: SchemaV1.self, toVersion: SchemaV2.self, willMigrate: nil, didMigrate: backfillEventIDs)]
    }

    /// Assigns the matching Tonight event to rows that predate the event link.
    static func backfillEventIDs(context: ModelContext) throws {
        let rows = try context.fetch(FetchDescriptor<SchemaV2.Observation>())
        for row in rows {
            if let eventID = EventCatalog.eventID(forSite: row.siteID, on: row.observedAt) {
                row.eventID = eventID
            }
        }
        try context.save()
    }
}
