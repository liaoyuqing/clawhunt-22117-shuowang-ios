#!/usr/bin/env python3
"""FlightDeck - a local, deterministic TestFlight-style release simulator.

FlightDeck never contacts Apple, never uses an Apple account, real
certificate or device. It reads a YanXing candidate project (Config/Release.xcconfig,
Info.plist, entitlements, Swift sources, Tools/symbolicate.py), builds a synthetic
release record, simulates launch over the 2.3 data fixture and records rollout,
pause, rollback and update-feed events. The rules it models are written in
brief/task.md; the independent oracle in verifier/run.py recomputes every
verdict from raw files and the event journal.
"""
import argparse
import json
import os
import plistlib
import re
import sys
from datetime import datetime, timedelta, timezone

HOME = os.path.dirname(os.path.abspath(__file__))
PROFILES = os.path.join(HOME, "profiles")
FIXTURES = os.path.join(HOME, "fixtures")
DEFAULT_SEED = os.path.join(FIXTURES, "seed-13104.json")
FEED_FILE = os.path.join(FIXTURES, "feed.json")
HISTORY_FILE = os.path.join(FIXTURES, "channel_history.json")

LEGACY_APP_GROUP = "group.cn.shuowang.yanxing"
LEGACY_KEYCHAIN_GROUP = "SWK7A2M9Q4.cn.shuowang.yanxing"
ROLLOUT_STAGES = [2, 10, 50, 100]
BUILD_TTL_DAYS = 36


class FlightDeckError(Exception):
    def __init__(self, message, code=2, payload=None):
        super().__init__(message)
        self.code = code
        self.payload = payload or {}


def read_text(path):
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def read_plist(path):
    if not os.path.exists(path):
        return None
    with open(path, "rb") as handle:
        return plistlib.load(handle)


def parse_xcconfig(path):
    cfg = {}
    for raw in read_text(path).splitlines():
        line = raw.strip()
        if not line or line.startswith("//") or "=" not in line:
            continue
        if line.endswith(";"):
            line = line[:-1]
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"')
        if key and "[" not in key:
            cfg[key] = value
    return cfg


def substitute(value, cfg):
    if not isinstance(value, str):
        return value

    def repl(match):
        return cfg.get(match.group(1), match.group(0))

    return re.sub(r"\$\(([A-Za-z0-9_]+)\)", repl, value)


def policy_expr(source, func_name):
    match = re.search(
        r"func\s+" + re.escape(func_name) + r"\s*\([^)]*\)\s*->\s*Bool\s*\{(.*?)\}",
        source,
        re.S,
    )
    if not match:
        return None
    returns = re.findall(r"return\s+([^\n;]+)", match.group(1))
    if not returns:
        return None
    return returns[-1].strip()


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


def extract_facts(project):
    project = os.path.abspath(project)
    cfg = parse_xcconfig(os.path.join(project, "Config", "Release.xcconfig"))
    app_info = read_plist(os.path.join(project, "YanXing", "Info.plist")) or {}
    widget_info = read_plist(os.path.join(project, "YanXingWidget", "Info.plist")) or {}
    app_ent = read_plist(os.path.join(project, "YanXing", "YanXing.entitlements")) or {}
    widget_ent = read_plist(os.path.join(project, "YanXingWidget", "YanXingWidget.entitlements")) or {}
    app_group_src = read_text(os.path.join(project, "YanXingKit", "Shared", "AppGroup.swift"))
    schema2 = read_text(os.path.join(project, "YanXingKit", "Models", "SchemaV2.swift"))
    plan = read_text(os.path.join(project, "YanXingKit", "Persistence", "MigrationPlan.swift"))
    factory = read_text(os.path.join(project, "YanXingKit", "Persistence", "ModelContainerFactory.swift"))
    keychain = read_text(os.path.join(project, "YanXingKit", "Security", "KeychainStore.swift"))
    widget = read_text(os.path.join(project, "YanXingWidget", "YanXingWidget.swift"))
    rollout_src = read_text(os.path.join(project, "YanXingKit", "Release", "RolloutPolicy.swift"))
    update_src = read_text(os.path.join(project, "YanXingKit", "Release", "UpdatePolicy.swift"))
    all_swift = "\n".join(
        read_text(os.path.join(dirpath, name))
        for dirpath, _dirs, names in os.walk(project)
        for name in names
        if name.endswith(".swift")
    )
    group_match = re.search(r'static\s+let\s+identifier\s*=\s*"([^"]+)"', app_group_src)
    app_group = group_match.group(1) if group_match else None
    has_original = bool(
        re.search(r'@Attribute\s*\(\s*originalName\s*:\s*"note"\s*\)\s*(?:public\s+|internal\s+)?var\s+memo\b', schema2)
    )
    if re.search(r"var\s+eventID\s*:\s*UUID\s*=", schema2):
        event_mode = "default"
    elif re.search(r"var\s+eventID\s*:\s*UUID\?", schema2):
        event_mode = "optional"
    else:
        event_mode = "required"
    destructive = bool(
        re.search(r"(?i)(deletingStore|deleteStore|destroyStore|byDeletingStore|removeItem\s*\(\s*at\s*:\s*storeURL)", plan + "\n" + factory)
    )
    facts = {
        "config": cfg,
        "appBundleID": substitute(app_info.get("CFBundleIdentifier", ""), cfg),
        "widgetBundleID": substitute(widget_info.get("CFBundleIdentifier", ""), cfg),
        "appVersion": substitute(app_info.get("CFBundleShortVersionString", ""), cfg),
        "appBuild": substitute(app_info.get("CFBundleVersion", ""), cfg),
        "widgetVersion": substitute(widget_info.get("CFBundleShortVersionString", ""), cfg),
        "widgetBuild": substitute(widget_info.get("CFBundleVersion", ""), cfg),
        "profileNames": {
            "YanXing": cfg.get("YANXING_PROFILE", ""),
            "YanXingWidget": cfg.get("WIDGET_PROFILE", ""),
        },
        "appEntitlements": app_ent,
        "widgetEntitlements": widget_ent,
        "appGroupConstant": app_group,
        "hasNoteOriginalName": has_original,
        "eventIDMode": event_mode,
        "usesTryBang": bool(re.search(r"try!\s*ModelContainer", factory)),
        "destructiveMigration": destructive,
        "keychainOk": ("kSecAttrAccessGroup" in keychain and "migrate" in keychain.lower()),
        "widgetUsesSharedContainer": ("ModelContainer" in widget and "AppGroup" in widget),
        "recoveryView": "RecoveryView" in all_swift,
        "rolloutExpr": policy_expr(rollout_src, "canPromote"),
        "updateExpr": policy_expr(update_src, "shouldPrompt"),
    }
    return facts


def validate_signing(facts):
    defects = []
    cfg = facts["config"]
    team = cfg.get("DEVELOPMENT_TEAM", "")
    export = cfg.get("EXPORT_METHOD", "")
    if export != "app-store-connect":
        defects.append("export_method_not_app_store_connect:" + (export or "missing"))
    expected_version = cfg.get("MARKETING_VERSION", "")
    expected_build = cfg.get("CURRENT_PROJECT_VERSION", "")
    if facts["appVersion"] != expected_version or facts["appBuild"] != expected_build:
        defects.append("app_info_plist_version_mismatch")
    if facts["widgetVersion"] != expected_version or facts["widgetBuild"] != expected_build:
        defects.append("widget_info_plist_version_mismatch")
    targets = [
        ("YanXing", cfg.get("YANXING_PROFILE", ""), facts["appBundleID"], facts["appEntitlements"]),
        ("YanXingWidget", cfg.get("WIDGET_PROFILE", ""), facts["widgetBundleID"], facts["widgetEntitlements"]),
    ]
    for label, pname, bundle, ent in targets:
        ppath = os.path.join(PROFILES, pname + ".mobileprovision")
        if not pname or not os.path.exists(ppath):
            defects.append("%s:profile_missing:%s" % (label, pname or "unset"))
            continue
        profile = read_plist(ppath) or {}
        pe = profile.get("Entitlements", {})
        if profile.get("TeamIdentifier") != [team]:
            defects.append("%s:team_mismatch" % label)
        if pe.get("application-identifier") != team + "." + bundle:
            defects.append("%s:profile_appid_mismatch" % label)
        if pe.get("get-task-allow") is not False:
            defects.append("%s:development_signing" % label)
        allowed_groups = set(pe.get("com.apple.security.application-groups", []))
        for group in ent.get("com.apple.security.application-groups", []):
            if group not in allowed_groups:
                defects.append("%s:app_group_not_in_profile:%s" % (label, group))
        allowed_keychain = set(pe.get("keychain-access-groups", []))
        for group in ent.get("keychain-access-groups", []):
            if group not in allowed_keychain:
                defects.append("%s:keychain_group_not_in_profile:%s" % (label, group))
    return defects


def load_seed(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def compute_runtime(facts, seed):
    total = int(seed["sessions"]["total"])
    upgrades = int(seed["sessions"]["upgradeFrom23"])
    base_obs = len(seed["observations"])
    base_drafts = len(seed["drafts"])
    schema_ok = facts["hasNoteOriginalName"] and facts["eventIDMode"] in ("default", "optional")
    group = facts["appGroupConstant"]
    app_groups = facts["appEntitlements"].get("com.apple.security.application-groups", [])
    widget_groups = facts["widgetEntitlements"].get("com.apple.security.application-groups", [])
    app_uses_legacy = group == LEGACY_APP_GROUP and LEGACY_APP_GROUP in app_groups
    upgrade_crash = not schema_ok
    crashed = upgrades if (upgrade_crash and facts["usesTryBang"]) else 0
    new_groups = 1 if crashed > 0 else 0
    crash_free = round((total - crashed) / float(total), 6)
    data_ok = schema_ok and not facts["destructiveMigration"] and app_uses_legacy
    observations = base_obs if data_ok else 0
    drafts = base_drafts if app_uses_legacy else 0
    widget_ok = (
        data_ok
        and group is not None
        and group in widget_groups
        and facts["widgetUsesSharedContainer"]
    )
    widget_observations = base_obs if widget_ok else 0
    keychain_groups = facts["appEntitlements"].get("keychain-access-groups", [])
    logged_in = bool(facts["keychainOk"] and LEGACY_KEYCHAIN_GROUP in keychain_groups)
    return {
        "sessions": {
            "total": total,
            "upgradeSessions": upgrades,
            "crashed": crashed,
            "crashFree": crash_free,
            "newCrashGroups": new_groups,
        },
        "data": {
            "observations": observations,
            "drafts": drafts,
            "widgetObservations": widget_observations,
            "loggedIn": logged_in,
        },
        "factsUsed": {
            "schemaOk": schema_ok,
            "upgradeCrash": bool(upgrade_crash and facts["usesTryBang"]),
            "destructiveMigration": facts["destructiveMigration"],
            "dataOk": bool(data_ok),
            "widgetOk": bool(widget_ok),
        },
    }


def make_state(seed_path, now):
    with open(HISTORY_FILE, "r", encoding="utf-8") as handle:
        history = json.load(handle)
    builds = []
    for item in history["builds"]:
        builds.append({
            "releaseId": item["releaseId"],
            "version": item["version"],
            "build": item["build"],
            "installable": True,
            "defects": [],
            "releasedAt": item["releasedAt"],
            "expiresAt": item["expiresAt"],
            "facts": None,
        })
    return {
        "initializedAt": now,
        "channel": builds,
        "runtime": None,
        "installs": None,
        "rollout": None,
        "rollback": None,
        "feed": None,
        "events": [],
    }


def load_state(path):
    if not os.path.exists(path):
        raise FlightDeckError("state not initialized: run init first", 2)
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_state(path, state):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def add_event(state, kind, at, detail):
    state["events"].append({
        "seq": len(state["events"]) + 1,
        "kind": kind,
        "at": at,
        "detail": detail,
    })


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def find_build(state, build):
    for record in state["channel"]:
        if int(record["build"]) == int(build):
            return record
    return None


def cmd_init(args):
    state = make_state(args.seed, args.now)
    save_state(args.state, state)
    return {"status": "ok", "initialized": True, "builds": [b["build"] for b in state["channel"]], "at": args.now}


def cmd_release(args):
    state = load_state(args.state)
    facts = extract_facts(args.project)
    cfg = facts["config"]
    try:
        build = int(cfg.get("CURRENT_PROJECT_VERSION", ""))
    except ValueError:
        raise FlightDeckError("CURRENT_PROJECT_VERSION is not an integer", 2)
    version = cfg.get("MARKETING_VERSION", "")
    now = parse_time(args.now)
    expires = iso(now + timedelta(days=BUILD_TTL_DAYS))
    if find_build(state, build) is not None:
        add_event(state, "release_rejected", args.now, {"reason": "duplicate_build", "build": build})
        save_state(args.state, state)
        raise FlightDeckError(
            "build %d already exists in the channel; build numbers must be unique" % build,
            3,
            {"status": "rejected", "reason": "duplicate_build", "build": build},
        )
    defects = validate_signing(facts)
    record = {
        "releaseId": "rel-%d" % build,
        "version": version,
        "build": build,
        "installable": not defects,
        "defects": defects,
        "releasedAt": args.now,
        "expiresAt": expires,
        "facts": facts,
    }
    state["channel"].append(record)
    add_event(state, "release_uploaded", args.now, {"build": build, "version": version, "installable": not defects, "defects": defects})
    save_state(args.state, state)
    return {
        "status": "uploaded",
        "releaseId": record["releaseId"],
        "version": version,
        "build": build,
        "installable": record["installable"],
        "defects": defects,
        "expiresAt": expires,
    }


def cmd_install(args):
    state = load_state(args.state)
    record = find_build(state, args.build)
    if record is None:
        raise FlightDeckError("build not found", 4)
    if not record.get("installable"):
        raise FlightDeckError("build is not installable: " + "; ".join(record.get("defects", [])), 4, {"defects": record.get("defects", [])})
    if not record.get("facts"):
        raise FlightDeckError("build has no inspected facts", 4)
    seed = load_seed(args.seed or DEFAULT_SEED)
    runtime = compute_runtime(record["facts"], seed)
    state["runtime"] = {"build": int(args.build), "seed": os.path.basename(args.seed or DEFAULT_SEED), "at": args.now, **runtime}
    state["installs"] = {"build": int(args.build), "newInstallsPaused": False, "activeSessions": runtime["sessions"]["total"]}
    state["rollout"] = {"build": int(args.build), "stage": 0, "history": []}
    add_event(state, "install_simulated", args.now, {
        "build": int(args.build),
        "crashFree": runtime["sessions"]["crashFree"],
        "crashedSessions": runtime["sessions"]["crashed"],
        "newCrashGroups": runtime["sessions"]["newCrashGroups"],
        "observations": runtime["data"]["observations"],
        "drafts": runtime["data"]["drafts"],
        "widgetObservations": runtime["data"]["widgetObservations"],
        "loggedIn": runtime["data"]["loggedIn"],
    })
    save_state(args.state, state)
    return {"status": "installed", "build": int(args.build), **runtime}


def cmd_rollout(args):
    state = load_state(args.state)
    record = find_build(state, args.build)
    if record is None or not record.get("installable"):
        raise FlightDeckError("build not installable or unknown", 4)
    runtime = state.get("runtime")
    if not runtime or int(runtime.get("build", -1)) != int(args.build):
        raise FlightDeckError("build has not been installed/simulated", 4)
    stage = int(args.stage)
    if stage not in ROLLOUT_STAGES:
        raise FlightDeckError("stage must be one of %s" % ROLLOUT_STAGES, 6)
    rollout = state.get("rollout") or {"build": int(args.build), "stage": 0, "history": []}
    current_stage = int(rollout.get("stage", 0))
    index = ROLLOUT_STAGES.index(current_stage) if current_stage in ROLLOUT_STAGES else -1
    expected = ROLLOUT_STAGES[index + 1] if index + 1 < len(ROLLOUT_STAGES) else None
    if expected is None or stage != expected:
        raise FlightDeckError("stage %d is not the next stage after %d" % (stage, current_stage), 6)
    sessions = runtime["sessions"]
    expr = record["facts"].get("rolloutExpr")
    verdict = eval_policy(expr, {"crashFree": sessions["crashFree"], "newCrashGroups": sessions["newCrashGroups"]})
    if verdict is not True:
        add_event(state, "promotion_blocked", args.now, {
            "build": int(args.build), "requestedStage": stage, "crashFree": sessions["crashFree"],
            "newCrashGroups": sessions["newCrashGroups"], "policyExpr": expr,
        })
        save_state(args.state, state)
        raise FlightDeckError("promotion blocked by RolloutPolicy.canPromote", 5, {
            "status": "blocked", "stage": stage, "crashFree": sessions["crashFree"],
            "newCrashGroups": sessions["newCrashGroups"], "policyExpr": expr,
        })
    rollout["stage"] = stage
    rollout["build"] = int(args.build)
    rollout["history"].append({"stage": stage, "at": args.now})
    state["rollout"] = rollout
    add_event(state, "rollout_promoted", args.now, {"build": int(args.build), "stage": stage})
    save_state(args.state, state)
    return {"status": "promoted", "build": int(args.build), "stage": stage, "history": [h["stage"] for h in rollout["history"]]}


def cmd_pause(args):
    state = load_state(args.state)
    installs = state.get("installs")
    if not installs:
        raise FlightDeckError("no installed build to pause", 4)
    installs["newInstallsPaused"] = True
    add_event(state, "rollout_paused", args.now, {"build": int(installs["build"]), "activeSessions": installs["activeSessions"]})
    save_state(args.state, state)
    return {"status": "paused", "pausedBuild": int(installs["build"]), "newInstallsPaused": True, "activeSessions": installs["activeSessions"]}


def cmd_rollback(args):
    state = load_state(args.state)
    now = parse_time(args.now)
    candidates = [b for b in state["channel"] if b.get("installable") and parse_time(b["expiresAt"]) > now]
    current = None
    if state.get("installs"):
        current = state["installs"]["build"]
    if current is None and state["channel"]:
        current = max(b["build"] for b in state["channel"])
    candidates = [b for b in candidates if int(b["build"]) != int(current)]
    if not candidates:
        raise FlightDeckError("no non-expired previous build available for rollback", 7)
    target = max(candidates, key=lambda b: int(b["build"]))
    runtime = state.get("runtime") or {}
    data = runtime.get("data", {})
    state["rollback"] = {
        "from": int(current),
        "to": int(target["build"]),
        "toVersion": target["version"],
        "at": args.now,
        "dataAfterRollback": {
            "observations": data.get("observations", 0),
            "drafts": data.get("drafts", 0),
        },
        "expiredBuilds": [b["build"] for b in state["channel"] if parse_time(b["expiresAt"]) <= now],
    }
    add_event(state, "rollback_completed", args.now, {"from": int(current), "to": int(target["build"]), "expiredBuilds": state["rollback"]["expiredBuilds"]})
    save_state(args.state, state)
    return {"status": "rolled_back", **state["rollback"]}


def cmd_feed(args):
    state = load_state(args.state)
    now = parse_time(args.now)
    with open(FEED_FILE, "r", encoding="utf-8") as handle:
        feed = json.load(handle)
    items = []
    for item in feed["candidates"]:
        items.append({
            "version": item["version"],
            "build": int(item["build"]),
            "expiresAt": item["expiresAt"],
            "expired": parse_time(item["expiresAt"]) <= now,
        })
    state["feed"] = {"current": int(args.current), "at": args.now, "items": items}
    add_event(state, "feed_checked", args.now, {"current": int(args.current), "candidates": [i["build"] for i in items]})
    save_state(args.state, state)
    return {"status": "ok", "current": int(args.current), "at": args.now, "candidates": items}


def cmd_status(args):
    state = load_state(args.state)
    return {
        "status": "ok",
        "builds": [{"build": b["build"], "version": b["version"], "installable": b.get("installable"), "defects": b.get("defects", [])} for b in state["channel"]],
        "runtime": state.get("runtime"),
        "installs": state.get("installs"),
        "rollout": state.get("rollout"),
        "rollback": state.get("rollback"),
        "events": len(state.get("events", [])),
    }


def build_parser():
    parser = argparse.ArgumentParser(description="Local deterministic TestFlight-style release simulator")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="initialise a state from the baseline channel history")
    p.add_argument("--state", required=True)
    p.add_argument("--now", default="2026-01-01T00:00:00Z")
    p.add_argument("--seed", default=DEFAULT_SEED)
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("release", help="inspect a candidate project and upload a synthetic build")
    p.add_argument("--project", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--now", default="2026-01-10T00:00:00Z")
    p.set_defaults(func=cmd_release)

    p = sub.add_parser("install", help="simulate install + upgrade sessions over the 2.3 fixture")
    p.add_argument("--state", required=True)
    p.add_argument("--build", type=int, required=True)
    p.add_argument("--now", default="2026-01-10T01:00:00Z")
    p.add_argument("--seed", default=None)
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("rollout", help="promote to the next phased rollout stage")
    p.add_argument("--state", required=True)
    p.add_argument("--build", type=int, required=True)
    p.add_argument("--stage", type=int, required=True)
    p.add_argument("--now", default="2026-01-11T00:00:00Z")
    p.set_defaults(func=cmd_rollout)

    p = sub.add_parser("pause", help="pause new installs only")
    p.add_argument("--state", required=True)
    p.add_argument("--now", default="2026-01-12T00:00:00Z")
    p.set_defaults(func=cmd_pause)

    p = sub.add_parser("rollback", help="restore the newest non-expired previous build")
    p.add_argument("--state", required=True)
    p.add_argument("--now", default="2026-03-01T00:00:00Z")
    p.set_defaults(func=cmd_rollback)

    p = sub.add_parser("feed", help="list update-feed candidates for a current build")
    p.add_argument("--state", required=True)
    p.add_argument("--current", type=int, required=True)
    p.add_argument("--now", default="2026-03-01T00:00:00Z")
    p.set_defaults(func=cmd_feed)

    p = sub.add_parser("status", help="print the state summary")
    p.add_argument("--state", required=True)
    p.set_defaults(func=cmd_status)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        result = args.func(args)
    except FlightDeckError as exc:
        payload = {"status": "error", "message": str(exc), "exitCode": exc.code}
        payload.update(exc.payload)
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        return exc.code
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())