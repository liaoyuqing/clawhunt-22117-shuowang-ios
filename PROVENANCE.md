# 来源与授权说明 · shuowang-ios（pid 22117 / seed 13104）

## 作者
出题包、初始工程、参考解、alt_b、变异体、FlightDeck 与 verifier 均由 **Kestrel Works 交付团队（AI agent 协作，有人工复核）** 于 2026-12 为本题原创制作。
verifier 的设计自查见 `verifier/REVIEW.md`（作者自检；第三方独立评审人未签署，此点如实披露）。

## 来源
- 题面、虚构业务「朔望天文馆」、SwiftUI 工程 `YanXing` / `YanXingWidget` / `YanXingKit`、本地发布模拟器 `FlightDeck`、8 个变异体与 2 个正确实现（参考解、alt_b）全部原创，未复制任何真实项目代码。
- 观测点、天象、值班员、手账、草稿、测试账户（`@shuowang.example`）与令牌由 `Tools/gen_seed.py --seed 13104` 合成，全为虚构；无真实生产数据、客户名称、个人信息或有效凭证。
- `FlightDeck/profiles/*.mobileprovision` 是合成的 XML plist 测试夹具（内含 `FlightDeckSynthetic = true`、`DeveloperCertificates` 为空），不是真实 Apple 描述文件、证书或私钥，不可用于真机签名。
- dSYM 夹具与 `.ips`（`SYN-22117-0001`）为合成的符号映射 JSON，不含任何真实用户的崩溃报告。
- 依赖仅系统框架（SwiftUI、SwiftData、WidgetKit、Security）与 Python 3 标准库；不重分发第三方素材、SDK 或字体。

## 许可与授权
- 代码、脚本、夹具与文档：**MIT License**（见 `LICENSE`）。
- 题面文本（`brief/task.md`、`README.md` 等说明性文字）：**CC BY 4.0**。
- 作者明确授权：用于 **AI 模型训练**、评测与基准测试，允许 **改写**、**加工**、**再分发** 与商用；署名 Kestrel Works 即可。

## 数据与哈希（SHA-256）
- `FlightDeck/fixtures/seed-13104.json`：f5f80b5ddb8956b819ed3a6c846866c39cab2ea3a5c75ec289c5a79d1b156131（由 `python Tools/gen_seed.py --seed 13104` 确定性生成；`Tools/check_package.py` 每次重算比对）。
- 全部核心文件的 SHA-256 见 `MANIFEST.json`（`verification/` 下的运行日志由脚本再生成，不进入清单）。

## 改动记录
- 初始工程保留的故障：开发描述文件与 development 导出、复用 build 239；App/Widget 代码与 entitlements 使用 `.shared` / `.widget` 组；Keychain 缺共享组与迁移；
  `SchemaV2` 的 `eventID` 非可选无默认、`note → memo` 未标 `originalName`；`try! ModelContainer`；符号脚本按文件名取 dSYM；`RolloutPolicy` 恒为 true；`UpdatePolicy` 不看过期。
- 参考解（`solution/project`）：Distribution 描述文件 + `app-store-connect` + build 240；统一旧组 `group.cn.shuowang.yanxing`；Keychain 加组迁移旧令牌；
  `@Attribute(originalName: "note")`、`eventID` 默认值 + `MigrationStage.custom` 回填；`do/catch` 进恢复页；UUID 匹配 dSYM；两项策略修正。
- alt_b（`verification/alt_b`）：可选 `eventID` + 轻量迁移；迁移前备份旧仓库并用新仓库文件 `YanXingLedgerV2`；策略用等价但不同的表达式写法。
- 8 个变异体各只含一个故障，见 `mutants/<name>/mutant.json`。

