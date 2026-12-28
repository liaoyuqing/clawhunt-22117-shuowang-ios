import Foundation
import Security

public struct StoredSession: Codable, Equatable {
    public let token: String
    public let account: String

    public init(token: String, account: String) {
        self.token = token
        self.account = account
    }
}

public enum KeychainStore {
    public static let service = "cn.shuowang.yanxing.session"
    /// 2.3 stored the duty session in the app's own access group.
    public static let legacyAccessGroup = "SWK7A2M9Q4.cn.shuowang.yanxing"
    /// 2.4 app and Widget share the session through the App Group access group.
    public static let sharedAccessGroup = "SWK7A2M9Q4.group.cn.shuowang.yanxing"

    private static func baseQuery(accessGroup: String) -> [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccessGroup as String: accessGroup
        ]
    }

    @discardableResult
    public static func save(_ session: StoredSession, accessGroup: String = sharedAccessGroup) -> Bool {
        guard let data = try? JSONEncoder().encode(session) else { return false }
        var query = baseQuery(accessGroup: accessGroup)
        query[kSecValueData as String] = data
        query[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemDelete(baseQuery(accessGroup: accessGroup) as CFDictionary)
        return SecItemAdd(query as CFDictionary, nil) == errSecSuccess
    }

    private static func load(accessGroup: String) -> StoredSession? {
        var query = baseQuery(accessGroup: accessGroup)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: AnyObject?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        guard status == errSecSuccess, let data = result as? Data else { return nil }
        return try? JSONDecoder().decode(StoredSession.self, from: data)
    }

    /// Reads the shared copy first, then falls back to the 2.3 item and migrates it.
    public static func load() -> StoredSession? {
        if let shared = load(accessGroup: sharedAccessGroup) {
            return shared
        }
        guard let legacy = load(accessGroup: legacyAccessGroup) else { return nil }
        _ = save(legacy, accessGroup: sharedAccessGroup)
        return legacy
    }

    /// Copies the 2.3 duty token into the shared access group exactly once.
    @discardableResult
    public static func migrateLegacyTokenIfNeeded() -> Bool {
        guard let legacy = load(accessGroup: legacyAccessGroup) else { return false }
        if load(accessGroup: sharedAccessGroup) != nil { return true }
        return save(legacy, accessGroup: sharedAccessGroup)
    }
}
