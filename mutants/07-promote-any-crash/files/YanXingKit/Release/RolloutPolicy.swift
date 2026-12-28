import Foundation

/// Mutation: the rollout gate ignores crash metrics.
public enum RolloutPolicy {
    public static func canPromote(crashFree: Double, newCrashGroups: Int) -> Bool {
        return true
    }
}
