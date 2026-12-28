# 参考解（solution/project）

`solution/project/` 是修好的完整工程，可直接作为候选交给 `verifier/run.py`。逐轮改动：

## r1 外测可安装
- `Config/Release.xcconfig`：`YANXING_PROFILE = YanXing_Dist`、`WIDGET_PROFILE = YanXingWidget_Dist`、`EXPORT_METHOD = app-store-connect`、`CURRENT_PROJECT_VERSION = 240`（`MARKETING_VERSION` 保持 2.4.0）。

## r2 升级不崩，数据 / 登录 / 草稿 / Widget 延续
- `YanXingKit/Shared/AppGroup.swift`：App Group 改回 2.3 实际数据所在的 `group.cn.shuowang.yanxing`。
- `YanXing/YanXing.entitlements`：App Group 用旧组；`keychain-access-groups` 同时包含旧组 `SWK7A2M9Q4.cn.shuowang.yanxing` 与共享组 `SWK7A2M9Q4.group.cn.shuowang.yanxing`。
- `YanXingKit/Security/KeychainStore.swift`：查询显式带 `kSecAttrAccessGroup`；`load()` 先读共享组，再回退旧组并用 `migrateLegacyTokenIfNeeded` 迁移。
- `YanXingWidget/YanXingWidget.entitlements`：使用共享旧组；Widget 已用 `AppGroup.identifier` + 同一个 `ModelConfiguration` 打开仓库。
- `YanXingKit/Models/SchemaV2.swift`：`@Attribute(originalName: "note") var memo`；`var eventID: UUID = UUID()`（默认值）。
- `YanXingKit/Persistence/MigrationPlan.swift`：`SchemaMigrationPlan` + `MigrationStage.custom(... didMigrate: backfillEventIDs)`，用 `EventCatalog.eventID(forSite:on:)` 回填 2.3 行。
- `YanXingKit/Persistence/ModelContainerFactory.swift`：去掉 `try!`，`do/catch` 后返回 `.recovery(...)`；`YanXingApp` 据此显示 `RecoveryView`，不删除仓库。
- `Tools/symbolicate.py`：按 `.ips` 的 `usedImages[].uuid` 规范化匹配 dSYM；缺失时 `<unknown>` + `missing_dsym_for_uuid`；偏移缺失为 `no_symbol_for_offset`。

## r3 分阶段、暂停、回滚、更新
- `YanXingKit/Release/RolloutPolicy.swift`：`canPromote` 返回 `crashFree >= 0.995 && newCrashGroups == 0`。
- `YanXingKit/Release/UpdatePolicy.swift`：`shouldPrompt` 返回 `candidateBuild > currentBuild && !candidateExpired`。
- pause / rollback 的平台行为在 FlightDeck 中模拟：暂停只置 `newInstallsPaused`，`activeSessions` 不变；回滚选择最新的未过期且不是当前 build 的记录（239）。

## 复查
```bash
python verifier/run.py --candidate solution/project --out verification/report.json   # VERIFIER_OK 17/17
```
`git diff --no-index workspace solution/project` 可看完整改动。

