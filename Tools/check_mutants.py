#!/usr/bin/env python3
"""Mutation kill test.

Reference solution and the alternate implementation (verification/alt_b) must
pass the verifier. Each mutant overlay under mutants/<name>/files is applied
over a fresh copy of the reference project; the verifier must then fail and
must fail on every check listed in mutants/<name>/mutant.json ("kills").
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERIFIER = os.path.join(ROOT, "verifier", "run.py")
SOLUTION = os.path.join(ROOT, "solution", "project")
MUTANTS = os.path.join(ROOT, "mutants")
TMP = os.path.join(ROOT, "verification", ".tmp", "mutants")


def run_verifier(candidate, label, out_path, work_dir):
    proc = subprocess.run(
        [sys.executable, VERIFIER, "--candidate", candidate, "--label", label, "--out", out_path, "--work", work_dir],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    report = {}
    if os.path.isfile(out_path):
        with open(out_path, "r", encoding="utf-8") as handle:
            report = json.load(handle)
    return proc.returncode, report, proc.stdout


def failed_ids(report):
    return sorted(c["id"] for c in report.get("checks", []) if not c["passed"])


def main():
    if os.path.isdir(TMP):
        shutil.rmtree(TMP)
    os.makedirs(TMP, exist_ok=True)
    ok = True

    rc, report, _out = run_verifier(SOLUTION, "solution/project", os.path.join(TMP, "reference.json"), os.path.join(TMP, "reference-state"))
    ref_ok = rc == 0 and report.get("verdict") == "pass"
    print("REFERENCE_%s checks=%d/%d" % ("PASS" if ref_ok else "FAIL", report.get("summary", {}).get("passed", 0), report.get("summary", {}).get("total", 0)))
    ok = ok and ref_ok

    alt = os.path.join(ROOT, "verification", "alt_b")
    rc, report, _out = run_verifier(alt, "verification/alt_b", os.path.join(TMP, "alt_b.json"), os.path.join(TMP, "alt_b-state"))
    alt_ok = rc == 0 and report.get("verdict") == "pass"
    print("ALT_B_%s checks=%d/%d" % ("PASS" if alt_ok else "FAIL", report.get("summary", {}).get("passed", 0), report.get("summary", {}).get("total", 0)))
    ok = ok and alt_ok

    names = sorted(n for n in os.listdir(MUTANTS) if os.path.isdir(os.path.join(MUTANTS, n)))
    killed = 0
    for name in names:
        mdir = os.path.join(MUTANTS, name)
        with open(os.path.join(mdir, "mutant.json"), "r", encoding="utf-8") as handle:
            meta = json.load(handle)
        work = os.path.join(TMP, name)
        project = os.path.join(work, "project")
        shutil.copytree(SOLUTION, project)
        files_root = os.path.join(mdir, "files")
        for dirpath, _dirs, files in os.walk(files_root):
            for filename in files:
                src = os.path.join(dirpath, filename)
                rel = os.path.relpath(src, files_root)
                dst = os.path.join(project, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
        rc, report, _stdout = run_verifier(project, "mutants/" + name, os.path.join(work, "report.json"), os.path.join(work, "state"))
        failed = failed_ids(report)
        targets = meta.get("kills", [])
        this_killed = rc != 0 and report.get("verdict") == "fail" and all(t in failed for t in targets)
        killed += 1 if this_killed else 0
        print("%s %s targets=%s failed=%s" % ("KILLED" if this_killed else "SURVIVED", name, ",".join(targets), ",".join(failed)))
        ok = ok and this_killed
    print("MUTANTS_KILLED %d/%d" % (killed, len(names)))
    if not ok:
        print("MUTANT_CHECK_FAIL")
        return 1
    if len(names) != 8:
        print("MUTANT_CHECK_FAIL expected 8 mutants")
        return 1
    print("MUTANT_CHECK_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
