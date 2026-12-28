#!/usr/bin/env bash
# Independent verifier entry point. Requires Python 3.9+ only.
# Default candidate: solution/project. Add --candidate <project> --out <report.json> to override.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 verifier/run.py "$@"
