import Foundation

/// Mutation: the update prompt ignores candidate expiry.
public enum UpdatePolicy {
    public static func shouldPrompt(candidateBuild: Int, currentBuild: Int, candidateExpired: Bool) -> Bool {
        return candidateBuild > currentBuild
    }
}
