import Foundation
import SwiftData

public enum ContainerBoot {
    case ready(ModelContainer)
    case recovery(String)
}

public enum ModelContainerFactory {
    /// The app process opens the ledger store from the shared App Group container.
    /// A failed upgrade never crashes and never deletes the store: the UI shows
    /// a recovery screen so the 2.3 data stays on disk for a later retry.
    public static func boot() -> ContainerBoot {
        let configuration = ModelConfiguration("YanXing", groupContainer: .identifier(AppGroup.identifier))
        do {
            let container = try ModelContainer(
                for: SchemaV2.self,
                migrationPlan: MigrationPlan.self,
                configurations: [configuration]
            )
            return .ready(container)
        } catch {
            return .recovery("手账仓库升级未完成，2.3 数据保持不变。请重启 App 后重试。")
        }
    }
}
