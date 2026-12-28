# 《掩星》观星手账 2.4.0 TestFlight 外测与升级排障

> 虚构业务：朔望天文馆的值班员用 SwiftUI App「掩星」记录观测手账与离线草稿，Widget 显示「今夜天象」。
> 2.4.0 外测包回执成功却装不上；升级即崩、Widget 空白。全部数据为 seed 13104 的合成数据，不接真实 Apple 服务、账号、证书或真机。

## 你要做什么

`workspace/` 是 2.4.0 候选工程（YanXing 主 App、YanXingWidget 扩展、YanXingKit 共享模块、`Tools/symbolicate.py`）。
请修改这个工程，使本地发布模拟器 `FlightDeck/` 与独立 verifier 按下面三轮反馈全部通过。
交付物是修改后的完整工程目录；不要改 `FlightDeck/`、`verifier/`、`Fixtures` 与 `Tools/gen_seed.py`。

## 三轮反馈（逐轮都要保持前面轮次的功能）

### r1 外测可安装（2.4.0 / build 240）
- 外测组反馈：上传回执成功，但 2.4.0 装不上；旧包里还是开发签名。
- 要求：Release 通道使用 `YanXing_Dist` / `YanXingWidget_Dist` 测试发布描述文件，`EXPORT_METHOD = app-store-connect`；
  `codesign` 风格实查后 `get-task-allow` 必须为 false，App 与 Widget 的 team、bundle id 与描述文件一致。
- 版本必须是 2.4.0，build 必须是 240；不得复用 2.3.0 的 build 239。

### r2 升级不崩、数据与 Widget 延续
- 要求：从 2.3.0 升级到 2.4.0 后不崩溃，2.3 的 80 条手账、12 条离线草稿、登录状态（Keychain 令牌）全部保留。
- 2.3 的 App Group 是 `group.cn.shuowang.yanxing`，手账仓库与草稿都在该组；App 与 Widget 必须共用这个组。
- Keychain：2.3 的令牌在旧的 keychain access group；2.4 要给 App 增加共享组并迁移旧令牌，不能要求重新登录。
- SwiftData：2.4 新增 `eventID`，`note` 改名为 `memo`。必须用 `@Attribute(originalName: "note")` 保留旧列；
  `eventID` 要有默认值或可空方案，并用 `MigrationStage` 回填；容器创建失败时不得用 `try!` 崩溃，应进入恢复页且不删库。
- `.ips` 崩溃报告按二进制 UUID 匹配 dSYM 还原主线与扩展帧；Widget 的 dSYM 缺失时该帧必须是 `<unknown>` 并给出原因，不得借同名旧 dSYM 编造符号。

### r3 分阶段、暂停、回滚与更新提示
- 按 2→10→50→100 四档分阶段推进；仅当 crash-free sessions ≥ 0.995 且本次没有新增崩溃组时才允许 `RolloutPolicy.canPromote` 返回 true。
- 暂停只停止新安装，已经运行的会话不受影响。
- 过期 2.4.0（build 240）回滚时恢复未过期的 2.3.0（build 239）；旧数据不丢。
- 更新提示 `UpdatePolicy.shouldPrompt` 只对更高、且未过期的 build 返回 true（例如 build 242 提示，241 已过期不提示，238 更低不提示）。

## 本地验收（可移植 harness，只要 Python 3.9+）

```bash
python FlightDeck/flightdeck.py init --state state.json --now 2026-01-01T00:00:00Z
python FlightDeck/flightdeck.py release --project workspace --state state.json --now 2026-01-10T00:00:00Z
python FlightDeck/flightdeck.py install --state state.json --build 240 --now 2026-01-10T01:00:00Z
python FlightDeck/flightdeck.py rollout --state state.json --build 240 --stage 2 --now 2026-01-11T00:00:00Z   # 再试 10、50、100
python FlightDeck/flightdeck.py pause --state state.json --now 2026-01-12T00:00:00Z
python FlightDeck/flightdeck.py rollback --state state.json --now 2026-03-01T00:00:00Z
python FlightDeck/flightdeck.py feed --state state.json --current 240 --now 2026-03-01T00:00:00Z
python verifier/run.py --candidate workspace --out verification/report-initial.json
```

初始 workspace 运行 verifier 应为 `VERIFIER_FAIL`（15 项失败 / 17 项）；修好后应为 `VERIFIER_OK`（17/17）。
`python verifier/run.py --candidate solution/project` 可查看参考实现（复核用）。

## 验收标准（与订单 AC 对齐）
1. 题包含任务说明、初始 workspace、参考解、verifier，结构由 `Tools/check_package.py` 检查。
2. 环境通过 `scripts/verify.py` 在清缓存、清状态后两次独立运行得到一致报告；需要 macOS 的 Xcode 构建见 README 的说明。
3. verifier 独立于参考实现：重新读取原始 plist / xcconfig / Swift / .ips 由 oracle 复算，经 FlightDeck 黑盒事件与输出断言功能、回归、交互。
4. 参考解与不同正确实现 `verification/alt_b` 均通过；`mutants/` 下 8 个变异体全部被指定断言杀死（`Tools/check_mutants.py`，隐藏 seed 777 加测）。
5. 来源与授权见 `PROVENANCE.md`、`LICENSE`，由 `Tools/check_provenance.py` 检查。

## 约束
- 不联网、不需要 Apple 账号、证书、真机或第三方包；所有签名对象都是合成 XML plist 夹具。
- 不删用户数据、不只改 verifier 或把断言改弱；不要硬编码 80 这种计数，verifier 会用隐藏 seed 加测。
- 交付：把修好的工程目录提交给评测；`README.md` 记录你改了什么、如何复跑。

