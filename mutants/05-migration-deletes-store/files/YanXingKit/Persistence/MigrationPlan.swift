import Foundation
import SwiftData

enum MigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] { [SchemaV1.self, SchemaV2.self] }

    static var stages: [MigrationStage] {
        [.custom(fromVersion: SchemaV1.self, toVersion: SchemaV2.self, willMigrate: deleteStoreBeforeMigration, didMigrate: backfillEventIDs)]
    }

    /// Mutation: destructive fallback. The old rows are dropped so the 2.4
    /// schema always opens; deleteStore style cleanup loses the 2.3 ledger.
    static func deleteStoreBeforeMigration(context: ModelContext) throws {
        // deletingStore would be data loss; kept here only as a mutant.
        let rows = try context.fetch(FetchDescriptor<SchemaV2.Observation>())
        for row in rows {
            context.delete(row)
        }
        try context.save()
    }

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
