#!/usr/bin/env python3
"""Cold-start reproducibility check for the shuowang-ios package.

Clears caches and verifier state, regenerates the seed twice, runs the
independent verifier twice from clean states and compares the reports, then
runs the provenance check, the mutation kill test and the package check.
Writes verification/cold-start.log. The final line is REPRODUCIBLE only when
every step exited 0 and both verifier reports are identical.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERIFICATION = os.path.join(ROOT, "verification")
LOG_PATH = os.path.join(VERIFICATION, "cold-start.log")
lines = []


def say(text=""):
    print(text, flush=True)
    lines.append(text)


def run(args):
    say("$ python " + " ".join(args))
    proc = subprocess.run([sys.executable] + args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    for line in (proc.stdout or "").splitlines():
        say(line)
    for line in (proc.stderr or "").splitlines():
        say("[stderr] " + line)
    say("EXIT=%d" % proc.returncode)
    return proc.returncode


def digest_file(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def main():
    tmp_rel = "verification/.tmp/verify"
    tmp = os.path.join(ROOT, tmp_rel)
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    for dirpath, dirs, _files in os.walk(ROOT):
        for name in list(dirs):
            if name == "__pycache__":
                shutil.rmtree(os.path.join(dirpath, name), ignore_errors=True)
                dirs.remove(name)
    os.makedirs(tmp, exist_ok=True)
    say("CLEAN caches_removed=__pycache__ temp_state_removed=verification/.tmp")
    ok = True

    seed_a_rel = tmp_rel + "/seed-a.json"
    seed_b_rel = tmp_rel + "/seed-b.json"
    seed_a = os.path.join(ROOT, seed_a_rel)
    seed_b = os.path.join(ROOT, seed_b_rel)
    rc_a = run(["Tools/gen_seed.py", "--seed", "13104", "--out", seed_a_rel])
    rc_b = run(["Tools/gen_seed.py", "--seed", "13104", "--out", seed_b_rel])
    committed = os.path.join(ROOT, "FlightDeck", "fixtures", "seed-13104.json")
    seed_ok = rc_a == 0 and rc_b == 0 and digest_file(seed_a) == digest_file(seed_b) == digest_file(committed)
    say("SEED_REPRODUCIBLE %s seed=13104 sha256=%s" % ("yes" if seed_ok else "no", digest_file(seed_a) if os.path.isfile(seed_a) else "missing"))
    ok = ok and seed_ok

    ok = run(["Tools/check_provenance.py"]) == 0 and ok

    report_a_rel = tmp_rel + "/report-a.json"
    report_b_rel = tmp_rel + "/report-b.json"
    report_a = os.path.join(ROOT, report_a_rel)
    report_b = os.path.join(ROOT, report_b_rel)
    rc1 = run(["verifier/run.py", "--candidate", "solution/project", "--out", report_a_rel, "--work", tmp_rel + "/work-a"])
    rc2 = run(["verifier/run.py", "--candidate", "solution/project", "--out", report_b_rel, "--work", tmp_rel + "/work-b"])
    identical = False
    summary_a = summary_b = {}
    digest_a = digest_b = "missing"
    if os.path.isfile(report_a) and os.path.isfile(report_b):
        with open(report_a, "r", encoding="utf-8") as handle:
            data_a = json.load(handle)
        with open(report_b, "r", encoding="utf-8") as handle:
            data_b = json.load(handle)
        identical = data_a == data_b
        summary_a = data_a.get("summary", {})
        summary_b = data_b.get("summary", {})
        digest_a = hashlib.sha256(json.dumps(data_a, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        digest_b = hashlib.sha256(json.dumps(data_b, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        shutil.copyfile(report_a, os.path.join(VERIFICATION, "report.json"))
    say("RUN1 checks=%s/%s digest=%s" % (summary_a.get("passed"), summary_a.get("total"), digest_a))
    say("RUN2 checks=%s/%s digest=%s" % (summary_b.get("passed"), summary_b.get("total"), digest_b))
    say("REPORTS_IDENTICAL=%s" % ("yes" if identical else "no"))
    ok = ok and rc1 == 0 and rc2 == 0 and identical

    ok = run(["Tools/check_mutants.py"]) == 0 and ok
    ok = run(["Tools/check_package.py"]) == 0 and ok

    say("SUMMARY seed=%s verifier_runs=2 reports_identical=%s" % ("ok" if seed_ok else "fail", "yes" if identical else "no"))
    if ok:
        say("REPRODUCIBLE")
    else:
        say("NOT_REPRODUCIBLE")
    os.makedirs(VERIFICATION, exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())