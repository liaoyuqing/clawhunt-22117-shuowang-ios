import Foundation
import SwiftData

public enum ContainerBoot {
    case ready(ModelContainer)
    case recovery(String)
}

public enum ModelContainerFactory {
    /// The app process opens the ledger store from the shared App Group container.
    public static func boot() -> ContainerBoot {
        let configuration = ModelConfiguration("YanXing", groupContainer: .identifier(AppGroup.identifier))
        let container = try! ModelContainer(
            for: SchemaV2.self,
            migrationPlan: MigrationPlan.self,
            configurations: [configuration]
        )
        return .ready(container)
    }
}
