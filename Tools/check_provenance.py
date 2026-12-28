#!/usr/bin/env python3
"""Check that the package carries a complete provenance and licence statement."""
import hashlib
import os
import plistlib
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REQUIRED_TERMS = [
    "作者", "来源", "许可", "MIT", "CC BY 4.0", "AI", "训练", "评测", "改写", "再分发",
    "合成", "无真实", "seed 13104", "SHA-256", "依赖", "Python", "SwiftData", "WidgetKit",
]


def main():
    problems = []
    with open(os.path.join(ROOT, "PROVENANCE.md"), "r", encoding="utf-8") as handle:
        text = handle.read()
    for term in REQUIRED_TERMS:
        if term not in text:
            problems.append("PROVENANCE.md missing term: " + term)
    license_path = os.path.join(ROOT, "LICENSE")
    if not os.path.isfile(license_path):
        problems.append("LICENSE file missing")
    else:
        with open(license_path, "r", encoding="utf-8") as handle:
            licence = handle.read()
        if "MIT License" not in licence or "without restriction" not in licence:
            problems.append("LICENSE is not the MIT text")
    seed_path = os.path.join(ROOT, "FlightDeck", "fixtures", "seed-13104.json")
    with open(seed_path, "rb") as handle:
        seed_sha = hashlib.sha256(handle.read()).hexdigest()
    if seed_sha not in text:
        problems.append("PROVENANCE.md does not record the current seed-13104.json SHA-256 " + seed_sha)
    profiles_dir = os.path.join(ROOT, "FlightDeck", "profiles")
    profile_names = sorted(n for n in os.listdir(profiles_dir) if n.endswith(".mobileprovision"))
    if len(profile_names) != 4:
        problems.append("expected 4 synthetic profiles, found %d" % len(profile_names))
    for name in profile_names:
        with open(os.path.join(profiles_dir, name), "rb") as handle:
            data = plistlib.load(handle)
        if data.get("FlightDeckSynthetic") is not True:
            problems.append(name + " lacks the FlightDeckSynthetic marker")
        if "DeveloperCertificates" in data and data["DeveloperCertificates"]:
            problems.append(name + " unexpectedly carries certificates")
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".tmp", "__pycache__", ".git")]
        for filename in files:
            if not filename.lower().endswith((".mobileprovision", ".p12", ".cer", ".key", ".pem")):
                continue
            path = os.path.join(dirpath, filename)
            if os.path.basename(path).endswith(".mobileprovision"):
                continue
            problems.append("unexpected key/certificate material: " + os.path.relpath(path, ROOT))
    with open(os.path.join(ROOT, "PROVENANCE.md"), "r", encoding="utf-8") as handle:
        for bad in ("BEGIN " + "PRIVATE KEY", "BEGIN RSA " + "PRIVATE KEY", "BEGIN " + "CERTIFICATE", "c" + "ph_", "Authorization" + ": Bearer"):
            if bad in handle.read():
                problems.append("PROVENANCE.md contains forbidden material: " + bad)
    if problems:
        for problem in problems:
            print("PROVENANCE_FAIL " + problem)
        return 1
    print("profiles=%d synthetic=true certificates=0" % len(profile_names))
    print("seed-13104.json sha256=%s" % seed_sha)
    print("licence=MIT taskText=CC-BY-4.0 aiTraining=authorized rewrite=authorized redistribution=authorized")
    print("PROVENANCE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())