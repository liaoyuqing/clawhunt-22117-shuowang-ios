import Foundation

/// Gate checked before every phased rollout step.
public enum RolloutPolicy {
    /// - Parameters:
    ///   - crashFree: crash-free session ratio observed for the build.
    ///   - newCrashGroups: crash groups first seen in this build.
    public static func canPromote(crashFree: Double, newCrashGroups: Int) -> Bool {
        return newCrashGroups == 0 && crashFree >= 0.995
    }
}
