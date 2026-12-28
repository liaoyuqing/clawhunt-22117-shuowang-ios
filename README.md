# shuowang-ios — 《掩星》观星手账 2.4.0 TestFlight 外测与升级排障

SwiftUI iOS · 部署排障中等题（pid 22117，seed 13104）。虚构「朔望天文馆」的值班员用 App 记观测手账、离线草稿，Widget 显示「今夜天象」。
2.4.0 外测回执成功却装不上、升级即崩、Widget 空白。题包给出初始 workspace、三轮反馈、参考解、备选正确实现、8 个变异体、本地 TestFlight 发布模拟器与独立 verifier。全部为合成素材，不接真实 Apple 服务。

## 目录
- `brief/task.md` — 任务说明与 r1/r2/r3 三轮反馈，本地验收命令。
- `workspace/` — 初始 SwiftUI iOS 工程（`YanXing` App、`YanXingWidget`、`YanXingKit`、`Tools/symbolicate.py`、`YanXing.xcodeproj`）。含全部待排故障。
- `solution/project/` — 参考解（完整可替换工程）；`solution/README.md` 列改动。
- `verification/alt_b/` — 另一种正确实现（可选 `eventID` + 轻量迁移、迁移前备份旧仓库、另一套策略写法），用于 AC4。
- `mutants/<name>/` — 8 个单缺陷变异体（`mutant.json` 记录预期被哪些检查杀死，`files/` 为覆盖文件）。
- `FlightDeck/` — 本地确定性 TestFlight 模拟器（`flightdeck.py`）、4 个合成描述文件、fixtures（seed、渠道历史、更新 feed、`.ips` 与 dSYM）。
- `verifier/run.py` — 独立 verifier（oracle 只读原始文件复算）；`verifier/REVIEW.md` 为设计复核记录。
- `Tools/gen_seed.py` — 种子合成器；`Tools/check_package.py`、`check_provenance.py`、`check_mutants.py` 为自检脚本。
- `scripts/verify.py` — 冷启动复跑（清缓存/状态、两次独立 verifier、变异体、打包自检），写 `verification/cold-start.log`。
- `.gitattributes` — `* -text` 固定 LF 行尾，避免 Windows `core.autocrlf` 改写文件后 MANIFEST / seed 哈希不符。
- `verification/` — 真实运行日志与报告；`MANIFEST.json` 为除 `verification/` 外全部核心文件的 SHA-256。

## 依赖与运行环境
- **可移植 harness**：Python 3.9+（本机实测 Python 3.11.9 / Windows），只用标准库；不需要网络、Apple 账号、证书、真机。`FlightDeck`、verifier、全部工具都在本机真实运行。
- **真实 iOS 构建（未在本机执行）**：macOS 14.6+、Xcode 16.2、iOS 18.2 Simulator。Swift 源码未在 Xcode 编译过，App 未在模拟器启动；描述文件与签名对象是合成夹具，仅由 FlightDeck 模拟 `codesign` 规则。

## 快速开始（可移植 harness）
```bash
python Tools/gen_seed.py --seed 13104                     # SEED_OK；重写 FlightDeck/fixtures/seed-13104.json
python FlightDeck/flightdeck.py init --state state.json --now 2026-01-01T00:00:00Z
python FlightDeck/flightdeck.py release --project workspace --state state.json --now 2026-01-10T00:00:00Z
python FlightDeck/flightdeck.py install --state state.json --build 240 --now 2026-01-10T01:00:00Z
python FlightDeck/flightdeck.py rollout --state state.json --build 240 --stage 2 --now 2026-01-11T00:00:00Z  # 之后 10、50、100
python FlightDeck/flightdeck.py pause --state state.json --now 2026-01-12T00:00:00Z
python FlightDeck/flightdeck.py rollback --state state.json --now 2026-03-01T00:00:00Z
python FlightDeck/flightdeck.py feed --state state.json --current 240 --now 2026-03-01T00:00:00Z
python verifier/run.py --candidate workspace --out verification/report-initial.json      # 预期 VERIFIER_FAIL
python verifier/run.py --candidate solution/project --out verification/report.json       # 预期 VERIFIER_OK
python Tools/check_mutants.py        # 预期 MUTANTS_KILLED 8/8
python Tools/check_provenance.py     # 预期 PROVENANCE_OK
python Tools/check_package.py        # 预期 PACKAGE_OK
python scripts/verify.py             # 预期 REPRODUCIBLE，写 verification/cold-start.log
```
`verifier/run.sh`、`scripts/verify.sh` 是同一 Python 入口的 shell 包装（macOS/Linux 用）。

## 实测结果（2026-12-29，Windows，Python 3.11.9）
| 命令 | 退出码 | 结果摘要 | 证据 |
|---|---:|---|---|
| `python Tools/gen_seed.py --seed 13104` | 0 | `SEED_OK`，80 手账 / 12 草稿 / 12 天象 / 4 站点 | `verification/seed.log` |
| `python verifier/run.py --candidate workspace --out verification/report-initial.json` | 1 | `checks=17 passed=2 failed=15`，`VERIFIER_FAIL` | `verification/report-initial.json` |
| `python verifier/run.py --candidate solution/project --out verification/report.json` | 0 | `checks=17 passed=17 failed=0`，`VERIFIER_OK` | `verification/report.json`、`cold-start.log` |
| `python verifier/run.py --candidate verification/alt_b --out verification/alt_b-report.json --label verification/alt_b` | 0 | `checks=17 passed=17 failed=0`，`VERIFIER_OK` | `verification/alt_b-report.json` |
| `python Tools/check_mutants.py` | 0 | `REFERENCE_PASS`、`ALT_B_PASS`、`MUTANTS_KILLED 8/8` | `verification/mutants.log` |
| `python Tools/check_provenance.py` | 0 | `PROVENANCE_OK` | `verification/provenance.log` |
| `python Tools/check_package.py` | 0 | `PACKAGE_OK` | `verification/package.log` |
| `python scripts/verify.py` | 0 | 两次独立 verifier 报告一致 + 上述自检，`REPRODUCIBLE` | `verification/cold-start.log` |

## verifier 设计（17 项检查）
- 黑盒驱动 `FlightDeck/flightdeck.py`（init/release/install/rollout/pause/rollback/feed/status），不导入候选代码，不复用 FlightDeck 内部判断。
- oracle 自己读 `Config/Release.xcconfig`、两份 `Info.plist`、两份 entitlements、合成描述文件、Swift 策略源码、`.ips` 与 dSYM，重算可安装性、数据量、符号与策略结果。
- r1（AC3）：分发描述文件 / `get-task-allow=false` / `app-store-connect` / 2.4.0 build 240 不重复；oracle 与 FlightDeck 结论一致。
- r2（AC3）：120 个升级会话 0 崩溃、crash-free 1.0、无新增崩溃组；80 手账与 12 草稿保留；Keychain 登录保留；Widget 同库读到 80 条；`.ips` 按 UUID 符号化，缺 Widget dSYM 的 2 帧保持 `<unknown>` 并给出原因（实算 resolved 2 / unknown 2）。
- r3（AC3）：2→10→50→100 顺序推进（条件不满足时第一步必须被拒，退出码 5）；pause 只停新装（activeSessions 保持 400）；过期 240 回滚到 239 且数据 80/12 不丢；feed 只提示 242。
- AC4：策略阈值探针（0.994/0.995/1.0+新崩溃组等 5 例；过期/更低/相同 build 等 5 例）；隐藏 seed 777 重跑（防硬编码 80）。
- AC1/AC5：候选结构（verifier 的 `pkg-candidate-layout`）与 `check_package.py` / `check_provenance.py`。

## 关于 Xcode 构建与 iOS 运行时（如实说明）
本机为 Windows、无 Xcode/Swift 工具链，**没有**执行过 `xcodebuild`、模拟器安装或真机/Widget 冷启动计时；上述所有“通过”均指可移植 harness 的真实运行结果，不声称 Swift 已编译。
在 macOS 上可用以下命令做真实编译（Simulator 构建不需要真实签名）：
```bash
xcodebuild -project YanXing.xcodeproj -scheme YanXing -configuration Release \
  -destination "generic/platform=iOS Simulator" CODE_SIGNING_ALLOWED=NO build
```
真实 TestFlight 签名/上传超出题包范围：描述文件是合成 XML plist，只供 FlightDeck 模拟检查。冷启动与 Widget 耗时需要 macOS Simulator/Instruments，portable verifier 不作耗时断言；这是已知缺口。

## 来源与许可
原创，MIT（代码/夹具）+ CC BY 4.0（题面文本）；授权 AI 模型训练、评测、改写加工与再分发。详见 `PROVENANCE.md` 与 `LICENSE`。seed 13104 全合成的哈希见 `PROVENANCE.md`。
