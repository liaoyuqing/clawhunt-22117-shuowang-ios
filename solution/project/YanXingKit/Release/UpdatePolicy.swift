import Foundation

public struct UpdateCandidate: Equatable {
    public let version: String
    public let build: Int
    public let expiresAt: Date

    public init(version: String, build: Int, expiresAt: Date) {
        self.version = version
        self.build = build
        self.expiresAt = expiresAt
    }

    public func isExpired(at now: Date) -> Bool {
        return expiresAt <= now
    }
}

public enum UpdatePolicy {
    /// Prompt only for a strictly higher build whose release has not expired.
    public static func shouldPrompt(candidateBuild: Int, currentBuild: Int, candidateExpired: Bool) -> Bool {
        return candidateBuild > currentBuild && !candidateExpired
    }
}
