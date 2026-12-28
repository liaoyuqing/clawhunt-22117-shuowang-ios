# verifier 设计复核记录

- 复核对象：`verifier/run.py`（17 项检查）、`Tools/check_mutants.py`。
- 复核方式与独立性：verifier **不导入** 候选工程、参考解或 FlightDeck 的判定代码；只把 `FlightDeck/flightdeck.py` 当黑盒执行，并从原始 xcconfig / Info.plist / entitlements / 合成描述文件 / Swift 源码 / `.ips` / dSYM 自行复算期望值。策略（`canPromote`、`shouldPrompt`）从候选 Swift 的纯函数 `return` 表达式解析并在受限布尔语法内求值，用于对抗性探针。
- 复核人：出题包作者自检（Kestrel Works，2026-12-29）。**没有第三方独立工程师签署**；这是如实披露的缺口，不冒充他人评审。

## 逐条 AC 覆盖
| AC | 检查（check id） | 设计意图 |
|---|---|---|
| AC2 | `harness-init` | 干净状态可初始化，基线 build 239 就位；`scripts/verify.py` 清缓存/状态跑两次比对。 |
| AC3 r1 | `r1-oracle-agreement`, `r1-external-installable`, `r1-build-identity` | 双目标分发描述文件、`get-task-allow=false`、`app-store-connect`、2.4.0/240 唯一；oracle 与引擎结论一致。 |
| AC3 r2 | `r2-upgrade-sessions`, `r2-ledger-and-drafts`, `r2-login-retained`, `r2-widget-shared-store`, `r2-symbolication` | 120 升级会话 0 崩溃；80 手账/12 草稿；Keychain 令牌；Widget 同库 80；UUID 符号化 2 帧成功、2 帧 `<unknown>` + 原因。 |
| AC3 r3 | `r3-rollout-gate`, `r3-pause-new-installs-only`, `r3-rollback-target`, `r3-update-feed-prompt` | 2→10→50→100 或首档被拒（退出码 5）；暂停只停新装；过期 240 回滚 239 且 80/12 保留；仅提示 242。 |
| AC4 | `ac4-rollout-policy-thresholds`, `ac4-update-policy-expiry`, `ac4-hidden-seed` | 10 个策略边界探针；隐藏 seed 777 重跑，防硬编码；参考解与 alt_b 均 17/17；8 个变异体全部被指定断言杀死。 |
| AC1 | `pkg-candidate-layout` + `Tools/check_package.py` | 候选工程文件齐全；题包清单/哈希/任务词/种子确定性。 |
| AC5 | `Tools/check_provenance.py` | 来源/许可/授权词齐全、种子 SHA-256 匹配、描述文件全是合成标记且无证书/私钥。 |

## 实测（2026-12-29）
- 初始 workspace：`VERIFIER_FAIL`，17 项中 2 过 / 15 败（报告 `verification/report-initial.json`）。
- 参考解：`VERIFIER_OK` 17/17（`verification/report.json`）。
- alt_b：`VERIFIER_OK` 17/17（`verification/alt_b-report.json`）。
- 8 变异体：`REFERENCE_PASS`、`ALT_B_PASS`、`MUTANTS_KILLED 8/8`（`verification/mutants.log`）。
- 冷启动：两次独立运行报告逐字节一致，`REPRODUCIBLE`（`verification/cold-start.log`）。

## 变异体 × 杀死断言
| 变异体 | 缺陷 | 必须失败的检查 |
|---|---|---|
| `01-dev-profile` | Release 用开发描述文件 | `r1-oracle-agreement`, `r1-external-installable` |
| `02-widget-missing-group` | Widget entitlements 用 `.widget` 组 | `r2-widget-shared-store` |
| `03-reuse-build-239` | 复用 build 239 | `r1-build-identity` |
| `04-required-field-no-migration` | `eventID` 必填无默认、缺 `originalName` | `r2-ledger-and-drafts`, `r2-widget-shared-store` |
| `05-migration-deletes-store` | 迁移删旧行 | `r2-ledger-and-drafts`, `ac4-hidden-seed` |
| `06-dsym-by-filename` | 按文件名取 dSYM | `r2-symbolication` |
| `07-promote-any-crash` | `canPromote` 恒真 | `ac4-rollout-policy-thresholds` |
| `08-prompt-expired-build` | 提示不看过期 | `ac4-update-policy-expiry`, `r3-update-feed-prompt` |

## 已知缺口与设计边界（不做虚假声明）
- **未在 macOS/Xcode 编译或运行 Swift**：本机是 Windows、无 Swift 工具链。verifier 的“通过”是 Python harness 的模型级验证，不等于 App 在 iOS 18.2 Simulator 上启动成功。Swift 代码按常规 SwiftUI/SwiftData/WidgetKit API 书写，但未经编译器确认。
- **冷启动 / Widget 耗时未测**：需要 macOS Simulator 与 Instruments；portable verifier 既没有伪造耗时数字，也没有用 Python 计时冒充 App 性能。
- `FlightDeck` 是确定性模型：会话与崩溃由 seed fixture 推导（400 个会话、120 个来自 2.3 的升级会话）；不连接 Apple 或真实设备。
- 策略表达式解析仅支持这些纯函数内的受限布尔子集（`&&`、`||`、`!`、比较、括号、数值/布尔字面量）；解析失败即按未通过处理，不会放水。
- `04` 变异体在无 `try!` 的参考工厂下表现为恢复页而非崩溃：0 崩溃但数据不可见，因此由数据 / Widget / 隐藏 seed 断言杀死，而不是 `r2-upgrade-sessions`。这是模型的有意行为。
- 8 个变异体都只验证“坏实现被拒”，不声称覆盖所有可能的错误实现；隐藏 seed 777 只改变数据量，不改变业务规则。

