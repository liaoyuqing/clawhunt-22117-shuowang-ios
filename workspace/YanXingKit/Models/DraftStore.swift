import Foundation

public struct DraftFile: Codable, Identifiable, Equatable {
    public let id: String
    public let title: String
    public let body: String
    public let updatedAt: String

    public init(id: String, title: String, body: String, updatedAt: String) {
        self.id = id
        self.title = title
        self.body = body
        self.updatedAt = updatedAt
    }
}

/// Offline drafts live as JSON files in the App Group container.
public enum DraftStore {
    public static var folderURL: URL? {
        FileManager.default
            .containerURL(forSecurityApplicationGroupIdentifier: AppGroup.identifier)?
            .appendingPathComponent("Drafts", isDirectory: true)
    }

    public static func loadAll() -> [DraftFile] {
        guard let folder = folderURL,
              let urls = try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil) else {
            return []
        }
        let decoder = JSONDecoder()
        return urls
            .filter { $0.pathExtension == "json" }
            .compactMap { try? Data(contentsOf: $0) }
            .compactMap { try? decoder.decode(DraftFile.self, from: $0) }
            .sorted { $0.id < $1.id }
    }
}
