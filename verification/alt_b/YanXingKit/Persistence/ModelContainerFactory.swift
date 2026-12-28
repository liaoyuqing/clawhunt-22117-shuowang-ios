import Foundation
import SwiftData

public enum ContainerBoot {
    case ready(ModelContainer)
    case recovery(String)
}

public enum ModelContainerFactory {
    /// Alternate approach: copy the 2.3 store to a dated backup inside the
    /// App Group container before opening a fresh 2.4 store file. A failed
    /// open never crashes and never removes the original store.
    public static func boot() -> ContainerBoot {
        if let containerURL = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: AppGroup.identifier) {
            backupStoreIfNeeded(in: containerURL)
        }
        let configuration = ModelConfiguration("YanXingLedgerV2", groupContainer: .identifier(AppGroup.identifier))
        do {
            let container = try ModelContainer(
                for: SchemaV2.self,
                migrationPlan: MigrationPlan.self,
                configurations: [configuration]
            )
            return .ready(container)
        } catch {
            return .recovery("手账仓库暂时无法打开，2.3 原始仓库与备份都保留在设备上。")
        }
    }

    private static func backupStoreIfNeeded(in containerURL: URL) {
        let source = containerURL.appendingPathComponent("YanXing.store")
        let backup = containerURL.appendingPathComponent("YanXing.store.backup-2.3")
        guard FileManager.default.fileExists(atPath: source.path),
              !FileManager.default.fileExists(atPath: backup.path) else { return }
        try? FileManager.default.copyItem(at: source, to: backup)
    }
}
