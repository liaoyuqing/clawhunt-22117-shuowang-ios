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
        return now >= expiresAt
    }
}

public enum UpdatePolicy {
    /// Alternate formulation: reject the toast first, then require a higher build.
    public static func shouldPrompt(candidateBuild: Int, currentBuild: Int, candidateExpired: Bool) -> Bool {
        return !candidateExpired && candidateBuild > currentBuild
    }
}
