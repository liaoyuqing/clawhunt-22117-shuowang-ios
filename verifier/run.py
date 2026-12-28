#!/usr/bin/env python3
"""Independent verifier for the YanXing deployment-troubleshooting task package.

The verifier never imports the candidate solution or FlightDeck. It drives the
shipped FlightDeck CLI as a black box, re-reads raw project files (xcconfig,
Info.plist, entitlements, synthetic profiles, Swift sources, .ips, dSYMs) and
recomputes every expected value with its own parsers (oracle). Checks are
tagged with the task acceptance criteria they support.

Exit code 0 and the final line VERIFIER_OK mean every check passed.
"""
import argparse
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLIGHTDECK = os.path.join(ROOT, "FlightDeck", "flightdeck.py")
PROFILES = os.path.join(ROOT, "FlightDeck", "profiles")
FIXTURES = os.path.join(ROOT, "FlightDeck", "fixtures")
SYMBOLS = os.path.join(FIXTURES, "symbols")
GEN_SEED = os.path.join(ROOT, "Tools", "gen_seed.py")
LEGACY_APP_GROUP = "group.cn.shuowang.yanxing"
LEGACY_KEYCHAIN_GROUP = "SWK7A2M9Q4.cn.shuowang.yanxing"
T_RELEASE = "2026-01-10T00:00:00Z"
T_INSTALL = "2026-01-10T01:00:00Z"
T_ROLLOUT = "2026-01-11T00:00:00Z"
T_PAUSE = "2026-01-12T00:00:00Z"
T_FEED = "2026-03-01T00:00:00Z"
T_ROLLBACK = "2026-03-01T00:00:00Z"
T_INIT = "2026-01-01T00:00:00Z"

REQUIRED_FILES = [
    "Config/Release.xcconfig",
    "YanXing.xcodeproj/project.pbxproj",
    "YanXing/Info.plist",
    "YanXing/YanXing.entitlements",
    "YanXingWidget/Info.plist",
    "YanXingWidget/YanXingWidget.entitlements",
    "YanXingKit/Shared/AppGroup.swift",
    "YanXingKit/Models/SchemaV1.swift",
    "YanXingKit/Models/SchemaV2.swift",
    "YanXingKit/Persistence/MigrationPlan.swift",
    "YanXingKit/Persistence/ModelContainerFactory.swift",
    "YanXingKit/Security/KeychainStore.swift",
    "YanXingKit/Release/RolloutPolicy.swift",
    "YanXingKit/Release/UpdatePolicy.swift",
    "Tools/symbolicate.py",
]


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def read_plist(path):
    try:
        with open(path, "rb") as handle:
            return plistlib.load(handle)
    except (OSError, plistlib.InvalidFileException):
        return {}


def parse_xcconfig(path):
    cfg = {}
    for raw in read_text(path).splitlines():
        line = raw.strip()
        if not line or line.startswith("//") or "=" not in line:
            continue
        line = line.rstrip(";")
        key, value = line.split("=", 1)
        if "[" in key:
            continue
        cfg[key.strip()] = value.strip().strip('"')
    return cfg


def subst(value, cfg):
    if not isinstance(value, str):
        return value
    return re.sub(r"\$\(([A-Za-z0-9_]+)\)", lambda m: cfg.get(m.group(1), m.group(0)), value)


def norm_uuid(value):
    return (value or "").replace("-", "").strip().upper()


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def oracle_signing(project):
    """Recompute release-signing defects from raw files, independent of FlightDeck."""
    cfg = parse_xcconfig(os.path.join(project, "Config", "Release.xcconfig"))
    defects = []
    team = cfg.get("DEVELOPMENT_TEAM", "")
    if cfg.get("EXPORT_METHOD") != "app-store-connect":
        defects.append("export_method:" + cfg.get("EXPORT_METHOD", "missing"))
    targets = [
        ("YanXing", cfg.get("YANXING_PROFILE", ""), os.path.join(project, "YanXing", "Info.plist"), os.path.join(project, "YanXing", "YanXing.entitlements")),
        ("YanXingWidget", cfg.get("WIDGET_PROFILE", ""), os.path.join(project, "YanXingWidget", "Info.plist"), os.path.join(project, "YanXingWidget", "YanXingWidget.entitlements")),
    ]
    for label, profile_name, info_path, ent_path in targets:
        info = read_plist(info_path)
        ent = read_plist(ent_path)
        bundle = subst(info.get("CFBundleIdentifier", ""), cfg)
        if subst(info.get("CFBundleShortVersionString", ""), cfg) != cfg.get("MARKETING_VERSION"):
            defects.append(label + ":version_mismatch")
        if subst(info.get("CFBundleVersion", ""), cfg) != cfg.get("CURRENT_PROJECT_VERSION"):
            defects.append(label + ":build_mismatch")
        profile = read_plist(os.path.join(PROFILES, profile_name + ".mobileprovision"))
        if not profile_name or not profile:
            defects.append(label + ":profile_missing")
            continue
        pe = profile.get("Entitlements", {})
        if profile.get("TeamIdentifier") != [team]:
            defects.append(label + ":team_mismatch")
        if pe.get("application-identifier") != team + "." + bundle:
            defects.append(label + ":appid_mismatch")
        if pe.get("get-task-allow") is not False:
            defects.append(label + ":get_task_allow_true")
        allowed_groups = set(pe.get("com.apple.security.application-groups", []))
        for group in ent.get("com.apple.security.application-groups", []):
            if group not in allowed_groups:
                defects.append(label + ":ungranted_app_group:" + group)
        allowed_kc = set(pe.get("keychain-access-groups", []))
        for group in ent.get("keychain-access-groups", []):
            if group not in allowed_kc:
                defects.append(label + ":ungranted_keychain_group:" + group)
    return defects


def policy_expr(source, func_name):
    match = re.search(r"func\s+" + re.escape(func_name) + r"\s*\([^)]*\)\s*->\s*Bool\s*\{(.*?)\}", source, re.S)
    if not match:
        return None
    returns = re.findall(r"return\s+([^\n;]+)", match.group(1))
    return returns[-1].strip() if returns else None


def eval_policy(expr, env):
    if not expr:
        return None
    py = expr.replace("&&", " and ").replace("||", " or ")
    py = re.sub(r"\btrue\b", "True", py)
    py = re.sub(r"\bfalse\b", "False", py)
    py = re.sub(r"(?<![=!<>])!(?!=)", " not ", py)
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_ .()<>=+-*/%,")
    if not set(py) <= allowed:
        return None
    try:
        return bool(eval(py, {"__builtins__": {}}, dict(env)))  # noqa: S307 - restricted grammar
    except Exception:
        return None


def load_symbol_case(project):
    """Run the candidate symbolication tool and build the oracle result from fixtures."""
    ips_path = os.path.join(SYMBOLS, "crash-240.ips")
    dsym_dir = os.path.join(SYMBOLS, "dSYMs")
    with open(ips_path, "r", encoding="utf-8") as handle:
        ips = json.load(handle)
    index = {}
    for dirpath, _dirs, files in os.walk(dsym_dir):
        if "symbols.json" in files:
            with open(os.path.join(dirpath, "symbols.json"), "r", encoding="utf-8") as handle:
                data = json.load(handle)
            index[norm_uuid(data.get("uuid"))] = data
    expected = []
    images = ips.get("usedImages") or []
    for thread in ips.get("threads") or []:
        for frame in thread.get("frames") or []:
            image = images[frame["imageIndex"]]
            offset = int(frame["imageOffset"])
            dsym = index.get(norm_uuid(image.get("uuid")))
            if dsym is None:
                symbol, reason = "<unknown>", "missing_dsym_for_uuid"
            else:
                table = {str(k).lower(): v for k, v in (dsym.get("symbols") or {}).items()}
                symbol = table.get(hex(offset))
                if symbol is None:
                    symbol, reason = "<unknown>", "no_symbol_for_offset"
                else:
                    reason = None
            expected.append({"binary": image.get("name"), "imageOffset": hex(offset), "symbol": symbol, "reason": reason})
    return ips_path, dsym_dir, expected


class Recorder:
    def __init__(self):
        self.checks = []

    def add(self, check_id, ac, description, expected, actual, passed):
        self.checks.append({
            "id": check_id,
            "ac": ac,
            "description": description,
            "expected": expected,
            "actual": actual,
            "passed": bool(passed),
        })


def main(argv=None):
    parser = argparse.ArgumentParser(description="Independent verifier for shuowang-ios")
    parser.add_argument("--candidate", default="solution/project")
    parser.add_argument("--out", default=None)
    parser.add_argument("--label", default=None)
    parser.add_argument("--work", default=None)
    args = parser.parse_args(argv)

    project = args.candidate
    if not os.path.isabs(project):
        project = os.path.join(ROOT, project)
    project = os.path.abspath(project)
    if not os.path.isdir(project):
        sys.stderr.write("candidate project not found: %s\n" % args.candidate)
        return 2
    label = args.label
    if not label:
        rel = os.path.relpath(project, ROOT)
        label = rel.replace("\\", "/") if not rel.startswith("..") else os.path.basename(project)
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", label).strip("-") or "candidate"
    work = args.work or os.path.join(ROOT, "verification", ".tmp", "verifier-" + slug)
    if os.path.isdir(work):
        shutil.rmtree(work)
    os.makedirs(work, exist_ok=True)
    state = os.path.join(work, "state.json")
    rec = Recorder()

    def fd(*cli):
        proc = subprocess.run(
            [sys.executable, FLIGHTDECK] + list(cli),
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        payload = {}
        for line in (proc.stdout or "").strip().splitlines()[::-1]:
            line = line.strip()
            if line.startswith("{"):
                try:
                    payload = json.loads(line)
                    break
                except ValueError:
                    pass
        return proc.returncode, payload

    # ---------- AC1: candidate layout ----------
    missing = [f for f in REQUIRED_FILES if not os.path.isfile(os.path.join(project, f))]
    rec.add("pkg-candidate-layout", "AC1", "candidate project contains the task workspace files",
            {"missing": []}, {"missing": missing}, not missing)

    # ---------- AC2: harness starts from a clean state ----------
    rc, payload = fd("init", "--state", state, "--now", T_INIT)
    rec.add("harness-init", "AC2", "FlightDeck initialises a fresh state with the 2.3.0 baseline build 239",
            {"exit": 0, "builds": [239]}, {"exit": rc, "builds": payload.get("builds")},
            rc == 0 and payload.get("builds") == [239])

    # ---------- r1: signing / export / build identity ----------
    oracle_defects = oracle_signing(project)
    rc, rel = fd("release", "--project", project, "--state", state, "--now", T_RELEASE)
    cfg = parse_xcconfig(os.path.join(project, "Config", "Release.xcconfig"))
    cfg_build = cfg.get("CURRENT_PROJECT_VERSION", "")
    cfg_version = cfg.get("MARKETING_VERSION", "")
    release_installable = bool(rel.get("installable"))
    rec.add("r1-oracle-agreement", "AC3", "FlightDeck installability equals the oracle recomputation from raw files",
            {"oracleDefects": [], "installable": True},
            {"oracleDefects": oracle_defects, "installable": release_installable, "releaseExit": rc, "releaseDefects": rel.get("defects")},
            rc == 0 and not oracle_defects and release_installable and rel.get("defects") == oracle_defects)
    prof_defects = []
    for target, key in (("YanXing", "YANXING_PROFILE"), ("YanXingWidget", "WIDGET_PROFILE")):
        profile = read_plist(os.path.join(PROFILES, cfg.get(key, "") + ".mobileprovision"))
        pe = profile.get("Entitlements", {})
        if pe.get("get-task-allow") is not False or cfg.get("EXPORT_METHOD") != "app-store-connect":
            prof_defects.append(target)
    rec.add("r1-external-installable", "AC3", "2.4.0 external build installs: distribution profile for both targets, get-task-allow false, app-store-connect export",
            {"installable": True, "developmentSignedTargets": [], "exportMethod": "app-store-connect"},
            {"installable": release_installable, "developmentSignedTargets": prof_defects, "exportMethod": cfg.get("EXPORT_METHOD")},
            release_installable and not prof_defects and rel.get("status") == "uploaded")
    rec.add("r1-build-identity", "AC3", "uploaded release is version 2.4.0 build 240 using a unique build number",
            {"version": "2.4.0", "build": 240, "unique": True},
            {"version": rel.get("version"), "build": rel.get("build"), "configBuild": cfg_build, "configVersion": cfg_version},
            rel.get("status") == "uploaded" and rel.get("version") == "2.4.0" and rel.get("build") == 240 and cfg_build == "240" and cfg_version == "2.4.0")

    # ---------- r2: install / upgrade over the 2.3 fixture ----------
    rc_install, inst = fd("install", "--state", state, "--build", "240", "--now", T_INSTALL)
    if rc_install != 0:
        inst = {}
    sessions = inst.get("sessions", {})
    data = inst.get("data", {})
    with open(os.path.join(FIXTURES, "seed-13104.json"), "r", encoding="utf-8") as handle:
        seed = json.load(handle)
    seed_obs = len(seed["observations"])
    seed_drafts = len(seed["drafts"])
    want_sessions = {"total": int(seed["sessions"]["total"]), "crashed": 0, "newCrashGroups": 0, "crashFree": 1.0}
    rec.add("r2-upgrade-sessions", "AC3", "upgrading from 2.3 over 120 existing sessions never crashes and adds no crash group",
            want_sessions,
            {"exit": rc_install, "sessions": sessions},
            rc_install == 0 and sessions.get("total") == want_sessions["total"] and sessions.get("crashed") == 0
            and sessions.get("newCrashGroups") == 0 and sessions.get("crashFree", 0) >= 0.995)
    rec.add("r2-ledger-and-drafts", "AC3", "all 80 ledger entries and 12 offline drafts remain visible after the upgrade",
            {"observations": seed_obs, "drafts": seed_drafts},
            {"observations": data.get("observations"), "drafts": data.get("drafts")},
            data.get("observations") == seed_obs and data.get("drafts") == seed_drafts)
    rec.add("r2-login-retained", "AC3", "the 2.3 duty session token is still readable after the keychain group change",
            {"loggedIn": True}, {"loggedIn": data.get("loggedIn")}, data.get("loggedIn") is True)
    rec.add("r2-widget-shared-store", "AC3", "the Widget extension reads the same shared store and shows all ledger entries",
            {"widgetObservations": seed_obs}, {"widgetObservations": data.get("widgetObservations")},
            data.get("widgetObservations") == seed_obs)

    # ---------- r2: symbolication by UUID ----------
    ips_path, dsym_dir, expected_frames = load_symbol_case(project)
    sym_out = os.path.join(work, "symbolicated.json")
    sym_tool = os.path.join(project, "Tools", "symbolicate.py")
    sym_rc = -1
    actual_frames = []
    sym_error = None
    if os.path.isfile(sym_tool):
        proc = subprocess.run(
            [sys.executable, sym_tool, "--ips", ips_path, "--dsym-dir", dsym_dir, "--out", sym_out],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        sym_rc = proc.returncode
        try:
            if os.path.isfile(sym_out):
                with open(sym_out, "r", encoding="utf-8") as handle:
                    parsed = json.load(handle)
            else:
                parsed = json.loads(proc.stdout)
            actual_frames = [{"binary": f.get("binary"), "imageOffset": f.get("imageOffset"), "symbol": f.get("symbol"), "reason": f.get("reason")} for f in parsed.get("frames", [])]
        except Exception as exc:  # noqa: BLE001
            sym_error = str(exc)
    expected_unknown = sum(1 for f in expected_frames if f["symbol"] == "<unknown>")
    actual_unknown = sum(1 for f in actual_frames if f["symbol"] == "<unknown>")
    rec.add("r2-symbolication", "AC3", "crash frames resolve by binary UUID; missing Widget dSYM stays <unknown> with a reason",
            {"frames": expected_frames, "unknownCount": expected_unknown},
            {"exit": sym_rc, "frames": actual_frames, "unknownCount": actual_unknown, "error": sym_error},
            sym_rc == 0 and actual_frames == expected_frames and actual_unknown == expected_unknown)

    # ---------- r3: rollout gate, pause, rollback, update feed ----------
    crash_free = sessions.get("crashFree", 0.0)
    new_groups = sessions.get("newCrashGroups", 1)
    should_promote = crash_free >= 0.995 and new_groups == 0
    rollout_exit_codes = []
    rollout_ok = rc_install == 0
    if rc_install == 0:
        for stage in (2, 10, 50, 100):
            code, _out = fd("rollout", "--state", state, "--build", "240", "--stage", str(stage), "--now", T_ROLLOUT)
            rollout_exit_codes.append(code)
            if not should_promote:
                break
            if code != 0:
                rollout_ok = False
                break
    else:
        rollout_ok = False
    if should_promote:
        rollout_ok = rollout_ok and rollout_exit_codes == [0, 0, 0, 0]
    else:
        rollout_ok = rollout_ok and rollout_exit_codes == [5]
    rc_status, status_after = fd("status", "--state", state)
    stage_after = ((status_after.get("rollout") or {}).get("stage"))
    rec.add("r3-rollout-gate", "AC3", "stages advance 2/10/50/100 only while crash-free >= 0.995 and no new crash group",
            {"shouldPromote": should_promote, "exitCodes": [0, 0, 0, 0] if should_promote else [5], "finalStage": 100 if should_promote else 0},
            {"shouldPromote": should_promote, "exitCodes": rollout_exit_codes, "finalStage": stage_after},
            rollout_ok and stage_after == (100 if should_promote else 0))

    before_pause = status_after.get("installs") or {}
    rc_pause, pause_out = fd("pause", "--state", state, "--now", T_PAUSE)
    rc_status2, status_paused = fd("status", "--state", state)
    paused_installs = status_paused.get("installs") or {}
    rec.add("r3-pause-new-installs-only", "AC3", "pause stops new installs while active sessions keep running",
            {"newInstallsPaused": True, "activeSessions": seed["sessions"]["total"]},
            {"exit": rc_pause, "newInstallsPaused": paused_installs.get("newInstallsPaused"), "activeSessions": paused_installs.get("activeSessions")},
            rc_pause == 0 and paused_installs.get("newInstallsPaused") is True and paused_installs.get("activeSessions") == seed["sessions"]["total"] and before_pause.get("activeSessions") == paused_installs.get("activeSessions"))

    rc_rb, rollback = fd("rollback", "--state", state, "--now", T_ROLLBACK)
    rec.add("r3-rollback-target", "AC3", "rollback restores the non-expired 2.3.0 build 239 and keeps ledger/drafts",
            {"to": 239, "from": 240, "observations": seed_obs, "drafts": seed_drafts},
            {"exit": rc_rb, "to": rollback.get("to"), "from": rollback.get("from"), "dataAfterRollback": rollback.get("dataAfterRollback")},
            rc_rb == 0 and rollback.get("to") == 239 and rollback.get("from") == 240
            and (rollback.get("dataAfterRollback") or {}).get("observations") == seed_obs
            and (rollback.get("dataAfterRollback") or {}).get("drafts") == seed_drafts)

    rc_feed, feed = fd("feed", "--state", state, "--current", "240", "--now", T_FEED)
    update_src = read_text(os.path.join(project, "YanXingKit", "Release", "UpdatePolicy.swift"))
    update_expr = policy_expr(update_src, "shouldPrompt")
    prompted = []
    for item in feed.get("candidates", []):
        verdict = eval_policy(update_expr, {"candidateBuild": int(item["build"]), "currentBuild": 240, "candidateExpired": bool(item["expired"])})
        if verdict:
            prompted.append(int(item["build"]))
    rec.add("r3-update-feed-prompt", "AC3", "update prompt only for the higher, non-expired build 242",
            {"prompted": [242], "expression": "candidateBuild > currentBuild && !candidateExpired"},
            {"exit": rc_feed, "prompted": prompted, "expression": update_expr},
            rc_feed == 0 and prompted == [242])

    # ---------- AC4: policy probes and hidden seed ----------
    rollout_src = read_text(os.path.join(project, "YanXingKit", "Release", "RolloutPolicy.swift"))
    rollout_expr = policy_expr(rollout_src, "canPromote")
    rollout_cases = [
        {"crashFree": 0.99, "newCrashGroups": 0},
        {"crashFree": 0.994, "newCrashGroups": 0},
        {"crashFree": 0.995, "newCrashGroups": 0},
        {"crashFree": 1.0, "newCrashGroups": 1},
        {"crashFree": 1.0, "newCrashGroups": 0},
    ]
    rollout_expected = [False, False, True, False, True]
    rollout_actual = [eval_policy(rollout_expr, case) for case in rollout_cases]
    rec.add("ac4-rollout-policy-thresholds", "AC4", "canPromote rejects crash-free below 0.995 or any new crash group, accepts otherwise",
            {"cases": rollout_cases, "results": rollout_expected},
            {"expression": rollout_expr, "results": rollout_actual},
            rollout_actual == rollout_expected)

    update_cases = [
        {"candidateBuild": 241, "currentBuild": 240, "candidateExpired": True},
        {"candidateBuild": 242, "currentBuild": 240, "candidateExpired": False},
        {"candidateBuild": 238, "currentBuild": 240, "candidateExpired": False},
        {"candidateBuild": 240, "currentBuild": 240, "candidateExpired": False},
        {"candidateBuild": 240, "currentBuild": 239, "candidateExpired": True},
    ]
    update_expected = [False, True, False, False, False]
    update_actual = [eval_policy(update_expr, case) for case in update_cases]
    rec.add("ac4-update-policy-expiry", "AC4", "shouldPrompt rejects expired candidates and lower/equal builds",
            {"cases": update_cases, "results": update_expected},
            {"expression": update_expr, "results": update_actual},
            update_actual == update_expected)

    hidden_seed = os.path.join(work, "seed-777.json")
    hidden = None
    hidden_error = None
    if os.path.isfile(GEN_SEED):
        proc = subprocess.run([sys.executable, GEN_SEED, "--seed", "777", "--out", hidden_seed], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        try:
            with open(hidden_seed, "r", encoding="utf-8") as handle:
                hidden = json.load(handle)
        except Exception as exc:  # noqa: BLE001
            hidden_error = str(exc)
    hidden_state = os.path.join(work, "hidden-state.json")
    rc1, _ = fd("init", "--state", hidden_state, "--now", T_INIT)
    rc2, rel_h = fd("release", "--project", project, "--state", hidden_state, "--now", T_RELEASE)
    rc3, inst_h = fd("install", "--state", hidden_state, "--build", "240", "--now", T_INSTALL, "--seed", hidden_seed)
    hidden_ok = False
    if hidden is not None and rc1 == 0 and rc2 == 0 and rc3 == 0:
        hidden_ok = (
            (inst_h.get("data") or {}).get("observations") == len(hidden["observations"])
            and (inst_h.get("data") or {}).get("drafts") == len(hidden["drafts"])
            and (inst_h.get("sessions") or {}).get("crashed") == 0
            and (inst_h.get("sessions") or {}).get("total") == hidden["sessions"]["total"]
        )
    rec.add("ac4-hidden-seed", "AC4", "verifier passes the same candidate with a hidden seed (777): counts come from data, not hard-coding",
            {"hiddenSeed": 777, "observations": (hidden or {}).get("observations") and len(hidden["observations"]), "crashed": 0},
            {"releaseExit": rc2, "installExit": rc3, "exitInit": rc1, "data": inst_h.get("data"), "sessions": inst_h.get("sessions"), "error": hidden_error},
            hidden_ok)

    passed = sum(1 for c in rec.checks if c["passed"])
    failed = len(rec.checks) - passed
    by_ac = {}
    for c in rec.checks:
        slot = by_ac.setdefault(c["ac"], {"total": 0, "passed": 0})
        slot["total"] += 1
        slot["passed"] += 1 if c["passed"] else 0
    report = {
        "candidate": label,
        "verdict": "pass" if failed == 0 else "fail",
        "summary": {"total": len(rec.checks), "passed": passed, "failed": failed, "byAc": by_ac},
        "checks": rec.checks,
        "harness": {
            "flightdeck": "FlightDeck/flightdeck.py",
            "fixtures": ["FlightDeck/fixtures/seed-13104.json", "FlightDeck/fixtures/symbols/crash-240.ips"],
            "eventsModeled": ["release_uploaded", "install_simulated", "rollout_promoted", "promotion_blocked", "rollout_paused", "rollback_completed", "feed_checked"],
        },
        "limitations": [
            "Xcode build, iOS Simulator launch and on-device cold-launch/Widget timing require macOS and are not executed by this portable verifier.",
            "Session, crash and release-expiry data come from deterministic synthetic fixtures generated by Tools/gen_seed.py (seed 13104; hidden seed 777).",
        ],
    }
    if args.out:
        out_path = args.out if os.path.isabs(args.out) else os.path.join(ROOT, args.out)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
    print("candidate: %s" % label)
    for c in rec.checks:
        print("%s %-32s %s" % ("PASS" if c["passed"] else "FAIL", c["id"], c["description"]))
        if not c["passed"]:
            print("     expected: %s" % json.dumps(c["expected"], ensure_ascii=False, sort_keys=True)[:600])
            print("     actual:   %s" % json.dumps(c["actual"], ensure_ascii=False, sort_keys=True)[:900])
    print("checks=%d passed=%d failed=%d" % (len(rec.checks), passed, failed))
    print("VERIFIER_OK" if failed == 0 else "VERIFIER_FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
