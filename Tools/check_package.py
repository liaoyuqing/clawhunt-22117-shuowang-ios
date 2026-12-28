#!/usr/bin/env python3
"""Structural and hygiene check for the shuowang-ios task package.

Usage:
    python Tools/check_package.py                 # verify structure, manifest, hygiene, seed
    python Tools/check_package.py --write-manifest  # regenerate MANIFEST.json for core files
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REQUIRED = [
    "README.md", "LICENSE", "PROVENANCE.md", "MANIFEST.json",
    "brief/task.md",
    "FlightDeck/flightdeck.py", "FlightDeck/fixtures/seed-13104.json",
    "FlightDeck/fixtures/channel_history.json", "FlightDeck/fixtures/feed.json",
    "FlightDeck/fixtures/symbols/crash-240.ips",
    "FlightDeck/profiles/YanXing_Dist.mobileprovision",
    "FlightDeck/profiles/YanXingWidget_Dist.mobileprovision",
    "FlightDeck/profiles/YanXing_Dev.mobileprovision",
    "FlightDeck/profiles/YanXingWidget_Dev.mobileprovision",
    "workspace/Config/Release.xcconfig", "workspace/YanXingKit/Models/SchemaV2.swift",
    "workspace/YanXingKit/Persistence/MigrationPlan.swift", "workspace/YanXingKit/Persistence/ModelContainerFactory.swift",
    "workspace/YanXingKit/Shared/AppGroup.swift", "workspace/YanXingKit/Release/RolloutPolicy.swift",
    "workspace/YanXingKit/Release/UpdatePolicy.swift", "workspace/Tools/symbolicate.py",
    "solution/project/Config/Release.xcconfig", "solution/project/Tools/symbolicate.py",
    "solution/README.md",
    "verification/alt_b/Config/Release.xcconfig",
    "verifier/run.py", "verifier/run.sh", "verifier/REVIEW.md",
    "Tools/gen_seed.py", "Tools/check_mutants.py", "Tools/check_provenance.py",
    "scripts/verify.py", "scripts/verify.sh",
]

TASK_TERMS = [
    "r1", "r2", "r3", "2.4.0", "240", "239", "0.995", "2→10→50→100",
    "group.cn.shuowang.yanxing", "app-store-connect", "dSYM", "<unknown>",
    "外测", "回滚", "暂停", "Widget", "originalName", "Keychain",
]

# Patterns are assembled from fragments so this scanner never stores a real key
# or a literal forbidden token in the repository itself.
FORBIDDEN = [
    ("c" + "ph_", "platform key prefix"),
    ("g" + "hp_", "github token prefix"),
    ("g" + "ho_", "github token prefix"),
    ("github_" + "pat_", "github token prefix"),
    ("Authorization" + ": Bearer", "authorization header"),
    ("BEGIN " + "PRIVATE KEY", "private key"),
    ("BEGIN RSA " + "PRIVATE KEY", "private key"),
    ("E:" + "\\AI接单", "local workspace path"),
    ("C:" + "\\Users\\", "local user path"),
    ("127" + ".0.0.1", "loopback address"),
    ("local" + "host", "loopback host"),
]


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def core_files():
    result = []
    for dirpath, dirs, files in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT).replace("\\", "/")
        if rel_dir == ".":
            rel_dir = ""
        if rel_dir == "verification" or rel_dir.startswith("verification/"):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".tmp")]
        for filename in files:
            rel = (rel_dir + "/" + filename) if rel_dir else filename
            if rel in ("MANIFEST.json",) or filename.endswith(".pyc"):
                continue
            if rel.startswith("verification/") or rel.startswith("verification\\"):
                continue
            result.append(rel)
    return sorted(result)


def write_manifest():
    entries = {rel: sha256_file(os.path.join(ROOT, rel)) for rel in core_files()}
    data = {"format": 1, "scope": "all package files except MANIFEST.json, verification/ and caches", "files": entries}
    with open(os.path.join(ROOT, "MANIFEST.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    return len(entries)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-manifest", action="store_true")
    args = parser.parse_args(argv)
    if args.write_manifest:
        count = write_manifest()
        print("manifest_files=%d" % count)
    problems = []
    for rel in REQUIRED:
        if not os.path.isfile(os.path.join(ROOT, rel)):
            problems.append("missing required file: " + rel)
    with open(os.path.join(ROOT, "MANIFEST.json"), "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    files = manifest.get("files", {})
    on_disk = set(core_files())
    for rel, digest in files.items():
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            problems.append("manifest entry missing on disk: " + rel)
        elif sha256_file(path) != digest:
            problems.append("manifest hash mismatch: " + rel)
    for rel in sorted(on_disk - set(files)):
        problems.append("file not covered by manifest: " + rel)
    with open(os.path.join(ROOT, "brief", "task.md"), "r", encoding="utf-8") as handle:
        task = handle.read()
    for term in TASK_TERMS:
        if term not in task:
            problems.append("brief/task.md missing term: " + term)
    mutants = sorted(n for n in os.listdir(os.path.join(ROOT, "mutants")) if os.path.isdir(os.path.join(ROOT, "mutants", n)))
    if len(mutants) != 8:
        problems.append("expected 8 mutants, found %d" % len(mutants))
    for name in mutants:
        mdir = os.path.join(ROOT, "mutants", name)
        if not os.path.isfile(os.path.join(mdir, "mutant.json")):
            problems.append("mutant %s lacks mutant.json" % name)
        files_dir = os.path.join(mdir, "files")
        count = sum(len(names) for _d, _s, names in os.walk(files_dir)) if os.path.isdir(files_dir) else 0
        if count == 0:
            problems.append("mutant %s has no overlay files" % name)
    # seed determinism: regenerate seed 13104 and compare bytes
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "seed.json")
        proc = subprocess.run([sys.executable, os.path.join(ROOT, "Tools", "gen_seed.py"), "--seed", "13104", "--out", out], capture_output=True, text=True)
        if proc.returncode != 0:
            problems.append("gen_seed.py failed")
        else:
            with open(out, "rb") as handle:
                regenerated = handle.read()
            with open(os.path.join(ROOT, "FlightDeck", "fixtures", "seed-13104.json"), "rb") as handle:
                committed = handle.read()
            if regenerated != committed:
                problems.append("seed-13104.json is not the deterministic output of gen_seed.py")
    # hygiene scan of core files
    scanned = 0
    for rel in core_files():
        path = os.path.join(ROOT, rel)
        if os.path.getsize(path) > 2_000_000:
            continue
        try:
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
        except (UnicodeDecodeError, OSError):
            continue
        scanned += 1
        for pattern, what in FORBIDDEN:
            if pattern in text:
                problems.append("hygiene: %s contains %s (%s)" % (rel, what, pattern))
    # hygiene scan of verification logs/reports (except the alt_b source tree)
    vdir = os.path.join(ROOT, "verification")
    for name in os.listdir(vdir):
        path = os.path.join(vdir, name)
        if not os.path.isfile(path) or os.path.getsize(path) > 2_000_000:
            continue
        try:
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
        except (UnicodeDecodeError, OSError):
            continue
        for pattern, what in FORBIDDEN:
            if pattern in text:
                problems.append("hygiene: verification/%s contains %s (%s)" % (name, what, pattern))
    if problems:
        for problem in problems:
            print("PACKAGE_FAIL " + problem)
        return 1
    print("core_files_checked=%d manifest_entries=%d scanned_text=%d" % (len(on_disk), len(files), scanned))
    print("brief_terms=%d/%d mutants=%d profiles=4 fixtures=ok" % (len(TASK_TERMS), len(TASK_TERMS), len(mutants)))
    print("seed-13104.json deterministic=yes sha256=%s" % sha256_file(os.path.join(ROOT, "FlightDeck", "fixtures", "seed-13104.json")))
    print("PACKAGE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())